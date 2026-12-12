"""Tests for reproduce and minimise: replay one saved input, then shrink it."""

import json
import sys
from pathlib import Path

import pytest

from difffuzz.campaign import campaign
from difffuzz.cli import main
from difffuzz.reproduce import SeedError, load_seed, minimise, replay
from difffuzz.runner import Target

HERE = Path(__file__).parent
TARGET_A = str(HERE / "targets" / "target_a.py")
TARGET_B = str(HERE / "targets" / "target_b.py")
TARGET_A_TARGET = Target((sys.executable, TARGET_A))
TARGET_B_TARGET = Target((sys.executable, TARGET_B))


def write_seed(tmp_path, data, signature=None, name="seed.json"):
    """Write a seed file for the two test targets."""
    document = {
        "left": [sys.executable, TARGET_A],
        "right": [sys.executable, TARGET_B],
        "input_hex": data.hex(),
        "signature": signature,
        "timeout": 10.0,
    }
    path = tmp_path / name
    path.write_text(json.dumps(document), encoding="utf-8")
    return path


def test_load_seed_reads_the_commands_and_the_input(tmp_path):
    path = write_seed(tmp_path, b"FZdiff", signature="exit:0 || exit:2")
    seed = load_seed(path)
    assert seed.data == b"FZdiff"
    assert seed.left.argv == (sys.executable, TARGET_A)
    assert seed.right.argv == (sys.executable, TARGET_B)
    assert seed.timeout == 10.0
    assert seed.signature == "exit:0 || exit:2"
    assert seed.path == path


def test_load_seed_accepts_a_command_string_and_text_input(tmp_path):
    path = tmp_path / "seed.json"
    path.write_text(
        json.dumps(
            {
                "left": f'"{sys.executable}" "{TARGET_A}"',
                "right": f'"{sys.executable}" "{TARGET_B}"',
                "input": "FZdiff",
            }
        ),
        encoding="utf-8",
    )
    seed = load_seed(path)
    assert seed.data == b"FZdiff"
    assert seed.left.argv == (sys.executable, TARGET_A)


def test_load_seed_accepts_an_input_file(tmp_path):
    (tmp_path / "crash.bin").write_bytes(b"FZcrash")
    path = tmp_path / "seed.json"
    path.write_text(
        json.dumps(
            {
                "left": [sys.executable, TARGET_A],
                "right": [sys.executable, TARGET_B],
                "input_file": "crash.bin",
            }
        ),
        encoding="utf-8",
    )
    assert load_seed(path).data == b"FZcrash"


def test_load_seed_rejects_a_seed_without_an_input(tmp_path):
    path = tmp_path / "seed.json"
    path.write_text(json.dumps({"left": ["a"], "right": ["b"]}), encoding="utf-8")
    with pytest.raises(SeedError, match="no input"):
        load_seed(path)


def test_load_seed_rejects_a_missing_file(tmp_path):
    with pytest.raises(SeedError, match="cannot read seed"):
        load_seed(tmp_path / "missing.json")


def test_load_seed_rejects_bad_json(tmp_path):
    path = tmp_path / "seed.json"
    path.write_text("{not json", encoding="utf-8")
    with pytest.raises(SeedError, match="invalid JSON"):
        load_seed(path)


def test_load_seed_rejects_a_bad_command(tmp_path):
    path = tmp_path / "seed.json"
    path.write_text(
        json.dumps(
            {
                "left": 5,
                "right": ["b"],
                "input_hex": "41",
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(SeedError, match="left must be"):
        load_seed(path)


def test_load_seed_rejects_a_bad_timeout(tmp_path):
    path = tmp_path / "seed.json"
    path.write_text(
        json.dumps(
            {
                "left": ["a"],
                "right": ["b"],
                "input_hex": "41",
                "timeout": 0,
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(SeedError, match="timeout"):
        load_seed(path)


def test_load_seed_rejects_non_hex_input(tmp_path):
    path = tmp_path / "seed.json"
    path.write_text(
        json.dumps(
            {
                "left": ["a"],
                "right": ["b"],
                "input_hex": "zz",
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(SeedError, match="not hexadecimal"):
        load_seed(path)


def test_reproduce_says_the_failure_is_still_there(tmp_path):
    """The input still makes the two targets disagree, with the same signature."""
    seed = load_seed(write_seed(tmp_path, b"FZdiff", signature="exit:0 || exit:2"))
    result = replay(seed)
    assert result.reproduced
    assert result.same_signature is True
    assert result.signature == "exit:0 || exit:2"
    assert "still disagree" in result.detail


def test_reproduce_says_the_failure_is_gone(tmp_path):
    """An input that both targets accept no longer fails."""
    seed = load_seed(write_seed(tmp_path, b"a harmless input"))
    result = replay(seed)
    assert not result.reproduced
    assert result.same_signature is None
    assert "agree" in result.detail


def test_reproduce_reports_a_changed_signature(tmp_path):
    """The targets disagree, but not in the way the seed recorded."""
    seed = load_seed(write_seed(tmp_path, b"FZdiff", signature="exit:0 || exit:9"))
    result = replay(seed)
    assert not result.reproduced
    assert result.same_signature is False
    assert "changed" in result.detail


def test_reproduce_without_a_signature_accepts_any_difference(tmp_path):
    """With no signature in the seed, a difference of any kind counts."""
    result = replay(load_seed(write_seed(tmp_path, b"FZcrash")))
    assert result.reproduced
    assert result.same_signature is None


def test_cli_reproduce_exits_zero_when_it_still_fails(tmp_path, capsys):
    path = write_seed(tmp_path, b"FZdiff", signature="exit:0 || exit:2")
    assert main(["reproduce", str(path)]) == 0
    out = capsys.readouterr().out
    assert "reproduced" in out
    assert "exit:0 vs exit:2" in out


def test_cli_reproduce_exits_one_when_the_failure_is_gone(tmp_path, capsys):
    path = write_seed(tmp_path, b"nothing special here")
    assert main(["reproduce", str(path)]) == 1
    out = capsys.readouterr().out
    assert "no longer fails" in out


def test_cli_reproduce_json_has_the_same_content(tmp_path, capsys):
    path = write_seed(tmp_path, b"FZdiff", signature="exit:0 || exit:2")
    assert main(["reproduce", str(path), "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["reproduced"] is True
    assert payload["same_signature"] is True
    assert payload["signature"] == payload["expected_signature"]
    assert payload["size"] == len(b"FZdiff")
    assert payload["left"]["kind"] == "exit:0"
    assert payload["right"]["kind"] == "exit:2"


def test_cli_reproduce_rejects_a_bad_seed(tmp_path, capsys):
    assert main(["reproduce", str(tmp_path / "missing.json")]) == 2
    assert "cannot read seed" in capsys.readouterr().err


def test_minimise_keeps_the_failure_and_makes_the_input_smaller(tmp_path):
    """The minimised input is smaller and still fails in the same way."""
    data = b"padding padding " + b"FZdiff" + b" more padding"
    seed = load_seed(write_seed(tmp_path, data))
    report = minimise(seed)
    assert report["reproduced"] is True
    assert report["minimised_size"] < report["original_size"]
    smaller = bytes.fromhex(report["input_hex"])
    assert len(smaller) < len(data)
    # Run the smaller input again: it still fails, with the same signature.
    again = replay(load_seed(write_seed(tmp_path, smaller, name="small.json")))
    assert again.reproduced
    assert again.signature == report["signature"]


def test_minimise_reports_that_there_is_nothing_to_shrink(tmp_path):
    report = minimise(load_seed(write_seed(tmp_path, b"nothing special")))
    assert report["reproduced"] is False
    assert report["minimised_size"] == report["original_size"]


def test_cli_minimise_writes_the_smaller_input(tmp_path, capsys):
    data = b"AAAA" + b"FZdiff" + b"BBBBBBBB"
    path = write_seed(tmp_path, data)
    out = tmp_path / "small.bin"
    assert main(["minimise", str(path), "--out", str(out)]) == 0
    smaller = out.read_bytes()
    assert len(smaller) < len(data)
    assert b"FZdiff" in smaller
    text = capsys.readouterr().out
    assert "still failing" in text
    # The smaller input really fails.
    assert replay(load_seed(write_seed(tmp_path, smaller, name="check.json"))).reproduced


def test_cli_minimise_writes_next_to_the_seed_by_default(tmp_path, capsys):
    path = write_seed(tmp_path, b"AAAA" + b"FZdiff" + b"BBBB")
    assert main(["minimise", "--json", str(path)]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["minimised_size"] < payload["original_size"]
    assert (tmp_path / "minimised.bin").exists()
    assert payload["out"] == str(tmp_path / "minimised.bin")


def test_cli_minimise_exits_one_without_a_failure(tmp_path, capsys):
    path = write_seed(tmp_path, b"nothing special")
    assert main(["minimise", str(path)]) == 1
    assert "nothing to minimise" in capsys.readouterr().err


def test_cli_minimise_accepts_the_american_spelling(tmp_path):
    path = write_seed(tmp_path, b"AAAA" + b"FZdiff" + b"BBBB")
    assert main(["minimize", str(path), "--out", str(tmp_path / "a.bin")]) == 0
    assert (tmp_path / "a.bin").exists()


def test_campaign_writes_a_seed_that_reproduces(tmp_path):
    """Every finding carries a seed.json that replay can read."""
    report = campaign(
        TARGET_A_TARGET,
        TARGET_B_TARGET,
        [b"padding FZdiff padding"],
        tmp_path,
        iterations=0,
        timeout=10.0,
    )
    assert len(report.findings) == 1
    seed_file = report.findings[0].directory / "seed.json"
    assert seed_file.exists()
    seed = load_seed(seed_file)
    assert seed.signature == report.findings[0].signature
    result = replay(seed)
    assert result.reproduced
