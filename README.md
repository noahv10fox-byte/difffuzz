# difffuzz

[![CI](https://github.com/noahv10fox-byte/difffuzz/actions/workflows/ci.yml/badge.svg)](https://github.com/noahv10fox-byte/difffuzz/actions/workflows/ci.yml)
[![Coverage: 90%](https://img.shields.io/badge/coverage-90%25-brightgreen.svg?style=flat-square)](https://github.com/noahv10fox-byte/difffuzz/actions/workflows/ci.yml?query=Test)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.9+](https://img.shields.io/badge/python-3.9+-blue.svg)](https://www.python.org/downloads/)

_Version: 0.21.0_

> **Differential fuzzing harness for comparing two implementations.**

`difffuzz` runs the same inputs through two implementations and reports
differences. Useful for finding bugs in parsers, codecs and protocol handlers.

---

## Quick start

```sh
python -m pip install .
difffuzz run --target-a ./impl_a --target-b ./impl_b --iterations 1000
```

## Triage

When a crash is found, use `triage` to inspect the crashing input:

```sh
difffuzz triage crash.bin --json
difffuzz triage crash.bin --limit 10
```

`--limit N` restricts the number of triage entries printed. With `--json`,
the `limit` field records the requested value and `entries` contains only the
first N entries. A negative value is rejected.

---

## Development

```sh
python -m pip install -e .[dev]
python -m pytest -q
```

Tests must cover changed logic; coverage is checked in CI (>= 90%).

## License

MIT. See [LICENSE](LICENSE).
