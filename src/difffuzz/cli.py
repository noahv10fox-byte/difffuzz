"""Command-line interface for difffuzz."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .campaign import campaign
from .mutate import load_tokens
from .runner import Target
from .triage import CRASH_MARKERS, Judge

_EPILOG = (
    "difffuzz runs the targets you name on the inputs it makes. Run it only on\n"
    "programs you own or have written permission to test."
)


def _parse_command(text: str) -> Target:
    return Target.parse(text)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="difffuzz",
        description="Differential fuzzing with crash triage and minimisation.",
        epilog=_EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("-v", "--version", action="version", version="%(prog)s " + __version__)
    sub = parser.add_subparsers(dest="command", required=True)

    runner = sub.add_parser("run", help="compare two targets")
    runner.add_argument("--left", required=True, metavar="CMD",
                        help="first command; @@ is replaced by the input file")
    runner.add_argument("--right", required=True, metavar="CMD", help="second command")
    runner.add_argument("--seed", action="append", default=[], metavar="PATH",
                        help="seed file. Repeat it")
    runner.add_argument("--iters", type=int, default=200, metavar="N",
                        help="mutated inputs to try (default: 200)")
    runner.add_argument("--out", default="findings", metavar="DIR",
                        help="output directory (default: findings)")
    runner.add_argument("--timeout", type=float, default=5.0, metavar="S",
                        help="seconds per run (default: 5)")
    runner.add_argument("--rng", type=int, default=0, metavar="N",
                        help="random seed, for a reproducible run (default: 0)")
    runner.add_argument("--dict", metavar="PATH", help="dictionary file, one token per line")
    runner.add_argument("--compare-stdout", action="store_true",
                        help="also report inputs whose stdout differs")
    runner.add_argument("--no-minimize", action="store_true",
                        help="keep the input that found the difference")
    runner.add_argument("--cwd", metavar="DIR", help="working directory for the targets")
    runner.add_argument("--json", action="store_true", help="print the summary as JSON")

    triage = sub.add_parser("triage", help="summarise a previous run")
    triage.add_argument("directory", metavar="DIR")
    triage.add_argument("--json", action="store_true", help="machine-readable output")
    return parser


def _run(args) -> int:
    try:
        left = _parse_command(args.left)
        right = _parse_command(args.right)
    except ValueError as exc:
        print(f"difffuzz: {exc}", file=sys.stderr)
        return 2
    if args.iters < 0:
        print("difffuzz: --iters must not be negative", file=sys.stderr)
        return 2
    if args.timeout <= 0:
        print("difffuzz: --timeout must be positive", file=sys.stderr)
        return 2

    seeds = []
    for path in args.seed:
        try:
            seeds.append(Path(path).read_bytes())
        except OSError as exc:
            print(f"difffuzz: cannot read seed {path}: {exc}", file=sys.stderr)
            return 2
    tokens = ()
    if args.dict:
        try:
            tokens = load_tokens(args.dict)
        except OSError as exc:
            print(f"difffuzz: cannot read dictionary: {exc}", file=sys.stderr)
            return 2

    if not seeds:
        print("difffuzz: give at least one --seed", file=sys.stderr)
        return 2

    judge = Judge(CRASH_MARKERS, compare_stdout=args.compare_stdout)
    report = campaign(left, right, seeds, Path(args.out), iterations=args.iters,
                      timeout=args.timeout, judge=judge, rng_seed=args.rng,
                      tokens=tokens, shrink=not args.no_minimize, cwd=args.cwd)

    if args.json:
        print(json.dumps(report.summary(), indent=2))
    else:
        for finding in report.findings:
            print(f"{finding.directory.name}  {finding.reason}  "
                  f"{len(finding.data)} bytes  {finding.directory / 'input.bin'}")
    print(f"difffuzz: {len(report.findings)} findings, {report.duplicates} duplicates, "
          f"{report.executions} executions in {report.elapsed_ms / 1000:.1f} s",
          file=sys.stderr)
    return 1 if report.findings else 0


def _triage(args) -> int:
    directory = Path(args.directory)
    summary_path = directory / "summary.json"
    if not summary_path.exists():
        print(f"difffuzz: {directory} has no summary.json", file=sys.stderr)
        return 2
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    reports = []
    for path in sorted(directory.glob("finding-*/report.json")):
        reports.append(json.loads(path.read_text(encoding="utf-8")))
    groups: dict[str, list[dict]] = {}
    for report in reports:
        groups.setdefault(report["signature"], []).append(report)

    if args.json:
        print(json.dumps({"summary": summary, "groups": groups}, indent=2))
        return 1 if reports else 0
    for _signature, items in groups.items():
        sizes = ", ".join(str(item["size"]) for item in items)
        print(f"{len(items)}x {items[0]['reason']}  sizes: {sizes}")
    print(f"difffuzz: {len(reports)} findings in {len(groups)} groups, "
          f"{summary.get('executions', 0)} executions", file=sys.stderr)
    return 1 if reports else 0


def _main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    if args.command == "run":
        return _run(args)
    return _triage(args)


def main(argv: list[str] | None = None) -> int:
    try:
        return _main(argv)
    except BrokenPipeError:
        return 0
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    sys.exit(main())
