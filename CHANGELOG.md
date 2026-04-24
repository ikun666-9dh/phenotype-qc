# Changelog

This project keeps a short manual changelog for the current checked-in milestone.

## 0.1.0

Initial installable release of `phenotype_qc`: a small phenotype/sample table
QC CLI with deterministic local scripts, machine-readable outputs, and a
checked-in schema example pack.

- Packaging and UX:
  editable install via `pyproject.toml`, `phenotype-qc` and
  `python -m phenotype_qc` entry points, `--version`, and reproducible
  PowerShell helper scripts for setup, testing, demos, and release checks.
- Validation features:
  legacy schema support plus `column_rules`, `allow_empty_string`, non-ID
  `unique`, numeric `min` / `max`, non-numeric `regex` / `min_length` /
  `max_length`, allowed values, and genotype sample-list comparison.
- Outputs and automation:
  stable exit codes (`0`, `1`, `2`), Markdown reports, `summary.json` with
  status and version metadata, per-column summary TSVs, issue detail TSVs, and
  directory-mode `batch_summary.tsv`.
- Project polish:
  checked-in schema examples, concise automation examples, deterministic
  `release_check.ps1`, minimal GitHub Actions CI on Windows and Ubuntu, and
  documented output-contract guardrails with regression tests for
  `summary.json` and `batch_summary.tsv`, plus a checked-in release-notes draft.
