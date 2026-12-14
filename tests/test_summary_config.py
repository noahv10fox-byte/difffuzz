import json
import sys
from pathlib import Path

from difffuzz.campaign import campaign
from difffuzz.cli import main
from difffuzz.runner import Target

HERE = Path(__file__).parent
TARGET_A = str(HERE / "targets" / "target_a.py")
TARGET_B = str(HERE / "targets" / "target_b.py")


def test_summary_contains_config(tmp_path):
    out = tmp_path / "findings"
    left = Target((sys.executable, TARGET_A))
    right = Target((sys.executable, TARGET_B))
    campaign(left, right, [b"FZdiff"], iterations=0, out_dir=out, timeout=10.0, rng_seed=7)
    summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    assert summary["schema_version"] == 1
    cfg = summary["config"]
    assert cfg["left"] == list(left.argv)
    assert cfg["right"] == list(right.argv)
    assert cfg["timeout"] == 10.0
    assert cfg["iterations"] == 0
    assert cfg["rng_seed"] == 7
    assert cfg["compare_stdout"] is False
    assert cfg["shrink"] is True
    assert cfg["seeds"] == 1


def test_summary_config_identical_binaries(tmp_path):
    out = tmp_path / "findings"
    cmd = Target((sys.executable, "-c", "import sys; sys.exit(0)"))
    campaign(cmd, cmd, [b"x"], iterations=0, out_dir=out, timeout=10.0)
    summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    assert summary["findings"] == 0
    assert summary["config"]["left"] == summary["config"]["right"]


def test_summary_config_one_side_does_not_start(tmp_path):
    out = tmp_path / "findings"
    left = Target(("definitely-not-a-binary-xyz",))
    right = Target((sys.executable, "-c", "import sys; sys.exit(0)"))
    campaign(left, right, [b"x"], iterations=0, out_dir=out, timeout=10.0)
    summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    assert summary["findings"] >= 1
    assert summary["config"]["left"][0] == "definitely-not-a-binary-xyz"


def test_summary_config_empty_output(tmp_path):
    out = tmp_path / "findings"
    cmd = Target((sys.executable, "-c", "import sys; sys.exit(0)"))
    campaign(cmd, cmd, [b""], iterations=0, out_dir=out, timeout=10.0)
    summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    assert summary["config"]["seeds"] == 1
    assert summary["findings"] == 0


def test_triage_shows_config(capsys, tmp_path):
    out = tmp_path / "findings"
    left = Target((sys.executable, TARGET_A))
    right = Target((sys.executable, TARGET_B))
    campaign(left, right, [b"FZdiff"], iterations=0, out_dir=out, timeout=10.0)
    rc = main(["triage", str(out)])
    err = capsys.readouterr().err
    assert rc == 1
    assert "left:" in err
    assert "right:" in err
