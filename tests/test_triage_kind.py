import json
import sys

from difffuzz.campaign import campaign
from difffuzz.cli import main
from difffuzz.runner import Target


def _write_run(tmp_path, reports):
    out = tmp_path / "findings"
    out.mkdir()
    summary = {
        "schema_version": 1,
        "findings": len(reports),
        "duplicates": 0,
        "executions": 7,
        "iterations": 0,
        "config": {"left": ["left"], "right": ["right"]},
    }
    (out / "summary.json").write_text(json.dumps(summary), encoding="utf-8")
    for index, item in enumerate(reports):
        folder = out / f"finding-{index:03d}"
        folder.mkdir()
        report = {
            "schema_version": 1,
            "index": index,
            "reason": item["reason"],
            "signature": item["signature"],
            "size": item["size"],
            "difference_kind": item.get("kind"),
            "dir": str(folder),
            "left": {"stdout_size": 1, "stderr_size": 0},
            "right": {"stdout_size": 0, "stderr_size": 0},
            "reproduce_command": f"difffuzz reproduce {folder / 'seed.json'}",
        }
        (folder / "report.json").write_text(json.dumps(report), encoding="utf-8")
    return out


REPORTS = [
    {
        "kind": "exit_code",
        "signature": "exit:0 || exit:2",
        "reason": "exit:0 vs exit:2",
        "size": 6,
    },
    {
        "kind": "crash",
        "signature": "exit:0 || crash:traceback (most recent call last)|ValueError: boom",
        "reason": "exit:0 vs crash:traceback (most recent call last)|ValueError: boom",
        "size": 5,
    },
    {
        "kind": "exit_code",
        "signature": "exit:0 || exit:2",
        "reason": "exit:0 vs exit:2",
        "size": 6,
    },
    {
        "signature": "exit:0 || exit:3",
        "reason": "exit:0 vs exit:3",
        "size": 1,
    },
]


def test_triage_kind_filters_text_groups(tmp_path, capsys):
    out = _write_run(tmp_path, REPORTS)
    rc = main(["triage", str(out), "--kind", "exit_code"])
    captured = capsys.readouterr()
    assert rc == 1
    assert "2x exit:0 vs exit:2" in captured.out
    assert "finding-000" in captured.out
    assert "finding-002" in captured.out
    assert "finding-001" not in captured.out
    assert "finding-003" not in captured.out
    assert "crash" not in captured.out
    assert "filter kinds: exit_code" in captured.err
    assert "2 findings in 1 groups, 7 executions" in captured.err


def test_triage_kind_repeatable_and_case_insensitive(tmp_path, capsys):
    out = _write_run(tmp_path, REPORTS)
    rc = main(["triage", str(out), "--kind", "EXIT_CODE", "--kind", "Crash"])
    captured = capsys.readouterr()
    assert rc == 1
    assert "2x exit:0 vs exit:2" in captured.out
    assert "1x exit:0 vs crash:traceback" in captured.out
    assert "finding-001" in captured.out
    assert "finding-003" not in captured.out
    assert "filter kinds: crash, exit_code" in captured.err
    assert "3 findings in 2 groups, 7 executions" in captured.err


def test_triage_without_kind_keeps_old_reports(tmp_path, capsys):
    out = _write_run(tmp_path, REPORTS)
    rc = main(["triage", str(out)])
    captured = capsys.readouterr()
    assert rc == 1
    assert "finding-000" in captured.out
    assert "finding-001" in captured.out
    assert "finding-002" in captured.out
    assert "finding-003" in captured.out
    assert "4 findings in 3 groups, 7 executions" in captured.err


def test_triage_kind_json_filter(tmp_path, capsys):
    out = _write_run(tmp_path, REPORTS)
    rc = main(["triage", str(out), "--kind", "crash", "--json"])
    payload = json.loads(capsys.readouterr().out)
    assert rc == 1
    assert list(payload["groups"]) == [
        "exit:0 || crash:traceback (most recent call last)|ValueError: boom"
    ]
    assert len(payload["groups"][next(iter(payload["groups"]))]) == 1
    assert payload["filter_kinds"] == ["crash"]
    assert payload["shown_findings"] == 1
    assert payload["summary"]["findings"] == 4
    assert payload["summary"]["schema_version"] == 1


def test_triage_kind_no_matches_exits_zero(tmp_path, capsys):
    out = _write_run(tmp_path, REPORTS)
    rc = main(["triage", str(out), "--kind", "timeout", "--json"])
    captured = capsys.readouterr()
    payload = json.loads(captured.out)
    assert rc == 0
    assert payload["groups"] == {}
    assert payload["filter_kinds"] == ["timeout"]
    assert payload["shown_findings"] == 0
    assert "filter kinds: timeout" in captured.err


def test_triage_unknown_kind_rejected(tmp_path, capsys):
    out = _write_run(tmp_path, REPORTS)
    rc = main(["triage", str(out), "--kind", "bogus"])
    captured = capsys.readouterr()
    assert rc == 2
    assert captured.out == ""
    assert "unknown difference kind: bogus" in captured.err
    assert "valid kinds: exit_code, signal, crash, timeout, stdout" in captured.err


def test_triage_unknown_kind_checked_before_directory(tmp_path, capsys):
    rc = main(["triage", str(tmp_path / "missing"), "--kind", "bogus"])
    captured = capsys.readouterr()
    assert rc == 2
    assert "unknown difference kind" in captured.err
    assert "no summary.json" not in captured.err


def test_triage_kind_integration_with_real_campaign(tmp_path, capsys):
    left = tmp_path / "left.py"
    left.write_text(
        "import sys\n"
        "from pathlib import Path\n"
        "data = Path(sys.argv[1]).read_bytes()\n"
        "if data == b'X':\n"
        "    raise ValueError('boom')\n"
        "sys.exit(1)\n",
        encoding="utf-8",
    )
    right = tmp_path / "right.py"
    right.write_text("import sys\nsys.exit(0)\n", encoding="utf-8")
    out = tmp_path / "out"
    report = campaign(
        Target((sys.executable, str(left), "@@")),
        Target((sys.executable, str(right), "@@")),
        [b"X", b"Y"],
        out,
        iterations=0,
        timeout=10.0,
        rng_seed=0,
    )
    assert [finding.difference_kind for finding in report.findings] == [
        "crash",
        "exit_code",
    ]

    assert main(["triage", str(out), "--kind", "crash"]) == 1
    crash_out = capsys.readouterr()
    assert "finding-000" in crash_out.out
    assert "finding-001" not in crash_out.out
    assert "1 findings in 1 groups" in crash_out.err

    assert main(["triage", str(out), "--kind", "exit_code"]) == 1
    code_out = capsys.readouterr()
    assert "finding-001" in code_out.out
    assert "finding-000" not in code_out.out
    assert "1 findings in 1 groups" in code_out.err

    assert main(["triage", str(out), "--kind", "signal"]) == 0
    signal_out = capsys.readouterr()
    assert signal_out.out == ""
    assert "0 findings in 0 groups" in signal_out.err
