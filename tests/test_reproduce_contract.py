"""Contract tests for reproduce and minimise: exact text and exact exit codes."""

import json
import sys
from pathlib import Path

from difffuzz.cli import main

TARGETS = Path(__file__).parent / "targets"


def write_seed(tmp_path, data, signature, name="seed.json"):
    """A seed file for target_a and target_b."""
    path = tmp_path / name
    path.write_text(
        json.dumps(
            {
                "left": [sys.executable, str(TARGETS / "target_a.py")],
                "right": [sys.executable, str(TARGETS / "target_b.py")],
                "input_hex": data.hex(),
                "signature": signature,
                "timeout": 10.0,
            }
        ),
        encoding="utf-8",
    )
    return path


def test_reproduce_with_a_valid_seed_exits_0(tmp_path, capsys):
    """The saved failure is still there: exit 0 and one exact line."""
    path = write_seed(tmp_path, b"FZdiff", "exit:0 || exit:2")
    assert main(["reproduce", str(path)]) == 0
    out, err = capsys.readouterr()
    assert out == ("difffuzz: reproduced: exit:0 vs exit:2  6 bytes  signature: exit:0 || exit:2\n")
    assert err == ""


def test_reproduce_with_a_seed_that_no_longer_differs_exits_1(tmp_path, capsys):
    """The two targets agree now: exit 1, and the seed is named."""
    path = write_seed(tmp_path, b"harmless", "exit:0 || exit:2")
    assert main(["reproduce", str(path)]) == 1
    out, err = capsys.readouterr()
    assert out == (
        "difffuzz: no longer fails: the two targets agree now  exit:0 vs exit:0  "
        "signature: exit:0 || exit:0\n"
        "difffuzz: the seed expected: exit:0 || exit:2\n"
    )
    assert err == ""


def test_reproduce_with_a_seed_that_changed_its_signature_exits_1(tmp_path, capsys):
    """A different difference is not the saved bug: exit 1."""
    path = write_seed(tmp_path, b"FZdiff", "exit:0 || exit:9")
    assert main(["reproduce", str(path)]) == 1
    out, _err = capsys.readouterr()
    assert out.startswith("difffuzz: no longer fails: the two targets still disagree, but")
    assert "signature: exit:0 || exit:2\n" in out


def test_reproduce_with_a_corrupt_seed_exits_2(tmp_path, capsys):
    """A seed that is not JSON: exit 2 and the reason on stderr."""
    path = tmp_path / "seed.json"
    path.write_text("{not json", encoding="utf-8")
    assert main(["reproduce", str(path)]) == 2
    out, err = capsys.readouterr()
    assert out == ""
    assert err.startswith(f"difffuzz: invalid JSON in {path}: ")


def test_reproduce_with_a_seed_that_is_not_an_object_exits_2(tmp_path, capsys):
    """A JSON list is not a seed: exit 2."""
    path = tmp_path / "seed.json"
    path.write_text("[1, 2, 3]", encoding="utf-8")
    assert main(["reproduce", str(path)]) == 2
    assert capsys.readouterr().err == f"difffuzz: {path} is not a JSON object\n"


def test_reproduce_with_a_seed_without_an_input_exits_2(tmp_path, capsys):
    """A seed with no input_hex, input or input_file: exit 2."""
    path = tmp_path / "seed.json"
    path.write_text(json.dumps({"left": ["a"], "right": ["b"]}), encoding="utf-8")
    assert main(["reproduce", str(path)]) == 2
    assert capsys.readouterr().err == (
        f"difffuzz: {path} has no input: give input_hex, input or input_file\n"
    )


def test_minimise_of_an_input_that_cannot_shrink(tmp_path, capsys):
    """`FZdiff` is already minimal: the size stays 6 and the file is written."""
    path = write_seed(tmp_path, b"FZdiff", "exit:0 || exit:2")
    out_file = tmp_path / "small.bin"
    assert main(["minimise", str(path), "--out", str(out_file)]) == 0
    out, err = capsys.readouterr()
    assert out.splitlines() == [
        "difffuzz: 6 bytes -> 6 bytes, still failing: exit:0 || exit:2",
        f"difffuzz: wrote {out_file}",
    ]
    assert err == ""
    assert out_file.read_bytes() == b"FZdiff"


def test_minimise_json_reports_no_reduction(tmp_path, capsys):
    """The JSON report of a minimal input says the two sizes are equal."""
    path = write_seed(tmp_path, b"FZdiff", "exit:0 || exit:2")
    assert main(["minimise", str(path), "--json", "--out", str(tmp_path / "s.bin")]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["reproduced"] is True
    assert payload["original_size"] == 6
    assert payload["minimised_size"] == 6
    assert payload["input_hex"] == "465a64696666"
    assert payload["signature"] == "exit:0 || exit:2"
    assert payload["attempts"] > 0
