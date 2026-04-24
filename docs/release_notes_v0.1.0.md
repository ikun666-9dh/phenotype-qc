# Release Notes Draft: v0.1.0

`phenotype_qc` v0.1.0 is the first installable release candidate for
deterministic local phenotype/sample-table QC.

## Summary

- Installable CLI with both `phenotype-qc` and `python -m phenotype_qc`
  entry points, plus `--version`.
- Machine-readable outputs for automation: `summary.json`, issue detail TSVs,
  per-column summary TSVs, and directory-mode `batch_summary.tsv`.
- Checked-in schema example pack under `config/` for legacy and
  `column_rules`-based validation.
- Deterministic PowerShell workflows for setup, demos, automation consumption,
  and pre-release validation via `.\scripts\release_check.ps1`.
- Minimal GitHub Actions CI that verifies editable install, both CLI entry
  points, the pytest suite, and a checked-in smoke run.

## Included Validation Coverage

- Required columns, missing values, allowed values, missing-rate thresholds,
  duplicate IDs, non-ID `unique`, numeric `min` / `max`, non-numeric `regex`,
  `min_length`, and `max_length`.
- Genotype sample-list comparison for phenotype IDs missing from genotype and
  genotype IDs missing from phenotype.
- Single-file and directory-mode runs with stable exit codes:
  `0` for clean success, `1` for execution failure, and `2` for successful runs
  with QC findings.

## Release Validation

Recommended manual pre-release check from the repository root:

```powershell
.\scripts\release_check.ps1
```

This verifies version reporting, runs the test suite, runs the checked-in
single-file and directory demos, and confirms deterministic outputs under
`reports/release_check/`.
