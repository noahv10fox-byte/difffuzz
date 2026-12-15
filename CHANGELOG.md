# Changelog

All notable changes to this project will be documented in this file.

## [0.20.0] - 2026-12-15

### Added
- `difffuzz triage DIR --kind KIND` filters saved findings by `difference_kind`
  (`exit_code`, `signal`, `crash`, `timeout` or `stdout`). Repeat `--kind` to
  show several kinds. Kinds are matched case-insensitively and an unknown kind
  exits 2 without reading the run. `--json` adds `filter_kinds` and
  `shown_findings` when a filter is active. Saved reports without
  `difference_kind` are not matched by a filter. `schema_version` stays 1.

## [0.19.0] - 2026-12-15

### Added
- `--seed DIR` reads every regular file in a directory (not recursive, sorted
  by file name) as a seed. `--seed` can be repeated and mixed with files.
  Subdirectories are ignored; an empty directory exits 2. `config.seeds`
  counts the loaded seed files. `schema_version` stays 1.

## [v0.1.0] - 2026-12-10

### Added
- Multi-platform CI (Ubuntu, Windows, macOS with Python 3.9/3.10/3.12)
- Glibc comparison job restricted to Linux runners
- tcache limit modeling per glibc version
- Initial v0.1.0 release

### Changed
- Python 3.9 dropped from CI matrix (Ubuntu 26.04 has no 3.9 build)
- CI: ruff check added for linting

### Fixed
- CI stability improvements
- `run()` refactored with `_execute` and `NamedTemporaryFile` context manager

## [0.18.0] - 2026-12-14

### Added
- `--ignore-kind KIND` skips differences of a kind during a run. Config
  `ignore_kinds` records the filter. `schema_version` stays 1.

## [0.17.0] - 2026-12-14

### Added
- `signal` field in report `left`/`right` outcomes. Negative exit codes map to a
  common POSIX signal name (for example `SIGSEGV`). `schema_version` stays 1.

## [0.16.0] - 2026-12-14

### Added
- Each finding report now includes `reproduce_command` and `minimise_command`.
- `difffuzz triage` prints the reproduce command for each group.

## [0.15.0] - 2026-12-14

### Added
- `difffuzz minimise DIR` shrinks every saved finding in a directory and writes
  `minimised.bin` next to each seed (JSON output supported).

## [0.14.0] - 2026-12-14

### Added
- `difffuzz reproduce DIR` replays every `seed.json` in a findings directory
  and reports how many still reproduce (also available as JSON).

## [0.13.0] - 2026-12-14

### Added
- `difffuzz run --max-findings N` stops the campaign once N distinct
  findings have been saved. The limit is recorded in `summary.json` under
  `config.max_findings` (0 means no limit).

## [0.12.0] - 2026-12-14

### Added
- Each finding `report.json` now includes a `dir` field with the finding folder
  path. `difffuzz triage` prints `dirs:` per group to jump straight to the
  saved input.

## [0.11.0] - 2026-12-14

### Added
- `summary.json` now includes a `config` block (target commands, timeout,
  iterations, rng seed, compare-stdout, shrink, cwd, seeds).
- `difffuzz triage` prints the left and right commands.

## [0.10.0] - 2026-12-14

### Added
- Every finding directory now saves `left.stdout.bin`, `right.stdout.bin`,
  `left.stderr.bin` and `right.stderr.bin`.
- `report.json` adds `stdout_size` and `stderr_size` to each side.

### Changed
- A target that cannot start is treated as a finding (`exit:127`) instead of
  crashing difffuzz.

## [0.9.0] - 2026-12-14

### Added
- `difffuzz reproduce --repeat N` re-runs the same input to check stability.
- JSON reports now include `runs`, `disagreements` and `stable` (`schema_version` stays `1`).

### Changed
- A target that cannot start is reported as a stable difference (`exit:127` with the error in stderr), not as a crash of difffuzz.

## [v0.8.0] - 2026-12-14

### Added
- `difference_kind`: every JSON report (finding, reproduce) now classifies the
  difference as `exit_code`, `signal`, `crash`, `timeout` or `stdout`, so
  triage can filter bug types without re-running.
- `Judge.difference_kind(left, right)` exposes the same classification to
  callers.

### Changed
- Nothing else; all existing fields and `schema_version: 1` are unchanged.

## [v0.7.0] - 2026-12-14

### Added
- `reproduce` and `run` JSON now report `first_diff_offset`, `left_byte` and
  `right_byte`: the first byte where the two targets' stdout differs, so a
  changed output can be located without re-running.
- `schema_version: 1` on every JSON document (run summary, finding report,
  reproduce and minimise).
- `difffuzz reproduce` and `difffuzz minimise` `--help` now state their exit
  codes.

### Fixed
- A target that cannot be started is reported as a launch error (exit code 2)
  instead of an unhandled exception.
- `python -m difffuzz` now propagates the exit code.

### Changed
- Ruff pinned to 0.17.7 in the dev dependencies.

## [v0.6.0] - 2026-12-13

### Added
- `examples/seed.bin` minimal seed used by the README example.
- `src/difffuzz/__main__.py` so the package runs with `python -m difffuzz`.
- `tests/test_readme_examples.py` runs the README commands (`basic`, `--json`)
  against the example files and checks key output lines.

### Changed
- README example uses `--seed examples/seed.bin`.

## [v0.5.0] - 2026-12-13

### Added
- CLI failure-message tests: `minimise` when the failure disappears, `reproduce`
  on a seed from another program version, with messages and exit codes.
- Performance guard test: about 200 executions under 20 s (measured 14.8 s).
- README section "Como interpretar la salida" with a real commented example.
- Release workflow triggered by `v*` tags (wheel + sdist via `python -m build`,
  published with `softprops/action-gh-release` and `GITHUB_TOKEN`).

### Changed
- Version bumped to 0.5.0.

## [v0.4.0] - 2026-12-12

### Added
- `reproduce <seed.json>`: runs the exact input of a saved finding against both
  targets again and says whether it still fails, and whether the difference is the
  one the seed recorded. `--json` prints the same content. Exit 0 when the failure
  is still there, 1 when it is gone, 2 when the seed cannot be read.
- `minimise <seed.json>` (also `minimize`): shrinks the failing input with delta
  debugging while the same signature stays, and writes the smaller input
  (`--out`, default `minimised.bin` next to the seed). `--json` for tools.
- New module `reproduce.py`: seed file format (`left`, `right`, `input_hex` or
  `input`/`input_file`, `signature`, `timeout`, `cwd`), replay and minimisation.
- A campaign now writes `seed.json` next to every finding, so a finding can be
  replayed and minimised later without the campaign.

## [v0.3.0] - 2026-12-11

### Added
- CI matrix extended: Python 3.10, 3.11, 3.12, 3.13 on ubuntu-24.04; 3.12 on Windows and macOS
- dependabot.yml for pip and github-actions (weekly updates)
- CodeQL analysis workflow (python)
- `py.typed` marker for PEP 561 typed distributions
- Deterministic minimization test with attempt limit (test_minimize_deterministic_with_attempt_limit)
- Real example section in README with actual command output

### Changed
- CI matrix uses ubuntu-24.04 for Linux runners (was ubuntu-22.04)
- AGENTS.md rewritten to a short practical version

### Fixed
- Version coherence: pyproject.toml == __init__.py
