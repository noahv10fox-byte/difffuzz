# difffuzz

[![CI](https://github.com/noahv10fox-byte/difffuzz/actions/workflows/ci.yml/badge.svg)](https://github.com/noahv10fox-byte/difffuzz/actions/workflows/ci.yml)
[![Coverage: 85%](https://img.shields.io/badge/coverage-93%25-brightgreen.svg?style=flat-square)](https://github.com/noahv10fox-byte/difffuzz/actions/workflows/ci.yml?query=Test)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.9+](https://img.shields.io/badge/python-3.9+-blue.svg)](https://www.python.org/downloads/)

_Threshold: `--cov-fail-under=85` (coverage minus 2)_  
_Version: 0.22.0_

> **Run the same input against two programs, keep the inputs where they disagree,**
> **then triage and shrink them.**

`difffuzz` is a small differential fuzzer. You give it two commands and a seed
corpus. It mutates the seeds, runs both targets, and saves every input that makes
the targets behave differently: a crash against a clean exit, two different exit
codes, or different output if you ask for it.

Real bug hunting needs both halves: **find** the divergence, then **explain** it.
The second half is the triage: one signature per bug, and one small input per
signature.

```sh
$ difffuzz run --left "./build-new @@ " --right "./build-old @@ " --seed corpus/start \
              --iters 2000 --out findings
finding-000  exit:0 vs crash:traceback (most recent call last)  6 bytes  findings/finding-000/input.bin
difffuzz: 1 findings, 14 duplicates, 4102 executions in 61.3 s
```

---


## ⚠️ Scope note: read this first

This tool runs the commands **you name**, on inputs **it makes**, on your own
machine.

- 🧪 Every target runs as a normal child process, with a timeout and captured
  output.
- 📁 The only files it writes are `findings/` (the inputs and their reports).
- 🌐 It opens **no sockets** and sends **no traffic**.
- 🛡️ It contains **no exploit or payload code**. It finds differences and keeps
  inputs that show them.

**Allowed use:** your own builds, parsers, test programs, CTF challenges and
targets inside a signed engagement scope.

**Not allowed:** programs or systems you do not own or have no written
permission to test. A fuzzer sends hostile input by design, so only point it at
something you control or a target that is in scope.

---## About coverage

`difffuzz` has **no coverage instrumentation**. AFL, libFuzzer and honggfuzz read
the program counter; this tool watches the *outputs*. It keeps an input when it
sees a new outcome. That is weaker feedback, and it is why the docs do not claim
coverage-guided fuzzing. The upside: it needs no compiler support and it works on
any two commands, including scripts.

---


## ✨ What it does

| Part | Detail |
| --- | --- |
| 🔀 **Delta** | Two commands, the same input, compared outcomes |
| 🧬 **Mutation** | Bit flips, bytes, interesting values, insert, delete, duplicate, splice, dictionary |
| 🧪 **Science** | A fixed `--rng` seed gives the same corpus and the same order |
| 🚨 **Crash detection** | Signals, Windows exception codes, sanitizers, Python tracebacks, `panic:` |
| 🗂️ **Triage** | One signature per bug, so 14 hits count as one finding |
| ✂️ **Minimise** | Delta debugging: shrink the input, keep the signature |
| 🔁 **Feedback** | A new outcome adds the input to the corpus |

### Difference kind

Every JSON report now carries `difference_kind`: one of `exit_code`, `signal`,
`crash`, `timeout` or `stdout`. It classifies the disagreement so triage can
filter bug types without re-running:

```json
{
  "difference_kind": "exit_code",
  "left": {"kind": "exit:0", "code": 0, "timed_out": false},
  "right": {"kind": "exit:2", "code": 2, "timed_out": false}
}
```

### Triage an old run

```sh
difffuzz triage findings/
```

```
1x exit:0 vs crash:traceback (most recent call last)|ValueError: the input asked sizes: 6
difffuzz: 1 findings in 1 groups, 4102 executions
```

Filter saved findings by `difference_kind` without re-running the targets:

```sh
$ difffuzz triage findings --kind exit_code
difffuzz: filter kinds: exit_code
difffuzz: left: python3 tests/targets/target_a.py
difffuzz: right: python3 tests/targets/target_b.py
difffuzz: 1 findings in 1 groups, 18 executions
1x exit:0 vs exit:2  sizes: 6  stdout bytes (left/right): 3/0  dirs: findings/finding-000  reproduce: difffuzz reproduce findings/finding-000/seed.json
```

`--kind` accepts `exit_code`, `signal`, `crash`, `timeout` or `stdout`. Repeat
it to show several kinds. Kinds are matched case-insensitively, and an unknown
kind exits 2 before the run is read. With `--json`, an active filter adds
`filter_kinds` and `shown_findings`; `summary` keeps the full run counts. A
filter that matches nothing prints no groups and exits 0.

Limit: reports saved before `difference_kind` existed have no kind field, so a
`--kind` filter does not match them (they still appear without a filter).

---


## 🚀 Quick start

```sh
python -m pip install .

# a dictionary helps parsers: one token per line
printf 'GET\nHTTP/1.1\n../\n%s\n' > tokens.dict

difffuzz run --left "./parser-new @"@"" --right "./parser-old @"@"" \
              --seed corpus/a --seed corpus/b --dict tokens.dict \
              --iters 1000 --out findings --compare-stdout
```

Without `@@` the input goes to standard input:

```sh
difffuzz run --left "python3 new.py" --right "python3 old.py" --seed corpus/x
```

---

## Cómo interpretar la salida

Ejemplo real de `difffuzz run` contra los targets de prueba (exit:0 vs exit:2) con `--iters 0` (salida de la terminal, no inventada):

```sh
$ difffuzz run --left "python3 tests/targets/target_a.py" --right "python3 tests/targets/target_b.py"               --seed examples/seed.bin --iters 0 --out findings
finding-000  exit:0 vs exit:2  6 bytes  findings/finding-000/input.bin
difffuzz: 1 findings, 0 duplicates, 18 executions in 1.5 s
```

How to read it (line by line):
- `finding-000` is the folder name for this finding.
- `exit:0 vs exit:2` is the difference: the left target exited with code 0, the right target exited with code 2.
- `6 bytes` is the size of the saved input.
- `findings/finding-000/input.bin` is the input file that caused the difference.
- The last line is the summary: `1 findings` (one saved difference), `0 duplicates` (no other input hit the same signature), `18 executions` (total runs of both targets), `1.5 s` total time.
- When `reproduce` says `no longer fails: ...` and shows a different signature, the two targets still disagree but not in the same way as the saved seed.
- When `minimise` says `the input no longer fails, so there is nothing to minimise`, the saved input does not trigger the difference any more.

```sh
$ difffuzz run --left "python3 tests/targets/target_a.py" --right "python3 tests/targets/target_b.py"               --seed examples/seed.bin --iters 0 --out findings --json
{
  "findings": 1,
  "duplicates": 0,
  "executions": 18,
  "iterations": 0,
  "corpus": 1,
  "elapsed_ms": 1448,
  "signatures": [
    "exit:0 || exit:2"
  ],
  "unique_inputs_per_group": [
    1
  ]
}
```

La sección `signatures` agrupa las diferencias por motivo (una firma por bug). `unique_inputs_per_group` cuenta cuántas entradas distintas producen cada firma. Con `--no-minimize` se guarda la entrada que encontró la diferencia; sin ese flag, el input se reduce con delta debugging mientras la firma se mantiene.

---


## 🔁 Replay and shrink one finding

Every finding carries a `seed.json` next to its `input.bin`:

```json
{
  "left": ["python", "tests/targets/target_a.py"],
  "right": ["python", "tests/targets/target_b.py"],
  "input_hex": "465a64696666",
  "signature": "exit:0 || exit:2",
  "timeout": 5.0,
  "cwd": null
}
```

It holds the two commands, the input bytes and the signature the campaign saw.
`reproduce` runs that input again on both targets:

```sh
$ difffuzz reproduce findings/finding-000/seed.json
difffuzz: reproduced: exit:0 vs exit:2  6 bytes  signature: exit:0 || exit:2
```

`minimise` shrinks the input and keeps the same signature:

```sh
$ difffuzz minimise findings/finding-000/seed.json
difffuzz: 6 bytes -> 6 bytes, still failing: exit:0 || exit:2
difffuzz: wrote findings/finding-000/minimised.bin
```

`minimize` is an alias. `--out PATH` writes the smaller input to another file.
`--json` prints the report: `original_size`, `minimised_size`, `attempts`,
`input_hex` and `signature`.

A seed may give `"input"` (UTF-8 text) or `"input_file"` (a path relative to the
seed) instead of `"input_hex"`. A command may be one string, not only a list of
words.

`reproduce` and `minimise` exit codes: `0` the two targets still disagree, `1`
they agree now or the difference changed, `2` the seed file cannot be read or is
not a seed.

When the two targets disagree on stdout, `reproduce --json` (and every finding
report) now carries `first_diff_offset`, `left_byte` and `right_byte`, so you
can see where the outputs first differ (offset 0 means the first byte). A value
of `null` means the two outputs are identical.

---


## 🛠️ Options

| Option | Meaning |
| --- | --- |
| `--left CMD` / `--right CMD` | The two commands. `@@` becomes the input file path |
| `--seed PATH` | A seed input, or a directory of seed files. Repeat it |
| `--iters N` | How many mutated inputs to try (default 200) |
| `--out DIR` | Where findings go (default `findings`) |
| `--timeout S` | Seconds per run (default 5) |
| `--rng N` | Random seed (default 0) |
| `--dict PATH` | Dictionary of tokens, one per line |
| `--compare-stdout` | Also report inputs whose stdout differs |
| `--no-minimize` | Save the input that found the bug, not a smaller one |
| `--cwd DIR` | Working directory for the targets |
| `--json` | Print the summary as JSON |

Exit codes: `0` no difference, `1` at least one finding, `2` bad input. For
`reproduce` and `minimise`: `0` the difference is still there, `1` it is not,
`2` bad seed file.

---


## 🧠 How it works

1. **Seeds.** Each seed runs once against both targets. If they differ, it is a finding, and it goes into the corpus.
2. **Mutation.** Each iteration takes a corpus entry and mutates it. Sometimes it
   splices two entries, sometimes it applies more mutations at once.
3. **Comparison.** The judge turns each outcome into a name: `exit:N`, `timeout` or `crash:...`, then compares the two.
4. **Triage.** A crash is named by its marker and by the normalised line that carries the error. Addresses, paths and line numbers are removed. Two inputs that reach the same code give the same signature.
5. **Minimisation.** Delta debugging removes chunks while the signature stays the same. Byte by byte at the end.
6. **Report.** `findings/finding-NNN/input.bin`, `report.json` and `seed.json`, plus
   `findings/summary.json`.

---


## 📏 Limits

- **No coverage.** See above. Reachability depends on the seeds and the mutations.
- **Slow inputs are expensive.** Every candidate runs twice, and minimisation runs more. Keep `--timeout` small.
- **One bug, one signature.** Two different bugs that print the same line are merged. `--json` keeps the full stderr for each finding.
- **No parallel workers yet.** One input at a time.

### Performance (measured)

Synthetic campaign (100 iterations, `--no-minimize`, target_a vs target_b, this
Windows PC, Python 3.10): 202 executions in 14.8 s. The test sets a loose 20 s
limit.
- **Windows crash codes** are detected by value (`0xC0000000` and above), so a program that returns such a code on purpose looks like a crash.

### What this does not cover

- **No coverage and no symbolic execution.** Reachability depends on the seeds and
  the mutations, so a deep branch may never be reached.
- **No memory-safety detection.** A crash is found through the markers in
  `triage.py`, not through a sanitizer. Build the target with ASan or UBSan to
  see more.
- **No exploit and no severity.** It keeps the input that shows a difference; it
  does not say whether that difference is a security bug.
- **No remote target.** Two local commands, one input file or standard input.
- **No parallel workers.** One input at a time.

### Tested on

| System | Python | How |
| --- | --- | --- |
| Windows x86-64 (this machine) | 3.10.11 | development and local runs |
| Ubuntu 24.04 x86-64 | 3.10, 3.11, 3.12, 3.13 | CI on every push |
| macOS (latest CI runner) | 3.12 | CI on every push |

### Assumptions

- A target reads the input from the file named by `@@`, or from standard input
  when `@@` is absent. It must be a real child process, not a library call.
- A run stops at `--timeout`. A timeout is its own outcome, not a crash.
- A crash is a signal, a Windows exception code, or a marker on stderr (for
  example `Traceback (most recent call last)`). It is not a sanitizer build.
- Targets are deterministic on the same input. A target that changes its exit
  code between runs looks like a finding.
- The signature comes from the exit code and the last error line. Two different
  bugs that print the same line count as one finding.
- No assumption about glibc, a kernel version or a CPU. The tool only assumes
  child processes with an exit code, stderr and stdout.

---


## 🧑‍💻 Development

```sh
python -m pip install -e .[dev]
python -m pytest -q
```

```src/difffuzz/mutate.py     the mutation engine
src/difffuzz/runner.py     run one target, capture the outcome
src/difffuzz/triage.py     crash names, signatures, minimisation
src/difffuzz/campaign.py   the loop, findings and reports
src/difffuzz/cli.py        command line
src/difffuzz/reproduce.py  replay and shrink one saved input
tests/targets/             two small programs that disagree on purpose
```

## Publicar una versión

1. Update the version in `pyproject.toml` and `src/difffuzz/__init__.py`.
2. Add a section to `CHANGELOG.md`.
3. Commit and push to `main`.
4. Create and push a tag: `git tag v0.7.0 && git push origin v0.6.0`.
5. The `release.yml` workflow checks that the tag matches `pyproject.toml`, builds wheel and sdist, and uploads them to the GitHub release.

## 📄 License

MIT. See [LICENSE](LICENSE).
## Stability of a finding

`difffuzz reproduce --repeat N` runs the same input N times and reports
whether the disagreement is stable:

```sh
$ difffuzz reproduce seed.json --repeat 2 --json
{
  "reproduced": false,
  "detail": "the two targets agree now",
  "signature": "exit:0 || exit:0",
  "schema_version": 1,
  "first_diff_offset": null,
  "left_byte": null,
  "right_byte": null,
  "difference_kind": null,
  "runs": 2,
  "disagreements": 0,
  "stable": true
}
```

A finding that disagrees only sometimes is `stable: false` and is likely
noise, not a real bug. One target that cannot start is reported as a
difference (`exit:127`) and is stable. Empty output gives `first_diff_offset:
null` and null bytes.

Limits: `--repeat` must be at least 1. Launch errors are treated as a
difference, not a crash of difffuzz.

## Saved target output

Every finding directory now also contains the captured streams:

- `left.stdout.bin`, `right.stdout.bin`
- `left.stderr.bin`, `right.stderr.bin`

`report.json` adds `stdout_size` and `stderr_size` to each side, so you can
triage without re-running the targets. A target that cannot start is treated
as a finding (`exit:127`) rather than crashing difffuzz. Empty output gives
size `0`.

Limits: outputs are saved in full (they are already captured in memory).

## Triage navigation

Each finding `report.json` includes a `dir` field with the finding folder path.
`difffuzz triage` prints `dirs:` for each group so you can open the folder
directly:

```text
1x exit:0 vs exit:2  sizes: 6  stdout bytes (left/right): 3/3  dirs: out/finding-000
```

## Stopping early

`--max-findings N` stops the campaign once N distinct findings have been
saved. Useful when you only need a few inputs to start fixing:

```sh
$ difffuzz run --left ... --right ... --seed seed.bin --iters 1000 --max-findings 3
```

## Reproduce command in reports

Each `report.json` now includes `reproduce_command` and `minimise_command`.

## Ignore difference kinds

`--ignore-kind KIND` skips findings of that kind during a run. Repeat the
option to ignore more than one kind.

```json
{
  "findings": 0,
  "ignore_kinds": [
    "exit_code"
  ]
}
```

Limit: ignored kinds are not saved as findings and are not counted as
duplicates.

## Signal name in reports

When an exit code is a signal (negative code), the report includes the signal
name. `schema_version` stays `1`.

```json
{
  "left": {
    "code": -11,
    "signal": "SIGSEGV"
  },
  "right": {
    "code": 0,
    "signal": null
  }
}
```

Limit: only common POSIX signals are named. Other negative codes keep
`signal: null`.
`difffuzz triage` also prints the reproduce command for each group:

```sh
$ difffuzz triage findings/
1x exit:0 vs exit:2  sizes: 6  stdout bytes (left/right): 4/0  dirs: findings/finding-000  reproduce: difffuzz reproduce findings/finding-000/seed.json
```

## Minimising a whole run

`difffuzz minimise DIR` shrinks every saved finding in a directory and writes
`minimised.bin` next to each seed:

```sh
$ difffuzz minimise findings/
finding-000  6 bytes -> 2 bytes  exit:0 || exit:2  wrote findings/finding-000/minimised.bin
difffuzz: minimised 1/1 findings
```

## Replaying a whole run

`difffuzz reproduce DIR` replays every `seed.json` in a findings directory and
reports how many still reproduce:

```sh
$ difffuzz reproduce findings/
finding-000  reproduced  exit:0 vs exit:2  exit:0 || exit:2
difffuzz: 1/1 findings still reproduce
```

## Seed directories

`--seed DIR` loads every regular file in a directory (not recursive, sorted by
file name). It can be repeated and mixed with `--seed FILE`. Subdirectories are
ignored, and an empty directory exits 2. `config.seeds` counts the loaded files.

```sh
$ mkdir -p corpus/start && printf 'FZdiff' > corpus/start/a.bin && printf 'FZcrash' > corpus/start/b.bin
$ difffuzz run --left "python3 tests/targets/target_a.py" --right "python3 tests/targets/target_b.py" \
              --seed corpus/start --iters 0 --no-minimize --out findings --json
```

```json
{
  "schema_version": 1,
  "findings": 2,
  "duplicates": 0,
  "executions": 4,
  "iterations": 0,
  "config": {"seeds": 2, "iterations": 0, "shrink": false}
}
```

Limit: one directory level only; files inside subdirectories are not loaded.
A directory with no regular files is an error (exit 2).

## Run configuration in the report

`summary.json` now includes a `config` block with the target commands,
timeout, iterations, rng seed, compare-stdout flag, shrink flag, working
directory and number of seeds. `difffuzz triage` prints the left and right
commands, so a later triage knows exactly how the run was made.

```json
{
  "schema_version": 1,
  "findings": 1,
  "config": {
    "left": ["python", "target_a.py"],
    "right": ["python", "target_b.py"],
    "timeout": 10.0,
    "iterations": 0,
    "rng_seed": 0,
    "compare_stdout": false,
    "shrink": true,
    "cwd": null,
    "seeds": 1
  }
}
```

Limits: the config reflects the arguments passed to `campaign`; it is not
updated if findings are edited by hand.
