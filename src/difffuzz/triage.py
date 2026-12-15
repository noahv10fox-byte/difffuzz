"""Decide what an outcome means, then group and shrink the inputs that differ.

A crash is not just a non-zero exit code. On Windows an access violation is a
large exit code, on Linux it is a signal, and an interpreter or a sanitizer
prints its own report. This module turns all of that into a stable signature, so
two inputs that hit the same bug count as one finding.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .runner import Outcome

DIFFERENCE_KINDS = ("exit_code", "signal", "crash", "timeout", "stdout")

CRASH_MARKERS = (
    "segmentation fault",
    "addresssanitizer",
    "undefinedbehaviorsanitizer",
    "threadsanitizer",
    "memorysanitizer",
    "traceback (most recent call last)",
    "panic:",
    "core dumped",
    "stack overflow",
    "assertion failed",
    "abort",
)

WINDOWS_CRASH_BASE = 0xC0000000
_ADDRESS = re.compile(r"0x[0-9a-fA-F]+")
_NUMBER = re.compile(r"\b\d+\b")

_PATH = re.compile(r"(?:[A-Za-z]:)?[\/][^\s'\"]*[\/]([^\/\s'\"]+)")

_SIGNAL_NAMES = {
    1: "SIGHUP",
    2: "SIGINT",
    3: "SIGQUIT",
    4: "SIGILL",
    5: "SIGTRAP",
    6: "SIGABRT",
    8: "SIGFPE",
    9: "SIGKILL",
    11: "SIGSEGV",
    13: "SIGPIPE",
    14: "SIGALRM",
    15: "SIGTERM",
}


def signal_name(code: int) -> str | None:
    """Return a signal name for a negative exit code, or None."""
    if code >= 0:
        return None
    return _SIGNAL_NAMES.get(-code)


def normalise(line: str) -> str:
    """Remove the parts of a line that change between runs."""
    line = _ADDRESS.sub("0xADDR", line)
    line = _PATH.sub(r"\1", line)
    line = _NUMBER.sub("N", line)
    return line.strip()[:200]


@dataclass
class Judge:
    """Classify outcomes and compare two of them."""

    markers: tuple[str, ...] = CRASH_MARKERS
    compare_stdout: bool = False

    def crashed(self, outcome: Outcome) -> bool:
        if outcome.timed_out:
            return False
        if outcome.code < 0:  # killed by a signal
            return True
        if (outcome.code & 0xFFFFFFFF) >= WINDOWS_CRASH_BASE:
            return True
        text = outcome.stderr.decode("utf-8", "replace").lower()
        return any(marker in text for marker in self.markers)

    def why(self, outcome: Outcome) -> str:
        if outcome.timed_out:
            return "timeout"
        if not self.crashed(outcome):
            return f"exit:{outcome.code}"
        if outcome.code < 0:
            return f"signal:{-outcome.code}"
        if (outcome.code & 0xFFFFFFFF) >= WINDOWS_CRASH_BASE:
            return f"exception:0x{outcome.code & 0xFFFFFFFF:08x}"
        text = outcome.stderr.decode("utf-8", "replace").lower()
        for marker in self.markers:
            if marker in text:
                return f"crash:{marker.split(':')[0].split(' (')[0]}"
        return "crash"

    def signature(self, outcome: Outcome) -> str:
        """A short, stable name for the failure."""
        if not self.crashed(outcome):
            return self.why(outcome)
        lines = [
            line for line in outcome.stderr.decode("utf-8", "replace").splitlines() if line.strip()
        ]
        site = ""
        for line in reversed(lines):
            if "error" in line.lower() or "exception" in line.lower() or ":" in line:
                site = normalise(line)
                break
        if not site and lines:
            site = normalise(lines[-1])
        return f"{self.why(outcome)}|{site}"

    def compare(self, left: Outcome, right: Outcome) -> str | None:
        """Return a reason when the two outcomes differ, else None."""
        if self.why(left) != self.why(right):
            return f"{self.why(left)} vs {self.why(right)}"
        if self.compare_stdout and left.stdout != right.stdout:
            return "stdout differs"
        return None

    def difference_kind(self, left: Outcome, right: Outcome) -> str | None:
        """Classify the difference type, or return None when there is no difference."""
        left_why = self.why(left)
        right_why = self.why(right)
        if left_why == right_why:
            if self.compare_stdout and left.stdout != right.stdout:
                return "stdout"
            return None
        if left.timed_out or right.timed_out:
            return "timeout"
        left_crash = self.crashed(left)
        right_crash = self.crashed(right)
        if left_crash or right_crash:
            if left.code < 0 or right.code < 0:
                return "signal"
            if ((left.code & 0xFFFFFFFF) >= WINDOWS_CRASH_BASE) or (
                (right.code & 0xFFFFFFFF) >= WINDOWS_CRASH_BASE
            ):
                return "signal"
            return "crash"
        return "exit_code"

    def combined(self, left: Outcome, right: Outcome) -> str:
        return f"{self.signature(left)} || {self.signature(right)}"


def minimize(data: bytes, keeps, max_steps: int = 2000) -> bytes:
    """Shrink `data` while `keeps(candidate)` stays true.

    Chunk sizes grow and shrink as in delta debugging: start by removing halves,
    finish by removing single bytes. The result is one byte at the minimum.
    """
    if not data:
        return data
    best = bytes(data)
    chunk = max(1, len(best) // 2)
    steps = 0
    while chunk >= 1 and steps < max_steps:
        removed = False
        index = 0
        while index < len(best) and steps < max_steps:
            candidate = best[:index] + best[index + chunk :]
            steps += 1
            if candidate and keeps(candidate):
                best = candidate
                removed = True
                if index > 0:
                    index = max(0, index - chunk)
            else:
                index += chunk
        if not removed:
            if chunk == 1:
                break
            chunk //= 2
    return best


def first_difference(left: bytes, right: bytes) -> int | None:
    """Index of the first byte where ``left`` and ``right`` differ.

    Returns ``None`` when the two are identical (including both empty). When
    one is a prefix of the other, the index is the length of the shorter one.
    """
    limit = min(len(left), len(right))
    for index in range(limit):
        if left[index] != right[index]:
            return index
    if len(left) != len(right):
        return limit
    return None
