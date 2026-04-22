# Changelog

This project keeps a short manual changelog for the current checked-in milestone.

## 0.1.0

- Added reproducible PowerShell setup, test, and example-run scripts under `scripts/`.
- Hardened schema validation and user-facing schema error handling.
- Added `column_rules` support for per-column validation behavior.
- Added `allow_empty_string` for column-scoped allowed blank handling.
- Added `unique` for non-ID column duplicate checks.
- Added numeric `min` and `max` range checks for numeric `column_rules` columns.
- Kept exit codes stable: `0` for clean success, `1` for execution failure, and `2` for successful runs with QC findings.
- Added machine-readable summary status fields plus top-level `tool_version`
  (`0.1.0`) and `summary_schema_version` (`1`) metadata for automation and
  batch processing.
- Added a compact directory-mode `batch_summary.tsv` derived from per-file
  summary data for automation-friendly batch runs.
- Added narrow non-numeric string validation in `column_rules` with `regex`,
  `min_length`, and `max_length`, plus separate `regex_mismatches` and
  `length_violations` QC categories.
- Added a standard `--version` flag and polished installed-user entry points,
  including `run_example.ps1` preferring `phenotype-qc` and falling back to
  `python -m phenotype_qc`.
- Added `run_batch_demo.ps1` plus concise PowerShell automation-consumption
  docs for exit-code handling, `summary.json`, and directory-mode
  `batch_summary.tsv`.
- Added `release_check.ps1` for a one-command release smoke workflow that
  verifies `--version`, runs the test suite, runs single-file and
  directory-mode demos, and checks deterministic outputs under
  `reports/release_check/`.
- Added a minimal GitHub Actions CI workflow that performs an editable
  install, runs `pytest`, verifies both `--version` entry points, and runs a
  deterministic single-file CLI smoke command on Windows and Ubuntu.
