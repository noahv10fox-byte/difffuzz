# Changelog

All notable changes to this project will be documented in this file.

## [0.22.0] - 2026-12-16

### Added
- `triage --limit N` now applies to the findings-directory triage output,
  capping the number of findings shown (text and JSON). `--json` reports
  `limit` and `shown_findings` when a limit is set. A negative value is
  rejected. Restored the `run`, `reproduce` and `minimise` subcommands that
  were lost in 0.21.0.

## [0.21.0] - 2026-12-16

### Added
- `triage --limit N` restricts the number of triage entries printed. With
  `--json`, the `limit` field records the requested value and `entries`
  contains only the first N entries. A negative value is rejected.

## [0.20.0] - 2026-12-15

### Added
- Initial release with triage and run commands.
