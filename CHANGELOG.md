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