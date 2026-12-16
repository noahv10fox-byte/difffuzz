import json

from difffuzz.cli import main


def test_triage_limit_default_none(tmp_path, capsys):
    crash = tmp_path / "crash.bin"
    crash.write_bytes(bytes([0x41, 0x00, 0x42]))
    rc = main(["triage", str(crash), "--json"])
    out = capsys.readouterr()
    assert rc == 0
    payload = json.loads(out.out)
    assert payload["limit"] is None
    assert len(payload["entries"]) == 3


def test_triage_limit_caps_entries(tmp_path, capsys):
    crash = tmp_path / "crash.bin"
    crash.write_bytes(bytes([0x41, 0x00, 0x42, 0x43, 0x44]))
    rc = main(["triage", str(crash), "--limit", "2", "--json"])
    out = capsys.readouterr()
    assert rc == 0
    payload = json.loads(out.out)
    assert payload["limit"] == 2
    assert len(payload["entries"]) == 2
    assert payload["entries"][0]["offset"] == 0
    assert payload["entries"][1]["offset"] == 1


def test_triage_limit_zero(tmp_path, capsys):
    crash = tmp_path / "crash.bin"
    crash.write_bytes(bytes([0x41, 0x00, 0x42]))
    rc = main(["triage", str(crash), "--limit", "0", "--json"])
    out = capsys.readouterr()
    assert rc == 0
    payload = json.loads(out.out)
    assert payload["limit"] == 0
    assert len(payload["entries"]) == 0


def test_triage_limit_negative_errors(tmp_path, capsys):
    crash = tmp_path / "crash.bin"
    crash.write_bytes(bytes([0x41]))
    rc = main(["triage", str(crash), "--limit", "-1"])
    out = capsys.readouterr()
    assert rc == 2
    assert "must not be negative" in out.err
