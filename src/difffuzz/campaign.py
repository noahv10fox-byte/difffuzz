"""Run a differential campaign: the same input against two targets.

The loop keeps an input when the two targets behave differently. It also keeps
an input when it produces a new outcome for either target, and uses that as a
seed. That is not coverage: it is feedback from the outputs, and the README says
so.
"""

from __future__ import annotations

import json
import random
import time
from dataclasses import dataclass, field
from pathlib import Path

from .mutate import havoc, mutate
from .runner import LaunchError, Outcome, Target, run
from .triage import Judge, first_difference, minimize, signal_name

MAX_CORPUS = 200


@dataclass
class Finding:
    index: int
    reason: str
    signature: str
    data: bytes
    original_size: int
    left: Outcome
    right: Outcome
    directory: Path
    minimised: bool = False
    duplicates: int = 0
    unique_count: int = 1
    first_diff_offset: int | None = None
    left_byte: int | None = None
    right_byte: int | None = None
    difference_kind: str | None = None

    def report(self) -> dict:
        return {
            "schema_version": 1,
            "index": self.index,
            "reason": self.reason,
            "signature": self.signature,
            "size": len(self.data),
            "original_size": self.original_size,
            "minimised": self.minimised,
            "left": {
                "kind": self.left.kind(),
                "code": self.left.code,
                "signal": signal_name(self.left.code),
                "timed_out": self.left.timed_out,
                "stderr": self.left.stderr.decode("utf-8", "replace")[-2000:],
                "stdout_size": len(self.left.stdout),
                "stderr_size": len(self.left.stderr),
            },
            "right": {
                "kind": self.right.kind(),
                "code": self.right.code,
                "signal": signal_name(self.right.code),
                "timed_out": self.right.timed_out,
                "stderr": self.right.stderr.decode("utf-8", "replace")[-2000:],
                "stdout_size": len(self.right.stdout),
                "stderr_size": len(self.right.stderr),
            },
            "input_hex": self.data[:4096].hex(),
            "first_diff_offset": self.first_diff_offset,
            "left_byte": self.left_byte,
            "right_byte": self.right_byte,
            "difference_kind": self.difference_kind,
            "dir": str(self.directory),
            "reproduce_command": f"difffuzz reproduce {self.directory / 'seed.json'}",
            "minimise_command": f"difffuzz minimise {self.directory / 'seed.json'}",
        }


@dataclass
class Report:
    findings: list[Finding] = field(default_factory=list)
    duplicates: int = 0
    executions: int = 0
    iterations: int = 0
    corpus_size: int = 0
    elapsed_ms: int = 0
    output: Path | None = None
    config: dict = field(default_factory=dict)

    def summary(self) -> dict:
        return {
            "schema_version": 1,
            "findings": len(self.findings),
            "duplicates": self.duplicates,
            "executions": self.executions,
            "iterations": self.iterations,
            "corpus": self.corpus_size,
            "elapsed_ms": self.elapsed_ms,
            "config": self.config,
            "signatures": [finding.signature for finding in self.findings],
            "unique_inputs_per_group": [finding.unique_count for finding in self.findings],
        }


def _write_finding(out_dir: Path, finding: Finding, seed: dict) -> None:
    finding.directory.mkdir(parents=True, exist_ok=True)
    (finding.directory / "input.bin").write_bytes(finding.data)
    (finding.directory / "left.stdout.bin").write_bytes(finding.left.stdout)
    (finding.directory / "right.stdout.bin").write_bytes(finding.right.stdout)
    (finding.directory / "left.stderr.bin").write_bytes(finding.left.stderr)
    (finding.directory / "right.stderr.bin").write_bytes(finding.right.stderr)
    (finding.directory / "report.json").write_text(
        json.dumps(finding.report(), indent=2), encoding="utf-8"
    )
    # The seed is what `difffuzz reproduce` and `difffuzz minimise` read later.
    (finding.directory / "seed.json").write_text(json.dumps(seed, indent=2), encoding="utf-8")


def campaign(
    left: Target,
    right: Target,
    seeds: list[bytes],
    out_dir: Path,
    *,
    iterations: int = 500,
    timeout: float = 5.0,
    judge: Judge | None = None,
    rng_seed: int = 0,
    tokens: tuple[bytes, ...] = (),
    shrink: bool = True,
    cwd: str | None = None,
    max_findings: int = 0,
    ignore_kinds: set[str] | None = None,
) -> Report:
    """Run seeds, then mutations, and save every distinct difference."""
    judge = judge or Judge()
    rng = random.Random(rng_seed)
    started = time.perf_counter()
    report = Report(
        config={
            "left": list(left.argv),
            "right": list(right.argv),
            "timeout": timeout,
            "iterations": iterations,
            "rng_seed": rng_seed,
            "compare_stdout": judge.compare_stdout,
            "shrink": shrink,
            "cwd": cwd,
            "seeds": len(seeds),
            "max_findings": max_findings,
            "ignore_kinds": sorted(ignore_kinds or []),
        }
    )
    seen: set[str] = set()
    outcomes: set[str] = set()
    corpus: list[bytes] = []

    def record(left_out: Outcome, right_out: Outcome, data: bytes) -> Finding | None:
        reason = judge.compare(left_out, right_out)
        for outcome in (left_out, right_out):
            outcomes.add(judge.why(outcome))
        if reason is None:
            return None
        kind = judge.difference_kind(left_out, right_out)
        if ignore_kinds and kind in ignore_kinds:
            return None
        signature = judge.combined(left_out, right_out)
        if signature in seen:
            report.duplicates += 1
            for existing in report.findings:
                if existing.signature == signature:
                    existing.duplicates += 1
                    existing.unique_count += 1
                    break
            return None
        seen.add(signature)
        final = data
        minimised = False
        if shrink and len(data) > 1:

            def keeps(candidate: bytes) -> bool:
                report.executions += 2
                try:
                    again_left = run(left, candidate, timeout, cwd)
                except LaunchError as exc:
                    again_left = Outcome(127, False, b"", str(exc).encode("utf-8", "replace"), 0)
                try:
                    again_right = run(right, candidate, timeout, cwd)
                except LaunchError as exc:
                    again_right = Outcome(127, False, b"", str(exc).encode("utf-8", "replace"), 0)
                return judge.combined(again_left, again_right) == signature

            final = minimize(data, keeps)
            minimised = len(final) < len(data)
        directory = out_dir / f"finding-{len(report.findings):03d}"
        offset = first_difference(left_out.stdout, right_out.stdout)
        left_byte = (
            None if offset is None or offset >= len(left_out.stdout) else left_out.stdout[offset]
        )
        right_byte = (
            None if offset is None or offset >= len(right_out.stdout) else right_out.stdout[offset]
        )
        finding = Finding(
            len(report.findings),
            reason,
            signature,
            final,
            len(data),
            left_out,
            right_out,
            directory,
            first_diff_offset=offset,
            left_byte=left_byte,
            right_byte=right_byte,
            difference_kind=judge.difference_kind(left_out, right_out),
        )
        finding.minimised = minimised
        seed = {
            "left": list(left.argv),
            "right": list(right.argv),
            "input_hex": final.hex(),
            "signature": signature,
            "timeout": timeout,
            "cwd": cwd,
        }
        _write_finding(out_dir, finding, seed)
        report.findings.append(finding)
        return finding

    def execute(data: bytes) -> Outcome:
        report.executions += 1
        try:
            return run(left, data, timeout, cwd)
        except LaunchError as exc:
            return Outcome(127, False, b"", str(exc).encode("utf-8", "replace"), 0)

    def execute_right(data: bytes) -> Outcome:
        report.executions += 1
        try:
            return run(right, data, timeout, cwd)
        except LaunchError as exc:
            return Outcome(127, False, b"", str(exc).encode("utf-8", "replace"), 0)

    for seed in seeds:
        if not seed:
            continue
        left_out, right_out = execute(seed), execute_right(seed)
        record(left_out, right_out, seed)
        if len(corpus) < MAX_CORPUS:
            corpus.append(seed)
        if max_findings and len(report.findings) >= max_findings:
            break

    for _ in range(iterations):
        if not corpus:
            break
        if max_findings and len(report.findings) >= max_findings:
            break
        base = rng.choice(corpus)
        other = rng.choice(corpus) if len(corpus) > 1 else b""
        if rng.random() < 0.2:
            data = havoc(base, rng, other, tokens)
        else:
            data = mutate(base, rng, other, tokens)
        report.iterations += 1
        left_out, right_out = execute(data), execute_right(data)
        before = len(outcomes)
        record(left_out, right_out, data)
        for outcome in (left_out, right_out):
            outcomes.add(judge.why(outcome))
        if len(outcomes) > before and len(corpus) < MAX_CORPUS:
            corpus.append(data)

    report.corpus_size = len(corpus)
    report.elapsed_ms = int((time.perf_counter() - started) * 1000)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "summary.json").write_text(
        json.dumps(
            {"left": list(left.argv), "right": list(right.argv), **report.summary()}, indent=2
        ),
        encoding="utf-8",
    )
    report.output = out_dir
    return report
