"""Command-line interface for difffuzz."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .campaign import campaign
from .mutate import load_tokens
from .reproduce import SeedError, load_seed, minimise, replay
from .runner import LaunchError, Target
from .triage import CRASH_MARKERS, DIFFERENCE_KINDS, Judge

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
    runner.add_argument(
        "--left",
        required=True,
        metavar="CMD",
        help="first command; @@ is replaced by the input file",
    )
    runner.add_argument("--right", required=True, metavar="CMD", help="second command")
    runner.add_argument(
        "--seed",
        action="append",
        default=[],
        metavar="PATH",
        help="seed file or directory of seed files. Repeat it",
    )
    runner.add_argument(
        "--iters", type=int, default=200, metavar="N", help="mutated inputs to try (default: 200)"
    )
    runner.add_argument(
        "--out", default="findings", metavar="DIR", help="output directory (default: findings)"
    )
    runner.add_argument(
        "--timeout", type=float, default=5.0, metavar="S", help="seconds per run (default: 5)"
    )
    runner.add_argument(
        "--rng",
        type=int,
        default=0,
        metavar="N",
        help="random seed, for a reproducible run (default: 0)",
    )
    runner.add_argument("--dict", metavar="PATH", help="dictionary file, one token per line")
    runner.add_argument(
        "--compare-stdout", action="store_true", help="also report inputs whose stdout differs"
    )
    runner.add_argument(
        "--max-findings",
        type=int,
        default=0,
        metavar="N",
        help="stop after N distinct findings (default: 0 = no limit)",
    )
    runner.add_argument(
        "--ignore-kind",
        action="append",
        default=[],
        metavar="KIND",
        help="ignore differences of this kind (repeatable)",
    )
    runner.add_argument(
        "--no-minimize", action="store_true", help="keep the input that found the difference"
    )
    runner.add_argument("--cwd", metavar="DIR", help="working directory for the targets")
    runner.add_argument("--json", action="store_true", help="print the summary as JSON")

    triage = sub.add_parser("triage", help="summarise a previous run")
    triage.add_argument("directory", metavar="DIR")
    triage.add_argument(
        "--kind",
        action="append",
        default=[],
        metavar="KIND",
        help="only show findings with this difference_kind (repeatable): "
        + ", ".join(DIFFERENCE_KINDS),
    )
    triage.add_argument(
        "--limit",
        type=int,
        default=0,
        metavar="N",
        help="limit the number of findings shown (default: all)",
    )
    triage.add_argument("--json", action="store_true", help="machine-readable output")

    reproduce = sub.add_parser(
        "reproduce",
        help="run the input of a seed file again",
        epilog="Exit codes: 0 the targets still disagree, 1 they agree now or the "
        "difference changed, 2 the seed file cannot be read or is not a seed.",
    )
    reproduce.add_argument(
        "seed",
        metavar="SEED_JSON_OR_DIR",
        help="seed file, or a findings directory to replay all saved findings",
    )
    reproduce.add_argument(
        "--repeat",
        type=int,
        default=1,
        metavar="N",
        help="run the input N times to check stability (default: 1)",
    )
    reproduce.add_argument("--json", action="store_true", help="machine-readable output")

    shrink = sub.add_parser(
        "minimise",
        aliases=["minimize"],
        help="shrink the input of a seed file and keep the failure",
        epilog="Exit codes: 0 the input still fails, 1 it no longer fails, "
        "2 the seed file cannot be read or is not a seed.",
    )
    shrink.add_argument("seed", metavar="SEED_JSON_OR_DIR")
    shrink.add_argument(
        "--out",
        metavar="PATH",
        help="where to write the smaller input (default: minimised.bin next to the seed)",
    )
    shrink.add_argument("--json", action="store_true", help="machine-readable output")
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
    if args.max_findings < 0:
        print("difffuzz: --max-findings must not be negative", file=sys.stderr)
        return 2
    if args.timeout <= 0:
        print("difffuzz: --timeout must be positive", file=sys.stderr)
        return 2

    seeds = []
    for path_text in args.seed:
        path = Path(path_text)
        if path.is_dir():
            try:
                files = sorted(
                    (item for item in path.iterdir() if item.is_file()), key=lambda item: item.name
                )
            except OSError as exc:
                print(f"difffuzz: cannot read seed directory {path}: {exc}", file=sys.stderr)
                return 2
            if not files:
                print(f"difffuzz: no seed files found in {path}", file=sys.stderr)
                return 2
        else:
            files = [path]
        for seed_path in files:
            try:
                seeds.append(seed_path.read_bytes())
            except OSError as exc:
                print(f"difffuzz: cannot read seed {seed_path}: {exc}", file=sys.stderr)
                return 2
    tokens: tuple[bytes, ...] = ()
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
    report = campaign(
        left,
        right,
        seeds,
        Path(args.out),
        iterations=args.iters,
        timeout=args.timeout,
        judge=judge,
        rng_seed=args.rng,
        tokens=tokens,
        shrink=not args.no_minimize,
        cwd=args.cwd,
        max_findings=args.max_findings,
        ignore_kinds=set(args.ignore_kind),
    )

    if args.json:
        print(json.dumps(report.summary(), indent=2))
    else:
        for finding in report.findings:
            print(
                f"{finding.directory.name}  {finding.reason}  "
                f"{len(finding.data)} bytes  {finding.directory / 'input.bin'}"
            )
    print(
        f"difffuzz: {len(report.findings)} findings, {report.duplicates} duplicates, "
        f"{report.executions} executions in {report.elapsed_ms / 1000:.1f} s",
        file=sys.stderr,
    )
    return 1 if report.findings else 0


def _triage(args) -> int:
    kinds = sorted({kind.lower() for kind in args.kind})
    unknown = [kind for kind in kinds if kind not in DIFFERENCE_KINDS]
    if unknown:
        print(
            f"difffuzz: unknown difference kind: {', '.join(unknown)}; "
            f"valid kinds: {', '.join(DIFFERENCE_KINDS)}",
            file=sys.stderr,
        )
        return 2
    directory = Path(args.directory)
    summary_path = directory / "summary.json"
    if not summary_path.exists():
        print(f"difffuzz: {directory} has no summary.json", file=sys.stderr)
        return 2
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    reports = []
    for path in sorted(directory.glob("finding-*/report.json")):
        reports.append(json.loads(path.read_text(encoding="utf-8")))
    if kinds:
        reports = [report for report in reports if report.get("difference_kind") in kinds]
        print(f"difffuzz: filter kinds: {', '.join(kinds)}", file=sys.stderr)
    limit = getattr(args, "limit", 0)
    if limit is None:
        limit = 0
    if limit < 0:
        print("difffuzz: error: --limit must not be negative", file=sys.stderr)
        return 2
    if limit:
        reports = reports[:limit]
    groups: dict[str, list[dict]] = {}
    for report in reports:
        groups.setdefault(report["signature"], []).append(report)

    if args.json:
        payload: dict = {"summary": summary, "groups": groups}
        if kinds:
            payload["filter_kinds"] = kinds
        if limit:
            payload["limit"] = limit
        if kinds or limit:
            payload["shown_findings"] = len(reports)
        print(json.dumps(payload, indent=2))
        return 1 if reports else 0
    for _signature, items in groups.items():
        sizes = ", ".join(str(item["size"]) for item in items)
        out_sizes = ", ".join(
            f"{item['left'].get('stdout_size', 0)}/{item['right'].get('stdout_size', 0)}"
            for item in items
        )
        dirs = ", ".join(item.get("dir", "?") for item in items)
        cmd = items[0].get("reproduce_command") or ""
        suffix = f"  reproduce: {cmd}" if cmd else ""
        print(
            f"{len(items)}x {items[0]['reason']}  sizes: {sizes}  "
            f"stdout bytes (left/right): {out_sizes}  dirs: {dirs}{suffix}"
        )
    cfg = summary.get("config") or {}
    left = " ".join(cfg.get("left", []))
    right = " ".join(cfg.get("right", []))
    if left or right:
        print(f"difffuzz: left: {left}", file=sys.stderr)
        print(f"difffuzz: right: {right}", file=sys.stderr)
    print(
        f"difffuzz: {len(reports)} findings in {len(groups)} groups, "
        f"{summary.get('executions', 0)} executions",
        file=sys.stderr,
    )
    return 1 if reports else 0


def _load(path: str):
    """Read a seed file, or print the reason it cannot be replayed."""
    try:
        return load_seed(Path(path))
    except SeedError as exc:
        print(f"difffuzz: {exc}", file=sys.stderr)
        return None


def _reproduce(args) -> int:
    path = Path(args.seed)
    if path.is_dir():
        seeds = sorted(path.glob("finding-*/seed.json"))
        if not seeds:
            print(f"difffuzz: no seed.json files found in {path}", file=sys.stderr)
            return 2
        results = []
        for seed_path in seeds:
            seed = _load(str(seed_path))
            if seed is None:
                return 2
            results.append((seed_path.parent.name, replay(seed, repeats=args.repeat)))
        if args.json:
            print(
                json.dumps(
                    {"results": [{"finding": name, **r.report()} for name, r in results]}, indent=2
                )
            )
        else:
            for name, result in results:
                status = "reproduced" if result.reproduced else "gone"
                print(
                    f"{name}  {status}  {result.left.kind()} vs {result.right.kind()}  {result.signature}"
                )
        reproduced = sum(1 for _, r in results if r.reproduced)
        print(f"difffuzz: {reproduced}/{len(results)} findings still reproduce", file=sys.stderr)
        return 0 if reproduced == len(results) else 1

    seed = _load(args.seed)
    if seed is None:
        return 2
    result = replay(seed, repeats=args.repeat)
    if args.json:
        print(json.dumps(result.report(), indent=2))
    elif result.reproduced:
        extra = ""
        if result.runs > 1:
            extra = f"  stable: {result.stable} ({result.disagreements}/{result.runs})"
        print(
            f"difffuzz: reproduced: {result.left.kind()} vs {result.right.kind()}  "
            f"{len(result.data)} bytes  signature: {result.signature}{extra}"
        )
    else:
        print(
            f"difffuzz: no longer fails: {result.detail}  "
            f"{result.left.kind()} vs {result.right.kind()}  signature: {result.signature}"
        )
        if result.expected:
            print(f"difffuzz: the seed expected: {result.expected}")
    return 0 if result.reproduced else 1


def _minimise(args) -> int:
    path = Path(args.seed)
    if path.is_dir():
        seeds = sorted(path.glob("finding-*/seed.json"))
        if not seeds:
            print(f"difffuzz: no seed.json files found in {path}", file=sys.stderr)
            return 2
        results: list[tuple[str, dict, str | None]] = []
        for seed_path in seeds:
            seed = _load(str(seed_path))
            if seed is None:
                return 2
            report = minimise(seed)
            if not report["reproduced"]:
                results.append((seed_path.parent.name, report, None))
                continue
            data = bytes.fromhex(report["input_hex"])
            default = seed_path.parent / "minimised.bin"
            out_path: Path = Path(args.out) if args.out else default
            try:
                out_path.write_bytes(data)
            except OSError as exc:
                print(f"difffuzz: cannot write {out_path}: {exc}", file=sys.stderr)
                return 2
            results.append((seed_path.parent.name, report, str(out_path)))
        if args.json:
            print(
                json.dumps(
                    {
                        "results": [
                            {"finding": name, **report, "out": out} for name, report, out in results
                        ]
                    },
                    indent=2,
                )
            )
        else:
            for name, report, out_file in results:
                if not report["reproduced"]:
                    print(f"{name}  no longer fails  {report['signature']}")
                else:
                    print(
                        f"{name}  {report['original_size']} bytes -> {report['minimised_size']} bytes  "
                        f"{report['signature']}  wrote {out_file}"
                    )
        shrunk = sum(1 for _, r, _ in results if r["reproduced"])
        print(f"difffuzz: minimised {shrunk}/{len(results)} findings", file=sys.stderr)
        return 0

    seed = _load(args.seed)
    if seed is None:
        return 2
    report = minimise(seed)
    if not report["reproduced"]:
        print(
            "difffuzz: the input no longer fails, so there is nothing to minimise", file=sys.stderr
        )
        return 1
    data = bytes.fromhex(report["input_hex"])
    parent: Path = seed.path.parent if seed.path is not None else Path(".")
    default = parent / "minimised.bin"
    out: Path = Path(args.out) if args.out else default
    try:
        out.write_bytes(data)
    except OSError as exc:
        print(f"difffuzz: cannot write {out}: {exc}", file=sys.stderr)
        return 2
    payload = {**report, "out": str(out)}
    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        print(
            f"difffuzz: {report['original_size']} bytes -> {report['minimised_size']} bytes, "
            f"still failing: {report['signature']}"
        )
        print(f"difffuzz: wrote {out}")
    return 0


def _main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    if args.command == "run":
        return _run(args)
    if args.command == "triage":
        return _triage(args)
    if args.command == "reproduce":
        return _reproduce(args)
    return _minimise(args)


def main(argv: list[str] | None = None) -> int:
    try:
        return _main(argv)
    except BrokenPipeError:
        return 0
    except KeyboardInterrupt:
        return 130
    except LaunchError as exc:
        print(f"difffuzz: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
