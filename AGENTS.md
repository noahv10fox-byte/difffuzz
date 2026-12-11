# difffuzz

difffuzz runs the same input against two programs, keeps the inputs where they disagree, and shrinks them with delta debugging.

## Run

```sh
python -m pip install -e .[dev]
python -m pytest --cov --cov-fail-under=83
python -m ruff check .
```

## Structure

`src/difffuzz/mutate.py` — mutation engine (bit flips, bytes, interesting values, splice, dictionary).
`src/difffuzz/runner.py` — run one target, capture the outcome.
`src/difffuzz/triage.py` — crash names, signatures, minimisation (delta debugging).
`src/difffuzz/campaign.py` — the loop, findings and reports.
`src/difffuzz/cli.py` — command line (`run`, `triage`).
`tests/targets/` — two small programs that disagree on purpose.

## Adding a feature

Add code, add a test in `tests/`, keep coverage above 83%. The test targets in `tests/targets/` are small C programs compiled on Linux; on Windows the tests are skipped.
