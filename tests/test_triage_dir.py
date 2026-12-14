import json
import sys
from pathlib import Path

from difffuzz.campaign import campaign
from difffuzz.cli import main
from difffuzz.runner import Target

HERE = Path(__file__).parent
TARGET_A = HERE / "targets" / "target_a.py"
TARGET_B = HERE / "targets" / "target_b.py"


def test_report_contains_dir(tmp_path):
    out = tmp_path / "out"
    campaign(
        Target((sys.executable, str(TARGET_A))),
        Target((sys.executable, str(TARGET_B))),
        [b"FZdiff"],
        iterations=0,
        out_dir=out,
        timeout=10.0,
    )
    report = json.loads((out / "finding-000" / "report.json").read_text(encoding="utf-8"))
    assert report["dir"] == str(out / "finding-000")


def test_triage_shows_dir(tmp_path, capsys):
    out = tmp_path / "out"
    campaign(
        Target((sys.executable, str(TARGET_A))),
        Target((sys.executable, str(TARGET_B))),
        [b"FZdiff"],
        iterations=0,
        out_dir=out,
        timeout=10.0,
    )
    rc = main(["triage", str(out)])
    text = capsys.readouterr().out
    assert rc == 1
    assert "dirs:" in text
    assert "finding-000" in text


def test_triage_json_contains_dir(tmp_path, capsys):
    out = tmp_path / "out"
    campaign(
        Target((sys.executable, str(TARGET_A))),
        Target((sys.executable, str(TARGET_B))),
        [b"FZdiff"],
        iterations=0,
        out_dir=out,
        timeout=10.0,
    )
    rc = main(["triage", str(out), "--json"])
    payload = json.loads(capsys.readouterr().out)
    assert rc == 1
    # groups is dict signature -> list of reports
    group = next(iter(payload["groups"].values()))
    assert group[0]["dir"].endswith("finding-000")


def test_triage_empty_dir_no_findings(tmp_path, capsys):
    # identical targets => no findings, no dir lines
    out = tmp_path / "out"
    campaign(
        Target((sys.executable, str(TARGET_A))),
        Target((sys.executable, str(TARGET_A))),
        [b"same"],
        iterations=0,
        out_dir=out,
        timeout=10.0,
    )
    rc = main(["triage", str(out)])
    text = capsys.readouterr().out
    assert rc == 0
    assert "dirs:" not in text


def test_triage_missing_summary(tmp_path, capsys):
    rc = main(["triage", str(tmp_path / "nope")])
    err = capsys.readouterr().err
    assert rc == 2
    assert "no summary.json" in err
