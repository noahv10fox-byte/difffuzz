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
    campaign(
        Target((sys.executable, str(TARGET_A))),
        Target((sys.executable, str(TARGET_B))),
        [b"FZdiff"],
        iterations=0,
        out_dir=out,
        timeout=10.0,
    )


def test_minimise_directory(tmp_path, capsys):
    out = tmp_path / "out"
    _run_campaign(out)
    rc = main(["minimise", str(out)])
    text = capsys.readouterr().out
    assert rc == 0
    assert "finding-000" in text
    assert (out / "finding-000" / "minimised.bin").exists()


def test_minimise_directory_json(tmp_path, capsys):
    out = tmp_path / "out"
    _run_campaign(out)
    rc = main(["minimise", str(out), "--json"])
    payload = json.loads(capsys.readouterr().out)
    assert rc == 0
    assert "results" in payload
    assert payload["results"][0]["finding"] == "finding-000"
    assert payload["results"][0]["reproduced"] is True


def test_minimise_directory_no_findings(tmp_path, capsys):
    out = tmp_path / "out"
    out.mkdir()
    rc = main(["minimise", str(out)])
    err = capsys.readouterr().err
    assert rc == 2
    assert "no seed.json" in err


def test_minimise_single_seed_still_works(tmp_path, capsys):
    out = tmp_path / "out"
    _run_campaign(out)
    seed = out / "finding-000" / "seed.json"
    rc = main(["minimise", str(seed)])
    assert rc == 0
    assert (out / "finding-000" / "minimised.bin").exists()
