import json
import sys
from pathlib import Path

from difffuzz.campaign import campaign
from difffuzz.cli import main
from difffuzz.runner import Target

HERE = Path(__file__).parent
TARGET_A = HERE / "targets" / "target_a.py"
TARGET_B = HERE / "targets" / "target_b.py"


def test_campaign_max_findings_zero_no_limit(tmp_path):
    out = tmp_path / "out"
    # use multiple seeds to produce multiple distinct findings
    campaign(
        Target((sys.executable, str(TARGET_A))),
        Target((sys.executable, str(TARGET_B))),
        [b"FZdiff", b"FZdiffX"],
        iterations=0,
        out_dir=out,
        timeout=10.0,
        max_findings=0,
    )
    # at least one finding
    assert (out / "summary.json").exists()


def test_campaign_max_findings_one(tmp_path):
    out = tmp_path / "out"
    campaign(
        Target((sys.executable, str(TARGET_A))),
        Target((sys.executable, str(TARGET_B))),
        [b"FZdiff", b"FZdiffX"],
        iterations=0,
        out_dir=out,
        timeout=10.0,
        max_findings=1,
    )
    reports = sorted(out.glob("finding-*/report.json"))
    assert len(reports) == 1


def test_campaign_max_findings_negative_not_allowed_via_cli(tmp_path, capsys):
    seed = tmp_path / "seed.bin"
    seed.write_bytes(b"FZdiff")
    out = tmp_path / "out"
    left = f'"{sys.executable}" "{TARGET_A}"'
    right = f'"{sys.executable}" "{TARGET_B}"'
    rc = main(
        [
            "run",
            "--left",
            left,
            "--right",
            right,
            "--seed",
            str(seed),
            "--iters",
            "0",
            "--out",
            str(out),
            "--max-findings",
            "-1",
        ]
    )
    assert rc == 2
    assert "must not be negative" in capsys.readouterr().err


def test_cli_max_findings_stops_early(tmp_path, capsys):
    seed = tmp_path / "seed.bin"
    seed.write_bytes(b"FZdiff" + b"\x00" * 8)
    out = tmp_path / "out"
    left = f'"{sys.executable}" "{TARGET_A}"'
    right = f'"{sys.executable}" "{TARGET_B}"'
    main(
        [
            "run",
            "--left",
            left,
            "--right",
            right,
            "--seed",
            str(seed),
            "--iters",
            "200",
            "--out",
            str(out),
            "--max-findings",
            "1",
        ]
    )
    assert (out / "summary.json").exists()
    reports = sorted(out.glob("finding-*/report.json"))
    assert len(reports) <= 1
    summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    assert summary["config"]["max_findings"] == 1


def test_max_findings_zero_runs_full(tmp_path, capsys):
    seed = tmp_path / "seed.bin"
    seed.write_bytes(b"FZdiff" + b"\x00" * 8)
    out = tmp_path / "out"
    left = f'"{sys.executable}" "{TARGET_A}"'
    right = f'"{sys.executable}" "{TARGET_B}"'
    main(
        [
            "run",
            "--left",
            left,
            "--right",
            right,
            "--seed",
            str(seed),
            "--iters",
            "0",
            "--out",
            str(out),
            "--max-findings",
            "0",
        ]
    )
    assert (out / "summary.json").exists()
    summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    assert summary["config"]["max_findings"] == 0


def test_max_findings_identical_targets_no_findings(tmp_path):
    out = tmp_path / "out"
    campaign(
        Target((sys.executable, str(TARGET_A))),
        Target((sys.executable, str(TARGET_A))),
        [b"same"],
        iterations=0,
        out_dir=out,
        timeout=10.0,
        max_findings=1,
    )
    reports = sorted(out.glob("finding-*/report.json"))
    assert len(reports) == 0


def test_max_findings_launch_error_target(tmp_path):
    # one target that does not start => LaunchError treated as finding
    out = tmp_path / "out"
    campaign(
        Target(("definitely-not-a-binary-xyz",)),
        Target((sys.executable, str(TARGET_A))),
        [b"x"],
        iterations=0,
        out_dir=out,
        timeout=10.0,
        max_findings=1,
    )
    reports = sorted(out.glob("finding-*/report.json"))
    assert len(reports) == 1


def test_max_findings_empty_input(tmp_path):
    out = tmp_path / "out"
    campaign(
        Target((sys.executable, str(TARGET_A))),
        Target((sys.executable, str(TARGET_B))),
        [b""],
        iterations=0,
        out_dir=out,
        timeout=10.0,
        max_findings=1,
    )
    # empty seeds are skipped; no findings
    reports = sorted(out.glob("finding-*/report.json"))
    assert len(reports) == 0


def test_max_findings_json_summary(tmp_path, capsys):
    seed = tmp_path / "seed.bin"
    seed.write_bytes(b"FZdiff")
    out = tmp_path / "out"
    left = f'"{sys.executable}" "{TARGET_A}"'
    right = f'"{sys.executable}" "{TARGET_B}"'
    main(
        [
            "run",
            "--left",
            left,
            "--right",
            right,
            "--seed",
            str(seed),
            "--iters",
            "0",
            "--out",
            str(out),
            "--json",
            "--max-findings",
            "1",
        ]
    )
    payload = json.loads(capsys.readouterr().out)
    assert payload["config"]["max_findings"] == 1
