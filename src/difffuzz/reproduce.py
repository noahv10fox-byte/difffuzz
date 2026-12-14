"""Re-run one saved input, and shrink it while the failure stays.

A seed file is a small JSON document: the two commands, the input, and the
signature of the difference that the input made. A campaign writes one
(`seed.json`) next to every finding, so `difffuzz reproduce` and
`difffuzz minimise` can replay a finding on any machine.

Seed file format::

    {
      "left": ["python", "target_a.py"],   # or one command string
      "right": "python target_b.py",
      "input_hex": "465a64696666",         # or "input" text or "input_file"
      "signature": "exit:0 || exit:2",     # optional, what the finding saw
      "timeout": 5.0,                      # optional
      "cwd": null                          # optional
    }
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from .runner import LaunchError, Outcome, Target, run
from .triage import Judge, first_difference, minimize

MAX_INPUT = 1 << 20


class SeedError(Exception):
    """The seed file is not a seed this tool can replay."""


@dataclass(frozen=True)
class Seed:
    """One saved input and the two commands it runs on."""

    left: Target
    right: Target
    data: bytes
    signature: str | None = None
    timeout: float = 5.0
    cwd: str | None = None
    path: Path | None = None

    def document(self) -> dict:
        """The seed file for this input."""
        return {
            "left": list(self.left.argv),
            "right": list(self.right.argv),
            "input_hex": self.data.hex(),
            "signature": self.signature,
            "timeout": self.timeout,
            "cwd": self.cwd,
        }


@dataclass(frozen=True)
class Result:
    """What a replay of one seed showed."""

    reproduced: bool
    signature: str
    expected: str | None
    same_signature: bool | None
    detail: str
    data: bytes
    left: Outcome
    right: Outcome
    first_diff_offset: int | None = None
    left_byte: int | None = None
    right_byte: int | None = None
    difference_kind: str | None = None
    runs: int = 1
    disagreements: int = 0
    stable: bool = True

    def report(self) -> dict:
        return {
            "reproduced": self.reproduced,
            "detail": self.detail,
            "signature": self.signature,
            "expected_signature": self.expected,
            "same_signature": self.same_signature,
            "schema_version": 1,
            "first_diff_offset": self.first_diff_offset,
            "left_byte": self.left_byte,
            "right_byte": self.right_byte,
            "difference_kind": self.difference_kind,
            "runs": self.runs,
            "disagreements": self.disagreements,
            "stable": self.stable,
            "size": len(self.data),
            "input_hex": self.data.hex(),
            "left": {
                "kind": self.left.kind(),
                "code": self.left.code,
                "timed_out": self.left.timed_out,
                "stderr": self.left.stderr.decode("utf-8", "replace")[-2000:],
            },
            "right": {
                "kind": self.right.kind(),
                "code": self.right.code,
                "timed_out": self.right.timed_out,
                "stderr": self.right.stderr.decode("utf-8", "replace")[-2000:],
            },
        }


def _target(entry: object, side: str) -> Target:
    """Read one command from a seed: a string or a list of words."""
    if isinstance(entry, str):
        try:
            return Target.parse(entry)
        except ValueError as exc:
            raise SeedError(f"{side}: {exc}") from exc
    if isinstance(entry, list) and entry and all(isinstance(word, str) for word in entry):
        return Target(tuple(entry), entry[0])
    raise SeedError(f"{side} must be a command string or a list of words")


def _input(document: dict, base: Path, path: Path) -> bytes:
    """The input bytes: "input_hex", "input" text or "input_file"."""
    if "input_hex" in document:
        text = document["input_hex"]
        if not isinstance(text, str):
            raise SeedError("input_hex must be a string")
        try:
            return bytes.fromhex(text)
        except ValueError as exc:
            raise SeedError(f"input_hex is not hexadecimal: {exc}") from exc
    if "input" in document:
        text = document["input"]
        if not isinstance(text, str):
            raise SeedError("input must be a string; use input_hex for bytes")
        return text.encode("utf-8")
    if "input_file" in document:
        name = document["input_file"]
        if not isinstance(name, str):
            raise SeedError("input_file must be a path")
        candidate = Path(name)
        if not candidate.is_absolute():
            candidate = base / candidate
        try:
            return candidate.read_bytes()
        except OSError as exc:
            raise SeedError(f"cannot read input_file {name}: {exc}") from exc
    raise SeedError(f"{path} has no input: give input_hex, input or input_file")


def load_seed(path: Path) -> Seed:
    """Read a seed file. Raises SeedError when it cannot be replayed."""
    path = Path(path)
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise SeedError(f"cannot read seed {path}: {exc}") from exc
    try:
        document = json.loads(text)
    except json.JSONDecodeError as exc:
        raise SeedError(f"invalid JSON in {path}: {exc}") from exc
    if not isinstance(document, dict):
        raise SeedError(f"{path} is not a JSON object")

    left = _target(document.get("left"), "left")
    right = _target(document.get("right"), "right")
    data = _input(document, path.parent, path)
    if not data:
        raise SeedError(f"{path} has an empty input")
    if len(data) > MAX_INPUT:
        raise SeedError(f"the input is larger than {MAX_INPUT} bytes")

    timeout = document.get("timeout", 5.0)
    if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or timeout <= 0:
        raise SeedError("timeout must be a positive number")

    signature = document.get("signature")
    if signature is not None and not isinstance(signature, str):
        raise SeedError("signature must be a string")

    cwd = document.get("cwd")
    if cwd is not None and not isinstance(cwd, str):
        raise SeedError("cwd must be a path")

    return Seed(left, right, data, signature, float(timeout), cwd, path)


def _run_both(seed: Seed, judge: Judge) -> tuple[Outcome, Outcome, str]:
    try:
        left_out = run(seed.left, seed.data, seed.timeout, seed.cwd)
    except LaunchError as exc:
        left_out = Outcome(127, False, b"", str(exc).encode("utf-8", "replace"), 0)
    try:
        right_out = run(seed.right, seed.data, seed.timeout, seed.cwd)
    except LaunchError as exc:
        right_out = Outcome(127, False, b"", str(exc).encode("utf-8", "replace"), 0)
    return left_out, right_out, judge.combined(left_out, right_out)


def replay(seed: Seed, judge: Judge | None = None, repeats: int = 1) -> Result:
    """Run the input again and say whether the failure is still there.

    The failure counts as reproduced when the two targets disagree, and the
    signature matches the seed when the seed carries one.
    """
    judge = judge or Judge()
    if repeats < 1:
        raise ValueError("repeats must be at least 1")
    left_out, right_out, signature = _run_both(seed, judge)
    differs = judge.compare(left_out, right_out) is not None
    same = None if seed.signature is None else signature == seed.signature
    offset = first_difference(left_out.stdout, right_out.stdout)
    kind = judge.difference_kind(left_out, right_out)
    left_byte = (
        None if offset is None or offset >= len(left_out.stdout) else left_out.stdout[offset]
    )
    right_byte = (
        None if offset is None or offset >= len(right_out.stdout) else right_out.stdout[offset]
    )
    if not differs:
        detail = "the two targets agree now"
    elif same is False:
        detail = "the two targets still disagree, but the difference changed"
    else:
        detail = "the two targets still disagree"
    # Stability: re-run the same input to see whether the outcome is repeatable.
    disagreements = 1 if differs else 0
    differing_signatures: set[str] = {signature} if differs else set()
    for _ in range(repeats - 1):
        extra_left, extra_right, extra_signature = _run_both(seed, judge)
        if judge.compare(extra_left, extra_right) is not None:
            disagreements += 1
            differing_signatures.add(extra_signature)
    if disagreements == 0 or disagreements == repeats:
        stable = disagreements == 0 or len(differing_signatures) == 1
    else:
        stable = False
    return Result(
        differs and same is not False,
        signature,
        seed.signature,
        same,
        detail,
        seed.data,
        left_out,
        right_out,
        first_diff_offset=offset,
        left_byte=left_byte,
        right_byte=right_byte,
        difference_kind=kind,
        runs=repeats,
        disagreements=disagreements,
        stable=stable,
    )


def minimise(seed: Seed, judge: Judge | None = None) -> dict:
    """Shrink the input while the same failure stays.

    Returns a report dict with "reproduced" False when the input no longer
    fails, so there is nothing to shrink.
    """
    judge = judge or Judge()
    left_out, right_out, signature = _run_both(seed, judge)
    if judge.compare(left_out, right_out) is None:
        return {
            "schema_version": 1,
            "reproduced": False,
            "signature": signature,
            "original_size": len(seed.data),
            "minimised_size": len(seed.data),
            "input_hex": seed.data.hex(),
            "attempts": 0,
        }

    attempts = 0

    def keeps(candidate: bytes) -> bool:
        nonlocal attempts
        attempts += 1
        smaller = Seed(seed.left, seed.right, candidate, signature, seed.timeout, seed.cwd)
        return _run_both(smaller, judge)[2] == signature

    final = minimize(seed.data, keeps)
    return {
        "schema_version": 1,
        "reproduced": True,
        "signature": signature,
        "original_size": len(seed.data),
        "minimised_size": len(final),
        "input_hex": final.hex(),
        "attempts": attempts,
    }
