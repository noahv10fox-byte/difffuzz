"""Tests for difference classification (difference_kind)."""

import json
import sys
from pathlib import Path

from difffuzz.campaign import campaign
from difffuzz.cli import main
from difffuzz.runner import Outcome, Target
from difffuzz.triage import Judge

HERE = Path(__file__).parent
TARGET_A = str(HERE / "targets" / "target_a.py")
TARGET_B = str(HERE / "targets" / "target_b.py")


def test_kind_exit_code():
    judge = Judge()
    left = Outcome(0, False, b"ok", b"", 1)
    right = Outcome(2, False, b"ok", b"", 1)
    assert judge.difference_kind(left, right) == "exit_code"


def test_kind_stdout():
    judge = Judge(compare_stdout=True)
    left = Outcome(0, False, b"hello", b"", 1)
    right = Outcome(0, False, b"world", b"", 1)
    assert judge.difference_kind(left, right) == "stdout"


def test_kind_timeout():
    judge = Judge()
    left = Outcome(-1, True, b"", b"", 1)
    right = Outcome(0, False, b"", b"", 1)
    assert judge.difference_kind(left, right) == "timeout"


def test_kind_signal():
    judge = Judge()
    left = Outcome(-11, False, b"", b"", 1)
    right = Outcome(0, False, b"", b"", 1)
    assert judge.difference_kind(left, right) == "signal"


def test_kind_crash_marker():
    judge = Judge()
    left = Outcome(1, False, b"", b"Traceback (most recent call last):", 1)
    right = Outcome(0, False, b"", b"", 1)
    assert judge.difference_kind(left, right) == "crash"


def test_kind_none_when_identical():
    judge = Judge()
    out = Outcome(0, False, b"same", b"", 1)
    assert judge.difference_kind(out, out) is None


def test_kind_none_when_identical_even_if_stdout_differs_but_not_compared():
    judge = Judge(compare_stdout=False)
    left = Outcome(0, False, b"a", b"", 1)
    right = Outcome(0, False, b"b", b"", 1)
    assert judge.difference_kind(left, right) is None


def test_reproduce_report_has_difference_kind(tmp_path):
    doc = {
        "left": [sys.executable, TARGET_A],
        "right": [sys.executable, TARGET_B],
        "input_hex": b"FZdiff".hex(),
        "timeout": 10,
    }
    path = tmp_path / "seed.json"
    path.write_text(json.dumps(doc), encoding="utf-8")
    assert main(["reproduce", str(path), "--json"]) == 0
    # run again and capture
    import contextlib
    from io import StringIO

    buf = StringIO()
    with contextlib.redirect_stdout(buf):
        rc = main(["reproduce", str(path), "--json"])
    assert rc == 0
    payload = json.loads(buf.getvalue())
    assert payload["difference_kind"] == "exit_code"
    assert payload["reproduced"] is True


def test_reproduce_no_difference_kind_is_none(tmp_path):
    doc = {
        "left": [sys.executable, TARGET_A],
        "right": [sys.executable, TARGET_A],
        "input_hex": b"same".hex(),
        "timeout": 10,
    }
    path = tmp_path / "seed.json"
    path.write_text(json.dumps(doc), encoding="utf-8")
    import contextlib
    from io import StringIO

    buf = StringIO()
    with contextlib.redirect_stdout(buf):
        rc = main(["reproduce", str(path), "--json"])
    assert rc == 1
    payload = json.loads(buf.getvalue())
    assert payload["difference_kind"] is None
    assert payload["reproduced"] is False


def test_campaign_finding_report_has_difference_kind(tmp_path):
    left = Target((sys.executable, TARGET_A))
    right = Target((sys.executable, TARGET_B))
    report = campaign(
        left, right, [b"FZdiff"], tmp_path / "out", iterations=1, timeout=10, rng_seed=0
    )
    assert report.findings
    f = report.findings[0]
    payload = f.report()
    assert payload["difference_kind"] == "exit_code"
    assert payload["schema_version"] == 1



def test_cli_one_target_missing_reports_error(tmp_path, capsys):
    rc = main(
        [
            "run",
            "--left",
            f"{sys.executable} {TARGET_A}",
            "--right",
            "no-such-binary-xyz",
            "--seed",
            str(HERE / "targets" / "target_a.py"),
            "--iters",
            "1",
            "--out",
            str(tmp_path / "out"),
        ]
    )
    # should fail to launch; exit code 2 or 1 depending on handling
    assert rc in (1, 2)
    err = capsys.readouterr().err.lower()
    assert "cannot start" in err or "no-such-binary-xyz" in err or "error" in err


def test_identical_binaries_no_findings(tmp_path):
    left = Target((sys.executable, TARGET_A))
    right = Target((sys.executable, TARGET_A))
    report = campaign(
        left, right, [b"same", b""], tmp_path / "out", iterations=20, timeout=10, rng_seed=0
    )
    assert report.findings == []


def test_empty_output_both_same(tmp_path):
    # two commands that produce no output and exit 0
    cmd = [sys.executable, "-c", "pass"]
    left = Target(tuple(cmd))
    right = Target(tuple(cmd))
    report = campaign(left, right, [b""], tmp_path / "out", iterations=5, timeout=10, rng_seed=0)
    assert report.findings == []


def test_stdout_truncated_difference_classified(tmp_path):
    # left prints long output, right prints different long output; compare-stdout on
    judge = Judge(compare_stdout=True)
    left = Outcome(0, False, b"A" * 5000, b"", 1)
    right = Outcome(0, False, b"A" * 4999 + b"B", b"", 1)
    assert judge.difference_kind(left, right) == "stdout"
    # compare still reports
    assert judge.compare(left, right) == "stdout differs"
