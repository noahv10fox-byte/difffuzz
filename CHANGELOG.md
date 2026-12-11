# Changelog

All notable changes to this project will be documented in this file.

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
