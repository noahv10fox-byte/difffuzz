"""Tests for loading seeds from a directory."""

import json
import sys
from pathlib import Path

from difffuzz.cli import main

HERE = Path(__file__).parent
TARGET_A = HERE / "targets" / "target_a.py"
TARGET_B = HERE / "targets" / "target_b.py"


def _command(tmp_path):
    left = f'"{sys.executable}" "{TARGET_A}"'
    right = f'"{sys.executable}" "{TARGET_B}"'
    return left, right


def test_seed_directory_reads_all_files(tmp_path, capsys):
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / "b.bin").write_bytes(b"FZcrash")
    (corpus / "a.bin").write_bytes(b"FZdiff")
    out = tmp_path / "out"
    left, right = _command(tmp_path)
    rc = main(
        [
            "run",
            "--left",
            left,
            "--right",
            right,
            "--seed",
            str(corpus),
            "--iters",
            "0",
            "--no-minimize",
            "--out",
            str(out),
            "--json",
        ]
    )
    payload = json.loads(capsys.readouterr().out)
    assert rc == 1
    assert payload["findings"] == 2
    assert payload["config"]["seeds"] == 2
    summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    assert summary["config"]["seeds"] == 2


def test_seed_directory_ignores_subdirectories(tmp_path, capsys):
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / "seed.bin").write_bytes(b"FZdiff")
    (corpus / "nested").mkdir()
    (corpus / "nested" / "ignored.bin").write_bytes(b"FZcrash")
    out = tmp_path / "out"
    left, right = _command(tmp_path)
    rc = main(
        [
            "run",
            "--left",
            left,
            "--right",
            right,
            "--seed",
            str(corpus),
            "--iters",
            "0",
            "--no-minimize",
            "--out",
            str(out),
            "--json",
        ]
    )
    payload = json.loads(capsys.readouterr().out)
    assert rc == 1
    assert payload["config"]["seeds"] == 1
    assert payload["findings"] == 1


def test_seed_empty_directory_is_an_error(tmp_path, capsys):
    corpus = tmp_path / "empty"
    corpus.mkdir()
    left, right = _command(tmp_path)
    rc = main(
        [
            "run",
            "--left",
            left,
            "--right",
            right,
            "--seed",
            str(corpus),
            "--iters",
            "0",
            "--out",
            str(tmp_path / "out"),
        ]
    )
    err = capsys.readouterr().err
    assert rc == 2
    assert f"no seed files found in {corpus}" in err


def test_seed_directory_with_only_subdirectories_is_an_error(tmp_path, capsys):
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / "nested").mkdir()
    left, right = _command(tmp_path)
    rc = main(
        [
            "run",
            "--left",
            left,
            "--right",
            right,
            "--seed",
            str(corpus),
            "--iters",
            "0",
            "--out",
            str(tmp_path / "out"),
        ]
    )
    assert rc == 2
    assert "no seed files found" in capsys.readouterr().err


def test_seed_directory_is_sorted_by_file_name(tmp_path, capsys):
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / "b.bin").write_bytes(b"FZdiff")
    (corpus / "a.bin").write_bytes(b"FZcrash")
    out = tmp_path / "out"
    left, right = _command(tmp_path)
    rc = main(
        [
            "run",
            "--left",
            left,
            "--right",
            right,
            "--seed",
            str(corpus),
            "--iters",
            "0",
            "--no-minimize",
            "--out",
            str(out),
            "--json",
        ]
    )
    payload = json.loads(capsys.readouterr().out)
    assert rc == 1
    assert payload["findings"] == 2
    assert "crash" in payload["signatures"][0]
    assert payload["signatures"][1] == "exit:0 || exit:2"


def test_mixed_seed_file_and_directory(tmp_path, capsys):
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / "one.bin").write_bytes(b"FZdiff")
    extra = tmp_path / "extra.bin"
    extra.write_bytes(b"FZcrash")
    out = tmp_path / "out"
    left, right = _command(tmp_path)
    rc = main(
        [
            "run",
            "--left",
            left,
            "--right",
            right,
            "--seed",
            str(extra),
            "--seed",
            str(corpus),
            "--iters",
            "0",
            "--no-minimize",
            "--out",
            str(out),
            "--json",
        ]
    )
    payload = json.loads(capsys.readouterr().out)
    assert rc == 1
    assert payload["config"]["seeds"] == 2
    assert payload["findings"] == 2
