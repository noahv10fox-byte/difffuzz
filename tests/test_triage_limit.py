import json
from pathlib import Path

from difffuzz.cli import _triage


def _make_run(tmp_path: Path, n: int = 3) -> Path:
    out = tmp_path / "findings"
    out.mkdir()
    for i in range(n):
        d = out / f"finding-{i:03d}"
        d.mkdir()
        report = {
            "schema_version": 1,
            "index": i,
            "reason": "exit:0 vs exit:2",
            "signature": f"sig{i}",
            "size": 1 + i,
            "original_size": 1 + i,
            "minimised": False,
            "left": {
                "kind": "exit_code",
                "code": 0,
                "signal": None,
                "timed_out": False,
                "stderr": "",
                "stdout_size": 0,
                "stderr_size": 0,
            },
            "right": {
                "kind": "exit_code",
                "code": 2,
                "signal": None,
                "timed_out": False,
                "stderr": "",
                "stdout_size": 0,
                "stderr_size": 0,
            },
            "input_hex": "00",
            "first_diff_offset": None,
            "left_byte": None,
            "right_byte": None,
            "difference_kind": "exit_code",
            "dir": str(d),
            "reproduce_command": f"difffuzz reproduce {d / 'seed.json'}",
            "minimise_command": f"difffuzz minimise {d / 'seed.json'}",
        }
        (d / "report.json").write_text(json.dumps(report), encoding="utf-8")
    summary = {
        "schema_version": 1,
        "findings": n,
        "duplicates": 0,
        "executions": 10,
        "iterations": 0,
        "corpus": 1,
        "elapsed_ms": 1,
        "config": {"left": ["a"], "right": ["b"]},
        "signatures": [],
        "unique_inputs_per_group": [],
    }
    (out / "summary.json").write_text(json.dumps(summary), encoding="utf-8")
    return out


def _args(directory: Path, **kw):
    import argparse

    ns = argparse.Namespace(
        directory=str(directory),
        kind=kw.get("kind", []),
        limit=kw.get("limit", 0),
        json=kw.get("json", False),
    )
    return ns


def test_triage_limit_caps_findings(tmp_path: Path):
    out = _make_run(tmp_path, 3)
    import io
    import sys

    buf = io.StringIO()
    old = sys.stdout
    sys.stdout = buf
    try:
        rc = _triage(_args(out, limit=2))
    finally:
        sys.stdout = old
    assert rc == 1
    text = buf.getvalue()
    assert text.count("exit:0 vs exit:2") == 2


def test_triage_limit_json(tmp_path: Path):
    out = _make_run(tmp_path, 3)
    import io
    import sys

    buf = io.StringIO()
    old = sys.stdout
    sys.stdout = buf
    try:
        _triage(_args(out, limit=1, json=True))
    finally:
        sys.stdout = old
    payload = json.loads(buf.getvalue())
    assert payload["limit"] == 1
    assert payload["shown_findings"] == 1


def test_triage_limit_zero_no_field(tmp_path: Path):
    out = _make_run(tmp_path, 2)
    import io
    import sys

    buf = io.StringIO()
    old = sys.stdout
    sys.stdout = buf
    try:
        _triage(_args(out, limit=0, json=True))
    finally:
        sys.stdout = old
    payload = json.loads(buf.getvalue())
    assert "limit" not in payload


def test_triage_limit_unknown_kind_exits_2(tmp_path: Path):
    out = _make_run(tmp_path, 2)
    import argparse

    ns = argparse.Namespace(directory=str(out), kind=["nope"], limit=0, json=False)
    import io
    import sys

    buf = io.StringIO()
    old = sys.stdout
    sys.stdout = buf
    try:
        rc = _triage(ns)
    finally:
        sys.stdout = old
    assert rc == 2
