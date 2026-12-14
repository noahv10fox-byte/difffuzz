"""Run one target on one input and record what happened.

The target is a command. If the command contains `@@`, the input is written to a
temporary file and `@@` is replaced by its path. Otherwise the input goes to the
target's standard input.
"""

from __future__ import annotations

import contextlib
import os
import shlex
import subprocess
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Outcome:
    """What a target did with one input."""

    code: int
    timed_out: bool
    stdout: bytes
    stderr: bytes
    duration_ms: int

    def kind(self) -> str:
        if self.timed_out:
            return "timeout"
        return f"exit:{self.code}"


@dataclass(frozen=True)
class Target:
    """A command to run, split into words."""

    argv: tuple[str, ...]
    name: str = ""

    @classmethod
    def parse(cls, text: str) -> Target:
        words = shlex.split(text, posix=os.name != "nt")
        argv = tuple(
            word[1:-1] if len(word) > 1 and word[0] == word[-1] == '"' else word for word in words
        )
        if not argv:
            raise ValueError("an empty command is not a target")
        return cls(argv, argv[0])

    @property
    def uses_file(self) -> bool:
        return any("@@" in word for word in self.argv)

    def command(self, path: str | None) -> list[str]:
        if path is None:
            return list(self.argv)
        return [word.replace("@@", path) for word in self.argv]


def _execute(
    command: list[str], data: bytes | None, timeout: float, cwd: str | None
) -> tuple[int, bytes, bytes, bool]:
    """Run one process. A timeout is a result, not an exception."""
    try:
        result = subprocess.run(
            command, input=data, capture_output=True, timeout=timeout, cwd=cwd, check=False
        )
        return result.returncode, result.stdout, result.stderr, False
    except subprocess.TimeoutExpired as exc:
        return -1, exc.stdout or b"", exc.stderr or b"", True
    except OSError as exc:
        raise LaunchError(f"cannot start {command[0]!r}: {exc}") from exc


class LaunchError(Exception):
    """A target could not be started."""


def run(target: Target, data: bytes, timeout: float = 5.0, cwd: str | None = None) -> Outcome:
    """Run the target once. A timeout is a result, not an exception."""
    started = time.perf_counter()
    if target.uses_file:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".input") as handle:
            handle.write(data)
            name = handle.name
        try:
            code, out, err, timed_out = _execute(target.command(name), None, timeout, cwd)
        finally:
            with contextlib.suppress(OSError):
                Path(name).unlink()
    else:
        code, out, err, timed_out = _execute(list(target.argv), data, timeout, cwd)
    elapsed = int((time.perf_counter() - started) * 1000)
    return Outcome(code, timed_out, out, err, elapsed)
