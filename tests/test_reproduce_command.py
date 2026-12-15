import json
import sys
from pathlib import Path

from difffuzz.campaign import campaign
from difffuzz.cli import main
from difffuzz.runner import Target

HERE = Path(__file__).parent
TARGET_A = HERE / "targets" / "target_a.py"
TARGET_B = HERE / "targets" / "target_b.py"


def _run_campaign(out):
    return campaign(
        Target((sys.executable, str(TARGET_A))),
        Target((sys.executable, str(TARGET_B))),
        [b"FZdiff"],
        iterations=0,
        out_dir=out,
        timeout=10.0,
    )


def test_report_has_reproduce_command(tmp_path):
    out = tmp_path / "out"
    report = _run_campaign(out)
    assert len(report.findings) == 1
    finding = report.findings[0]
    payload = finding.report()
    assert payload["reproduce_command"] == f"difffuzz reproduce {finding.directory / 'seed.json'}"
    assert payload["minimise_command"] == f"difffuzz minimise {finding.directory / 'seed.json'}"
    saved = json.loads((finding.directory / "report.json").read_text(encoding="utf-8"))
    assert saved["reproduce_command"] == payload["reproduce_command"]


def test_triage_shows_reproduce_command(tmp_path, capsys):
    out = tmp_path / "out"
    _run_campaign(out)
    rc = main(["triage", str(out)])
    text = capsys.readouterr().out
    assert rc == 1
    assert "reproduce: difffuzz reproduce" in text
    assert "seed.json" in text


def test_no_finding_no_report(tmp_path):
    out = tmp_path / "out"
    report = campaign(
        Target((sys.executable, str(TARGET_A))),
        Target((sys.executable, str(TARGET_A))),
        [b"same"],
        iterations=0,
        out_dir=out,
        timeout=10.0,
    )
    assert report.findings == []
    assert not list(out.glob("finding-*/report.json"))


def test_reproduce_command_works_when_run(tmp_path, capsys):
    out = tmp_path / "out"
    report = _run_campaign(out)
    seed = report.findings[0].directory / "seed.json"
    rc = main(["reproduce", str(seed), "--json"])
    payload = json.loads(capsys.readouterr().out)
    assert rc == 0
    assert payload["reproduced"] is True
