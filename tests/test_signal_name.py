from difffuzz.campaign import Finding
from difffuzz.runner import Outcome
from difffuzz.triage import signal_name


def test_signal_name_maps_common_signals():
    assert signal_name(-11) == "SIGSEGV"
    assert signal_name(-6) == "SIGABRT"
    assert signal_name(-9) == "SIGKILL"


def test_signal_name_none_for_non_signal():
    assert signal_name(0) is None
    assert signal_name(1) is None
    assert signal_name(-999) is None


def test_report_includes_signal_name(tmp_path):
    left = Outcome(code=-11, timed_out=False, stderr=b"boom", stdout=b"", duration_ms=1)
    right = Outcome(code=0, timed_out=False, stderr=b"", stdout=b"", duration_ms=1)
    finding = Finding(
        index=1,
        reason="signal:11 vs exit:0",
        signature="signal:11|boom",
        data=b"AAAA",
        original_size=4,
        left=left,
        right=right,
        directory=tmp_path / "001",
        difference_kind="signal",
    )
    report = finding.report()
    assert report["schema_version"] == 1
    assert report["left"]["signal"] == "SIGSEGV"
    assert report["right"]["signal"] is None


def test_report_signal_name_for_exit_code(tmp_path):
    left = Outcome(code=1, timed_out=False, stderr=b"", stdout=b"", duration_ms=1)
    right = Outcome(code=0, timed_out=False, stderr=b"", stdout=b"", duration_ms=1)
    finding = Finding(
        index=1,
        reason="exit:1 vs exit:0",
        signature="exit:1",
        data=b"",
        original_size=0,
        left=left,
        right=right,
        directory=tmp_path / "001",
        difference_kind="exit_code",
    )
    report = finding.report()
    assert report["left"]["signal"] is None
    assert report["right"]["signal"] is None
