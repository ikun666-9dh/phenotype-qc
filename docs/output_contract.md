# Output Contract

This document describes the current machine-readable output contract written by
`phenotype_qc` `0.1.0`.

Use `summary_schema_version` as the contract marker for `summary.json`.
The current value is `"1"`.

This is a practical description of what downstream automation may rely on
today. Future versions may add fields, but automation should continue to key on
`summary_schema_version` and the fields listed here.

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
- `column_count`
- `issue_counts`

`status` is currently `"clean"` or `"qc_issues"`.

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
