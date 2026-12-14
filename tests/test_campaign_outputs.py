import json
import sys
from pathlib import Path

from difffuzz.campaign import campaign
from difffuzz.runner import Target
from difffuzz.triage import Judge

HERE = Path(__file__).parent
TARGET_A = str(HERE / "targets" / "target_a.py")
TARGET_B = str(HERE / "targets" / "target_b.py")


def test_campaign_saves_stdout_and_stderr_files(tmp_path):
    out = tmp_path / "findings"
    left = Target((sys.executable, TARGET_A))
    right = Target((sys.executable, TARGET_B))
    report = campaign(left, right, [b"FZdiff"], iterations=0, out_dir=out, timeout=10.0)
    assert report.findings
    finding_dir = out / "finding-000"
    for name in ("left.stdout.bin", "right.stdout.bin", "left.stderr.bin", "right.stderr.bin"):
        assert (finding_dir / name).exists()
    report_json = json.loads((finding_dir / "report.json").read_text(encoding="utf-8"))
    assert "stdout_size" in report_json["left"]
    assert "stderr_size" in report_json["right"]
    assert report_json["left"]["stdout_size"] == len((finding_dir / "left.stdout.bin").read_bytes())


def test_campaign_identical_binaries_no_findings(tmp_path):
    out = tmp_path / "findings"
    cmd = Target((sys.executable, "-c", "import sys; sys.exit(0)"))
    report = campaign(cmd, cmd, [b"x"], iterations=0, out_dir=out, timeout=10.0)
    assert not report.findings
    assert not list(out.glob("finding-*"))


def test_campaign_one_side_does_not_start(tmp_path):
    out = tmp_path / "findings"
    left = Target(("definitely-not-a-binary-xyz",))
    right = Target((sys.executable, "-c", "import sys; sys.exit(0)"))
    report = campaign(left, right, [b"x"], iterations=0, out_dir=out, timeout=10.0)
    assert report.findings
    report_json = json.loads((out / "finding-000" / "report.json").read_text(encoding="utf-8"))
    assert report_json["left"]["kind"] == "exit:127"


def test_campaign_empty_output_has_zero_sizes(tmp_path):
    cmd = Target((sys.executable, "-c", "import sys; sys.exit(0)"))
    right = Target((sys.executable, "-c", "import sys; print('hi'); sys.exit(0)"))
    out2 = tmp_path / "findings2"
    judge = Judge(compare_stdout=True)
    report2 = campaign(cmd, right, [b"x"], iterations=0, out_dir=out2, timeout=10.0, judge=judge)
    assert report2.findings
    rj = json.loads((out2 / "finding-000" / "report.json").read_text(encoding="utf-8"))
    assert rj["left"]["stdout_size"] == 0


def test_campaign_minimal_input_one_byte(tmp_path):
    out = tmp_path / "findings"
    left = Target((sys.executable, TARGET_A))
    right = Target((sys.executable, TARGET_B))
    report = campaign(left, right, [b"FZdiff"], iterations=0, out_dir=out, timeout=10.0)
    assert report.findings
