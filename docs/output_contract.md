# Output Contract

This document describes the current machine-readable output contract written by
`phenotype_qc` `0.1.0`.

Use `summary_schema_version` as the contract marker for `summary.json`.
The current value is `"1"`.

This is a practical description of what downstream automation may rely on
today. Future versions may add fields, but automation should continue to key on
`summary_schema_version` and the fields listed here.

This document covers the legacy default QC output contract only. The
stats / canonical GWAS-preparation manifests are documented separately in
`docs/canonical_outputs.md` and use their own row-count semantics.

## `summary.json` Top-Level Fields

Current top-level fields:

- `tool_version`
- `summary_schema_version`
- `input`
- `schema`
- `sample_list`
- `status`
- `has_qc_issues`
- `files_processed`
- `files_clean`
- `files_with_qc_issues`
- `totals`
- `files`
- `summary_path`
- `column_summary_path`

Current `totals` fields:

- `row_count`
- `issue_counts`

`status` is currently `"clean"` or `"qc_issues"`.
`summary_path` and `column_summary_path` are stored relative to the active
`--reports-root`.

## `summary.json` Per-File Fields

Each entry in `files` currently includes:

- `source_file`
- `delimiter`
- `row_count`
- `column_count`
- `status`
- `has_qc_issues`
- `missing_required_columns`
- `missing_values_by_column`
- `column_summary`
- `issue_counts`

## `issue_counts` Keys

The same current key set is used in:

- `summary.json` at `totals.issue_counts`
- `summary.json` at `files[].issue_counts`

Current keys:

- `missing_required_columns`
- `missing_values`
- `duplicate_sample_ids`
- `duplicate_column_values`
- `non_numeric_values`
- `out_of_range_values`
- `invalid_allowed_values`
- `regex_mismatches`
- `length_violations`
- `missing_rate_threshold_violations`
- `phenotype_ids_missing_from_genotype`
- `genotype_ids_missing_from_phenotype`

Treat `issue_counts` as a mapping keyed by these names. Downstream automation
should rely on the key names, not JSON field order.

## `batch_summary.tsv` Header Order

`batch_summary.tsv` is written only for directory inputs.

Current header order:

```text
source_file	status	has_qc_issues	row_count	missing_required_columns	missing_values	duplicate_sample_ids	duplicate_column_values	out_of_range_values	non_numeric_values	invalid_allowed_values	regex_mismatches	length_violations	missing_rate_threshold_violations	phenotype_ids_missing_from_genotype	genotype_ids_missing_from_phenotype
```

## Downstream Consumption Examples

Determine overall clean versus QC-issues status from `summary.json`:

```powershell
$summary = Get-Content .\reports\batch_demo\batch_summary.json -Raw | ConvertFrom-Json

if ($summary.status -eq "clean" -and -not $summary.has_qc_issues) {
  Write-Host "All processed files are clean."
}
else {
  Write-Host "One or more files have QC findings."
}
```

Read per-file status from `summary.json.files[]`:

```powershell
$summary.files | Select-Object source_file, status, has_qc_issues
```

Read the contract markers:

```powershell
"tool_version={0} summary_schema_version={1}" -f `
  $summary.tool_version, `
  $summary.summary_schema_version
```

List only files with QC findings from `batch_summary.tsv`:

```powershell
$rows = Import-Csv .\reports\batch_demo\batch_summary.tsv -Delimiter "`t"

$rows |
  Where-Object { $_.has_qc_issues -eq "True" } |
  Select-Object source_file, status, missing_values, invalid_allowed_values
```

For a concise human-readable status printout, you can also use:

```powershell
.\scripts\print_summary_status.ps1 -SummaryPath .\reports\batch_demo\batch_summary.json
```
