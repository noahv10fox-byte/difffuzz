"""Run the commands shown in README.md and check their output."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
README = (ROOT / "README.md").read_text(encoding="utf-8")


def _sh(cmd: str, cwd: Path) -> str:
    # make the documented command runnable in this environment
    if cmd.startswith("difffuzz "):
        cmd = "python -m " + cmd
    r = subprocess.run(
        cmd,
        cwd=str(cwd),
        shell=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    return r.stdout.replace("\r\n", "\n").strip()


def _block_containing(marker: str) -> str:
    idx = README.index(marker)
    start = README.rfind("```sh\n", 0, idx)
    assert start != -1
    start += len("```sh\n")
    end = README.index("\n```", start)
    return README[start:end].strip()


def test_readme_basic_command():
    marker = "Ejemplo real de `difffuzz run`"
    idx = README.index(marker)
    rest = README[idx:]
    start = rest.index("```sh\n") + len("```sh\n")
    end = rest.index("\n```", start)
    block = rest[start:end].strip()
    lines = block.splitlines()
    assert lines[0].startswith("$ difffuzz ")
    cmd = lines[0][2:]
    out = _sh(cmd, ROOT)
    # key lines (path separators and timing vary)
    assert re.search(r"finding-000\s+exit:0 vs exit:2\s+6 bytes", out)
    assert re.search(r"difffuzz: 1 findings, 0 duplicates, 18 executions in .* s", out)


def test_readme_json_command():
    marker = "$ difffuzz run --left \"python3 tests/targets/target_a.py\" --right \"python3 tests/targets/target_b.py\"               --seed examples/seed.bin --iters 0 --out findings --json"
    idx = README.find(marker)
    start = README.rfind("```sh\n", 0, idx)
    assert start != -1
    start_content = start + len("```sh\n")
    end = README.index("\n```", start_content)
    block = README[start_content:end].strip()
    lines = block.splitlines()
    assert lines[0].startswith("$ difffuzz ")
    cmd = lines[0][2:]
    expected_json_text = "\n".join(lines[1:])
    out = _sh(cmd, ROOT)
    # stdout has the json; summary line goes to stderr (merged). Extract json.
    json_start = out.find("{")
    json_end = out.rfind("}")
    real = json.loads(out[json_start : json_end + 1])
    shown = json.loads(expected_json_text)
    for k, v in shown.items():
        if k == "elapsed_ms":
            continue
        assert k in real, f"key {k} missing from real output"
        assert real[k] == v, f"key {k}: README={v!r} real={real[k]!r}"
    assert real["findings"] == 1
    assert real["executions"] == 18
