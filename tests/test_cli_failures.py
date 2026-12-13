"""Tests for difffuzz CLI failure messages and performance."""

import json
import time

from difffuzz.cli import main


def _seed(tmp_path, document):
    path = tmp_path / "seed.json"
    path.write_text(json.dumps(document), encoding="utf-8")
    return path


def test_minimise_when_failure_disappears(tmp_path, capsys):
    """minimise says clearly when the input no longer fails and exits 1."""
    path = _seed(
        tmp_path,
        {
            "left": ["python", "tests/targets/target_a.py"],
            "right": ["python", "tests/targets/target_a.py"],
            "input_hex": "465a64696666",
            "signature": "exit:0 || exit:2",
            "timeout": 5.0,
        },
    )
    rc = main(["minimise", str(path)])
    assert rc == 1
    err = capsys.readouterr().err
    assert "the input no longer fails, so there is nothing to minimise" in err


def test_reproduce_with_stale_seed(tmp_path, capsys):
    """reproduce on a seed from another program version reports it and exits 1."""
    path = _seed(
        tmp_path,
        {
            "left": ["python", "tests/targets/target_a.py"],
            "right": ["python", "tests/targets/target_a.py"],
            "input_hex": "465a64696666",
            "signature": "exit:0 || exit:2",
            "timeout": 5.0,
        },
    )
    rc = main(["reproduce", str(path)])
    assert rc == 1
    out = capsys.readouterr().out
    assert "no longer fails" in out


def test_perf_200_executions_under_20s(tmp_path, capsys):
    """A synthetic campaign of about 200 executions finishes under 20 seconds."""
    seed = tmp_path / "seed.bin"
    seed.write_bytes(b"FZdiff")
    out = tmp_path / "findings"
    start = time.perf_counter()
    main(
        [
            "run",
            "--left",
            "python tests/targets/target_a.py",
            "--right",
            "python tests/targets/target_b.py",
            "--seed",
            str(seed),
            "--iters",
            "100",
            "--no-minimize",
            "--out",
            str(out),
        ]
    )
    elapsed = time.perf_counter() - start
    assert elapsed < 20.0, f"200 executions took {elapsed:.2f}s"
    capsys.readouterr()
