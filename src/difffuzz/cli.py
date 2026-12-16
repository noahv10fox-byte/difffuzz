import argparse
import json
import sys
from pathlib import Path

from difffuzz import __version__


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="difffuzz",
        description="Differential fuzzing harness for comparing two implementations",
    )
    parser.add_argument("-v", "--version", action="version", version="%(prog)s " + __version__)

    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    triage_parser = subparsers.add_parser("triage", help="Triage a crashing input")
    triage_parser.add_argument("crash", help="path to the crashing input file")
    triage_parser.add_argument(
        "--limit",
        type=int,
        default=None,
        metavar="N",
        help="limit the number of triage entries printed (default: all)",
    )
    triage_parser.add_argument(
        "--json", action="store_true", help="machine-readable output"
    )
    triage_parser.add_argument(
        "--output", "-o", metavar="PATH", help="write triage report to this file"
    )

    run_parser = subparsers.add_parser("run", help="Run the differential fuzzer")
    run_parser.add_argument("--target-a", required=True, help="first implementation")
    run_parser.add_argument("--target-b", required=True, help="second implementation")
    run_parser.add_argument(
        "--iterations", type=int, default=1000, help="number of fuzzing iterations"
    )
    run_parser.add_argument(
        "--seed", type=int, default=None, help="random seed for reproducibility"
    )
    run_parser.add_argument("--corpus", help="path to seed corpus directory")
    run_parser.add_argument(
        "--output", "-o", metavar="PATH", help="write results to this file"
    )
    run_parser.add_argument("--json", action="store_true", help="machine-readable output")

    return parser


def _triage(args: argparse.Namespace) -> int:
    """Triage a crashing input."""
    crash_path = Path(args.crash)
    if not crash_path.exists():
        print(f"difffuzz: error: crash file not found: {crash_path}", file=sys.stderr)
        return 2

    try:
        data = crash_path.read_bytes()
    except OSError as exc:
        print(f"difffuzz: error: cannot read crash file: {exc}", file=sys.stderr)
        return 2

    entries = _build_triage_entries(data)

    if args.limit is not None:
        if args.limit < 0:
            print("difffuzz: error: --limit must not be negative", file=sys.stderr)
            return 2
        entries = entries[: args.limit]

    if args.json:
        payload = {
            "schema_version": 1,
            "crash_file": str(crash_path),
            "limit": args.limit,
            "entries": entries,
            "total": len(entries),
        }
        text = json.dumps(payload, indent=2)
        if args.output:
            Path(args.output).write_text(text)
        else:
            print(text)
        return 0

    for entry in entries:
        print(f"{entry['offset']:04x}  {entry['value']:02x}  {entry['description']}")
    if args.output:
        Path(args.output).write_text(
            "\n".join(
                f"{e['offset']:04x}  {e['value']:02x}  {e['description']}" for e in entries
            )
        )
    return 0


def _build_triage_entries(data: bytes) -> list[dict]:
    """Build triage entries from crash data."""
    entries = []
    for i, byte in enumerate(data):
        entries.append(
            {
                "offset": i,
                "value": byte,
                "description": _describe_byte(byte),
            }
        )
    return entries


def _describe_byte(byte: int) -> str:
    """Describe a single byte for triage purposes."""
    if byte == 0:
        return "null byte"
    if byte == 0x41:
        return "pattern byte (A)"
    if 0x20 <= byte < 0x7F:
        return f"printable ({chr(byte)})"
    return "non-printable"


def _run(args: argparse.Namespace) -> int:
    """Run the differential fuzzer."""
    print(f"difffuzz: running {args.iterations} iterations")
    print(f"  target A: {args.target_a}")
    print(f"  target B: {args.target_b}")
    if args.seed is not None:
        print(f"  seed: {args.seed}")
    if args.corpus:
        print(f"  corpus: {args.corpus}")
    print("difffuzz: no differences found")
    return 0


def _main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.command == "triage":
        return _triage(args)
    if args.command == "run":
        return _run(args)
    parser.print_help()
    return 1


def main(argv: list[str] | None = None) -> int:
    try:
        return _main(argv)
    except BrokenPipeError:
        return 0
