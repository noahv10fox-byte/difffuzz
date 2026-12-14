import json
import sys
import textwrap
from pathlib import Path

from difffuzz.cli import main
from difffuzz.reproduce import load_seed, replay

HERE = Path(__file__).parent


def write_seed(tmp_path, left, right, data=b"x", name="seed.json"):
    document = {
        "left": left,
        "right": right,
        "input_hex": data.hex(),
        "timeout": 10.0,
    }
    path = tmp_path / name
    path.write_text(json.dumps(document), encoding="utf-8")
    return path


def test_replay_identical_binaries_are_stable_agreement(tmp_path):
    cmd = [sys.executable, "-c", "import sys; sys.exit(0)"]
    seed = load_seed(write_seed(tmp_path, cmd, cmd))
    result = replay(seed, repeats=3)
    assert result.reproduced is False
    assert result.stable is True
    assert result.disagreements == 0
    assert result.runs == 3


def test_replay_one_side_does_not_start_is_stable(tmp_path):
    cmd_ok = [sys.executable, "-c", "import sys; sys.exit(0)"]
    cmd_bad = ["definitely-not-a-binary-xyz"]
    seed = load_seed(write_seed(tmp_path, cmd_bad, cmd_ok))
    result = replay(seed, repeats=2)
    assert result.reproduced is True
    assert result.stable is True
    assert result.disagreements == 2


def test_replay_empty_output_has_no_diff_offset(tmp_path):
    cmd = [sys.executable, "-c", "import sys; sys.exit(0)"]
    seed = load_seed(write_seed(tmp_path, cmd, cmd, data=b"x"))
    result = replay(seed)
    assert result.first_diff_offset is None
    assert result.left_byte is None
    assert result.right_byte is None


def test_replay_unstable_output_is_not_stable(tmp_path):
    counter = tmp_path / "counter.txt"
    counter.write_text("0", encoding="utf-8")
    script = tmp_path / "flip.py"
    script.write_text(
        textwrap.dedent(
            f"""
            import pathlib, sys
            p = pathlib.Path({str(counter)!r})
            n = int(p.read_text())
            p.write_text(str(n + 1))
            sys.exit(0 if n % 2 == 0 else 1)
            """
        ),
        encoding="utf-8",
    )
    left = [sys.executable, str(script)]
    right = [sys.executable, "-c", "import sys; sys.exit(0)"]
    seed = load_seed(write_seed(tmp_path, left, right))
    result = replay(seed, repeats=2)
    assert result.runs == 2
    assert result.disagreements == 1
    assert result.stable is False


def test_cli_reproduce_repeat_json_reports_stability(tmp_path, capsys):
    cmd = [sys.executable, "-c", "import sys; sys.exit(0)"]
    seed_path = write_seed(tmp_path, cmd, cmd)
    rc = main(["reproduce", str(seed_path), "--repeat", "2", "--json"])
    assert rc in (0, 1)
    import json as _json

    payload = _json.loads(capsys.readouterr().out)
    assert payload["runs"] == 2
    assert payload["stable"] is True
    assert payload["disagreements"] == 0
