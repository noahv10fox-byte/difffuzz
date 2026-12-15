from pathlib import Path

from difffuzz.campaign import campaign
from difffuzz.runner import Target


def _py(script: str, tmp_path: Path, name: str) -> Target:
    p = tmp_path / name
    p.write_text(script, encoding="utf-8")
    return Target.parse(f"python {p} @@")


def test_ignore_kind_skips_exit_code_difference(tmp_path):
    left = _py("import sys; sys.exit(1)", tmp_path, "l.py")
    right = _py("import sys; sys.exit(0)", tmp_path, "r.py")
    report = campaign(
        left,
        right,
        [b"x"],
        tmp_path / "out",
        iterations=0,
        ignore_kinds={"exit_code"},
    )
    assert report.findings == []
    assert report.summary()["config"]["ignore_kinds"] == ["exit_code"]


def test_ignore_kind_keeps_other_kinds(tmp_path):
    # stdout differs -> kind "stdout" when compare_stdout is on
    left = _py("print('A')", tmp_path, "l.py")
    right = _py("print('B')", tmp_path, "r.py")
    from difffuzz.triage import Judge

    report = campaign(
        left,
        right,
        [b"x"],
        tmp_path / "out",
        iterations=0,
        judge=Judge(compare_stdout=True),
        ignore_kinds={"exit_code"},
    )
    assert len(report.findings) == 1
    assert report.findings[0].difference_kind == "stdout"


def test_no_ignore_kind_reports_normally(tmp_path):
    left = _py("import sys; sys.exit(1)", tmp_path, "l.py")
    right = _py("import sys; sys.exit(0)", tmp_path, "r.py")
    report = campaign(left, right, [b"x"], tmp_path / "out", iterations=0)
    assert len(report.findings) == 1
    assert report.findings[0].difference_kind == "exit_code"


def test_ignore_kind_identical_targets(tmp_path):
    same = _py("import sys; sys.exit(0)", tmp_path, "s.py")
    report = campaign(same, same, [b""], tmp_path / "out", iterations=0, ignore_kinds={"exit_code"})
    assert report.findings == []
