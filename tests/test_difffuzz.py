"""Tests for difffuzz."""

import json
import sys
from pathlib import Path

import pytest

from difffuzz.campaign import campaign
from difffuzz.cli import main
from difffuzz.mutate import havoc, mutate
from difffuzz.runner import Target, run
from difffuzz.triage import Judge, minimize, normalise

HERE = Path(__file__).parent
TARGET_A = Target((sys.executable, str(HERE / "targets" / "target_a.py")))
TARGET_B = Target((sys.executable, str(HERE / "targets" / "target_b.py")))


def test_run_captures_a_clean_exit():
    outcome = run(TARGET_A, b"hello")
    assert outcome.code == 0
    assert not outcome.timed_out
    assert outcome.stdout.startswith(b"ok")


def test_run_captures_a_crash():
    outcome = run(TARGET_B, b"FZcrash")
    assert outcome.code != 0
    assert Judge().crashed(outcome)


def test_judge_names_the_difference():
    judge = Judge()
    left = run(TARGET_A, b"FZdiff")
    right = run(TARGET_B, b"FZdiff")
    assert judge.why(left) == "exit:0"
    assert judge.why(right) == "exit:2"
    assert judge.compare(left, right) == "exit:0 vs exit:2"


def test_judge_ignores_identical_outcomes():
    judge = Judge()
    assert judge.compare(run(TARGET_A, b"x"), run(TARGET_B, b"x")) is None


def test_two_crashes_have_one_signature():
    judge = Judge()
    first = judge.signature(run(TARGET_B, b"FZcrash one"))
    second = judge.signature(run(TARGET_B, b"FZcrash two!"))
    assert first == second
    assert "crash" in first


def test_stdout_is_only_compared_when_asked():
    judge = Judge(compare_stdout=True)
    data = b"FZleft"
    assert judge.compare(run(TARGET_A, data), run(TARGET_B, data)) is not None


def test_timeout_is_a_result():
    slow = Target((sys.executable, "-c", "import time; time.sleep(5)"))
    outcome = run(slow, b"", timeout=0.2)
    assert outcome.timed_out
    assert Judge().why(outcome) == "timeout"


def test_mutation_is_reproducible():
    import random

    first = mutate(b"seed data", random.Random(7))
    second = mutate(b"seed data", random.Random(7))
    assert first == second
    assert first != b"seed data"


def test_havoc_changes_more():
    import random

    data = bytes(range(64))
    assert havoc(data, random.Random(3)) != data


def test_mutation_never_returns_empty():
    import random

    assert mutate(b"", random.Random(1)) != b""


def test_minimize_shrinks_and_keeps_the_crash():
    data = b"AAAA" + b"FZcrash" + b"BBBBBBBB"
    short = minimize(data, lambda candidate: b"FZcrash" in candidate)
    assert b"FZcrash" in short
    assert len(short) < len(data)


def test_minimize_keeps_one_byte():
    assert len(minimize(b"abcd", lambda candidate: True)) == 1


def test_normalise_removes_addresses():
    assert normalise("fault at 0xdeadbeef") == "fault at 0xADDR"
    assert normalise("line 42") == "line N"


def test_campaign_finds_both_differences(tmp_path):
    report = campaign(
        TARGET_A, TARGET_B, [b"FZdiff", b"FZcrash"], tmp_path, iterations=0, timeout=10.0
    )
    assert len(report.findings) == 2
    signatures = " ".join(finding.signature for finding in report.findings)
    assert "exit:2" in signatures
    assert "crash" in signatures
    for finding in report.findings:
        assert (finding.directory / "input.bin").exists()
        assert (finding.directory / "report.json").exists()
    summary = json.loads((tmp_path / "summary.json").read_text(encoding="utf-8"))
    assert summary["findings"] == 2


def test_campaign_minimises_the_input(tmp_path):
    seed = b"padding padding " + b"FZdiff" + b" more padding"
    report = campaign(TARGET_A, TARGET_B, [seed], tmp_path, iterations=0, timeout=10.0)
    assert len(report.findings) == 1
    finding = report.findings[0]
    assert len(finding.data) < len(seed)
    assert b"FZdiff" in finding.data


def test_campaign_ignores_identical_targets(tmp_path):
    report = campaign(TARGET_A, TARGET_A, [b"FZdiff"], tmp_path, iterations=0)
    assert report.findings == []


def test_campaign_counts_duplicates(tmp_path):
    report = campaign(
        TARGET_A,
        TARGET_B,
        [b"FZdiff", b"FZdiff!!"],
        tmp_path,
        iterations=0,
        timeout=10.0,
        shrink=False,
    )
    assert len(report.findings) == 1
    assert report.duplicates == 1


def test_cli_run_and_triage(tmp_path, capsys):
    seed = tmp_path / "seed.bin"
    seed.write_bytes(b"FZdiff" + b"\x00" * 8)
    out = tmp_path / "out"
    left = f'"{sys.executable}" "{HERE / "targets" / "target_a.py"}"'
    right = f'"{sys.executable}" "{HERE / "targets" / "target_b.py"}"'
    assert (
        main(
            [
                "run",
                "--left",
                left,
                "--right",
                right,
                "--seed",
                str(seed),
                "--iters",
                "0",
                "--out",
                str(out),
            ]
        )
        == 1
    )
    assert (out / "summary.json").exists()
    assert (out / "finding-000" / "input.bin").exists()
    capsys.readouterr()

    assert main(["triage", str(out)]) == 1
    out_text = capsys.readouterr().out
    assert "exit:0 vs exit:2" in out_text


def test_cli_json_summary(tmp_path, capsys):
    seed = tmp_path / "seed.bin"
    seed.write_bytes(b"FZdiff")
    left = f'"{sys.executable}" "{HERE / "targets" / "target_a.py"}"'
    right = f'"{sys.executable}" "{HERE / "targets" / "target_b.py"}"'
    assert (
        main(
            [
                "run",
                "--left",
                left,
                "--right",
                right,
                "--seed",
                str(seed),
                "--iters",
                "0",
                "--out",
                str(tmp_path / "out"),
                "--json",
            ]
        )
        == 1
    )
    payload = json.loads(capsys.readouterr().out)
    assert payload["findings"] == 1


def test_cli_needs_a_seed(tmp_path, capsys):
    assert main(["run", "--left", "x", "--right", "y", "--out", str(tmp_path / "out")]) == 2
    assert "seed" in capsys.readouterr().err


def test_cli_rejects_a_bad_timeout(tmp_path, capsys):
    seed = tmp_path / "seed.bin"
    seed.write_bytes(b"x")
    assert main(["run", "--left", "a", "--right", "b", "--seed", str(seed), "--timeout", "0"]) == 2


def test_target_parse_keeps_quoted_paths():
    target = Target.parse('"C:/Program Files/python.exe" "a b.py"')
    assert target.argv == ("C:/Program Files/python.exe", "a b.py")


def test_target_file_mode(tmp_path):
    target = Target.parse(f'"{sys.executable}" "{HERE / "targets" / "target_a.py"}" @@')
    assert target.uses_file
    assert "@@" not in target.command("x")[2]


def test_help():
    with pytest.raises(SystemExit) as exc:
        main(["--help"])
    assert exc.value.code == 0


def test_campaign_groups_three_identical_and_one_different(tmp_path):
    """Three inputs that crash target_b the same way form one group (duplicates=2,
    unique_count=3). One input that makes target_b exit 2 forms a second group
    (duplicates=0, unique_count=1)."""
    report = campaign(
        TARGET_A,
        TARGET_B,
        [b"FZcrash", b"FZcrash one", b"FZcrash two!", b"FZdiff"],
        tmp_path,
        iterations=0,
        timeout=10.0,
        shrink=False,
    )
    assert len(report.findings) == 2
    # The crash group: 3 inputs, 2 duplicates
    crash_finding = next(f for f in report.findings if "crash" in f.signature)
    assert crash_finding.duplicates == 2
    assert crash_finding.unique_count == 3
    # The exit:2 group: 1 input, 0 duplicates
    exit_finding = next(f for f in report.findings if "exit:2" in f.signature)
    assert exit_finding.duplicates == 0
    assert exit_finding.unique_count == 1
    # Summary reflects the groups
    summary = json.loads((tmp_path / "summary.json").read_text(encoding="utf-8"))
    assert summary["findings"] == 2
    assert summary["duplicates"] == 2
    assert summary["unique_inputs_per_group"] == [3, 1]


def test_campaign_mutation_loop_counts_duplicates(tmp_path):
    """Mutation loop with fixed seed: duplicate signatures are counted per-group.

    Uses 4 seeds that all crash target_b (same signature) plus one that
    makes target_b exit 2 (different signature). With iterations=5 and a
    fixed rng_seed, the mutation loop produces additional inputs that may
    also hit these signatures, and the per-finding duplicate counts should
    reflect the total.
    """
    from difffuzz.campaign import campaign

    seeds = [b"FZcrash", b"FZcrash one", b"FZcrash two!", b"FZdiff"]
    report = campaign(
        TARGET_A, TARGET_B, seeds, tmp_path, iterations=5, timeout=10.0, rng_seed=1234, shrink=False
    )
    assert len(report.findings) == 2
    # Every finding should have unique_count >= 1
    for f in report.findings:
        assert f.unique_count >= 1
        assert f.duplicates >= 0
    # Total duplicates should equal sum of per-finding duplicates
    total_per_group = sum(f.duplicates for f in report.findings)
    assert report.duplicates == total_per_group
    # unique_inputs_per_group in summary should match findings
    summary = json.loads((tmp_path / "summary.json").read_text(encoding="utf-8"))
    assert summary["unique_inputs_per_group"] == [f.unique_count for f in report.findings]


def test_minimize_deterministic_with_attempt_limit():
    """minimize is deterministic for a fixed keeps function and max_steps.

    With a fixed max_steps, two calls with the same data and keeps return
    the same result. The attempt limit stops the search early when the
    budget is exhausted, and the result is still valid (keeps stays true).
    """
    data = b"AAAA" + b"FZcrash" + b"BBBBBBBB" + b"FZcrash" + b"CCCC"

    def keeps(candidate):
        return b"FZcrash" in candidate

    # Run minimize twice with the same max_steps; results must match
    short_a = minimize(data, keeps, max_steps=50)
    short_b = minimize(data, keeps, max_steps=50)
    assert short_a == short_b, "minimize must be deterministic for fixed max_steps"
    assert b"FZcrash" in short_a, "keeps must stay true"
    assert len(short_a) < len(data), "must shrink"

    # With a very low max_steps, the result is still valid but may be larger
    short_c = minimize(data, keeps, max_steps=3)
    assert b"FZcrash" in short_c, "keeps must stay true even with low max_steps"
    assert len(short_c) <= len(data)

    # Increasing max_steps never makes the result larger (monotonic shrinkage)
    short_d = minimize(data, keeps, max_steps=2000)
    assert len(short_d) <= len(short_a)
    assert b"FZcrash" in short_d
