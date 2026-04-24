# phenotype_qc

`phenotype_qc` is a small Python CLI for validating phenotype/sample tables and writing report outputs for single-file or batch runs.

## Current Capabilities

- Installable CLI entry points via both `phenotype-qc` and `python -m phenotype_qc`
- Single-file and directory-mode validation for CSV or TSV phenotype inputs
- Schema-based validation plus optional genotype sample-list comparison
- Optional GWAS phenotype export support for EMMAX, GCTA, rMVP, and GEMMA
- Markdown, JSON, and TSV outputs written under a selected reports root
- PowerShell helper scripts for setup, demos, testing, and release checks

## Requirements

- Python 3.11 is preferred for the most reproducible local setup
- the pinned dependencies in `requirements.txt` and `requirements-dev.txt`

## Install

For the Windows-friendly local setup helper, run:

```powershell
.\scripts\setup.ps1
```

This creates `.\.venv`, installs the pinned dependencies, and installs the
project in editable mode so both `python -m phenotype_qc` and `phenotype-qc`
work from that environment.

The shortest installed check is:

```powershell
phenotype-qc --version
```

For a manual editable install in an existing environment:

```powershell
python -m pip install -r .\requirements-dev.txt
python -m pip install --no-build-isolation -e .
```

If you need to bypass the PowerShell execution policy for a single run, use:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\setup.ps1
```

## Quickstart

Run the full test suite with the virtual environment interpreter:

```powershell
.\scripts\test.ps1
```

Run the checked-in example data with fixed outputs under `reports/example/`:

```powershell
.\scripts\run_example.ps1
```

The example script prefers the installed `phenotype-qc` command when it can
find it, and otherwise falls back to `python -m phenotype_qc`.

After the example run, you should have:

- `reports/example/report.md`
- `reports/example/summary.json`
- `reports/example/summary_columns.tsv`
- detail TSVs under `reports/example/issues/`

The checked-in example data in `data/example.tsv` contains QC findings, so a
successful example run may legitimately return exit code `2` while still
writing the normal outputs.

## Release Check

For a one-command pre-merge or pre-tag smoke workflow from the repository
root, run:

```powershell
.\scripts\release_check.ps1
```

The release check uses the selected Python environment consistently, verifies
`--version`, runs the test suite, runs a single-file demo, runs a
directory-mode batch demo, and confirms these fixed outputs under
`.\reports\release_check\`:

- `single/report.md`
- `single/summary.json`
- `batch/report.md`
- `batch/summary.json`
- `batch/batch_summary.tsv`

Like the other helper scripts, it prefers the installed `phenotype-qc` entry
point when available and otherwise falls back to `python -m phenotype_qc`.

## v0.2 CLI

After installation, the shortest path is the console script:

```powershell
phenotype-qc `
  --version

phenotype-qc `
  --input .\data\example.tsv `
  --schema .\config\schema.json `
  --sample-list .\data\genotype_ids.txt `
  --reports-root .\reports `
  --report-out .\reports\report.md `
  --summary-out .\reports\summary.json `
  --detail-dir .\reports\issues
```

If the console script is unavailable, the equivalent module form is:

```powershell
python -m phenotype_qc `
  --input .\data\example.tsv `
  --schema .\config\schema.json `
  --sample-list .\data\genotype_ids.txt `
  --reports-root .\reports `
  --report-out .\reports\report.md `
  --summary-out .\reports\summary.json `
  --detail-dir .\reports\issues
```

Run the CLI on a directory for batch processing:

```powershell
phenotype-qc `
  --input .\data `
  --schema .\config\schema.json `
  --sample-list .\data\genotype_ids.txt `
  --reports-root .\reports `
  --report-out .\reports\batch_report.md `
  --summary-out .\reports\batch_summary.json `
  --detail-dir .\reports\issues
```

If you are working directly from a repository checkout, the existing
script-style path still works:

```powershell
python .\src\phenotype_qc.py `
  --input .\data\example.tsv `
  --schema .\config\schema.json `
  --sample-list .\data\genotype_ids.txt `
  --reports-root .\reports `
  --report-out .\reports\report.md `
  --summary-out .\reports\summary.json `
  --detail-dir .\reports\issues
```

Directory-mode runs also write `.\reports\batch_summary.tsv` next to the JSON
summary. Single-file runs do not create this extra batch-only TSV.

The optional `--reports-root` flag sets the allowed root for generated outputs.
If you omit it, the CLI keeps the existing default behavior and treats
`.\reports\` under the current working directory as the allowed root.

The tool now supports:

- CSV or TSV inputs
- auto-detecting comma versus tab delimiters
- a schema JSON file for required columns, numeric columns, and allowed values
- a genotype sample list text file with one sample ID per line
- single-file mode and directory batch mode
- a Markdown report
- a summary JSON file with `tool_version` and `summary_schema_version` metadata, per-file `column_summary` missingness details, per-file `status` / `has_qc_issues`, and top-level `status`, `has_qc_issues`, `files_clean`, and `files_with_qc_issues` fields for automation
- a per-column summary TSV next to the summary JSON
- a compact `batch_summary.tsv` next to the summary JSON for directory inputs
- issue detail TSV files under `reports/issues/`

All generated outputs must stay under the selected reports root. When you do
not pass `--reports-root`, the default root is `.\reports\`.

## GWAS Phenotype Exports

The CLI can optionally write phenotype export files for:

- EMMAX
- GCTA
- rMVP
- GEMMA

These exports are in addition to the normal QC outputs. They do not change the
existing QC report, summary, detail TSV, or exit-code behavior.

Current export rules:

- GWAS export currently supports only single-file `--input` values
- all export outputs must stay under the active `--reports-root`
- `--gwas-out-dir` selects the export directory under that reports root
- if `--gwas-fid-column` and `--gwas-iid-column` are omitted, both default to
  the selected sample ID
- if `--gwas-genotype-order` is provided, exported rows follow that order
- EMMAX, rMVP, and GEMMA always write missing phenotype values as `NA`
- GCTA writes missing phenotype values as `NA` by default and supports
  `--gcta-missing-token -9`

If QC findings are present, the CLI may still write valid GWAS export files and
return exit code `2`, preserving the existing QC contract.

### EMMAX Example

```powershell
phenotype-qc `
  --input .\data\example.tsv `
  --schema .\config\schema.json `
  --reports-root .\reports `
  --report-out .\reports\gwas\report.md `
  --summary-out .\reports\gwas\summary.json `
  --detail-dir .\reports\gwas\issues `
  --gwas-format emmax `
  --gwas-trait PH `
  --gwas-trait EH `
  --gwas-covariate age `
  --gwas-genotype-order .\data\cohort.tfam `
  --gwas-out-dir .\reports\gwas\exports
```

EMMAX writes one no-header phenotype file per selected trait with:

- `FAMID`
- `INDID`
- phenotype value

It also writes an optional no-header covariate file that starts with `FAMID`
and `INDID`.

### GCTA Example

```powershell
phenotype-qc `
  --input .\data\example.tsv `
  --schema .\config\schema.json `
  --reports-root .\reports `
  --report-out .\reports\gcta\report.md `
  --summary-out .\reports\gcta\summary.json `
  --detail-dir .\reports\gcta\issues `
  --gwas-format gcta `
  --gwas-trait PH `
  --gwas-trait EH `
  --gwas-covariate age `
  --gcta-covar sex `
  --gcta-missing-token -9 `
  --gwas-out-dir .\reports\gcta\exports
```

GCTA writes one no-header phenotype file with:

- `FID`
- `IID`
- selected phenotype columns in the same order as the CLI flags

It also writes optional no-header `qcovar.tsv` and `covar.tsv` files that start
with `FID` and `IID`.

### GEMMA Example

```powershell
phenotype-qc `
  --input .\data\example.tsv `
  --schema .\config\schema.json `
  --reports-root .\reports `
  --report-out .\reports\gemma\report.md `
  --summary-out .\reports\gemma\summary.json `
  --detail-dir .\reports\gemma\issues `
  --gwas-format gemma `
  --gwas-trait PH `
  --gwas-trait EH `
  --gwas-genotype-order .\data\cohort.fam `
  --gwas-out-dir .\reports\gemma\exports
```

GEMMA writes one no-header BIMBAM-style phenotype file with one column per
selected trait, in the same order as the repeated `--gwas-trait` flags. When
`--gwas-genotype-order` is supplied, rows follow that genotype/sample order.
Use the generated file with GEMMA `-p`; GEMMA `-n` selects the 1-based phenotype
column recorded in `manifest.json`.

### rMVP Example

```powershell
phenotype-qc `
  --input .\data\example.tsv `
  --schema .\config\schema.json `
  --reports-root .\reports `
  --report-out .\reports\rmvp\report.md `
  --summary-out .\reports\rmvp\summary.json `
  --detail-dir .\reports\rmvp\issues `
  --gwas-format rmvp `
  --gwas-trait PH `
  --gwas-trait EH `
  --gwas-covariate age `
  --gwas-genotype-order .\data\genotype_order.txt `
  --gwas-out-dir .\reports\rmvp\exports
```

rMVP writes wide headered TSV files whose first column is `taxa`. When an order
file is supplied, phenotype and covariate outputs follow that order exactly.
Because rMVP covariates are order-sensitive, check the generated
`sample_audit.tsv` and `manifest.json` before downstream analysis.

See [docs/gwas_export_contract.md](docs/gwas_export_contract.md) for the
current output layout, manifest fields, genotype-order behavior, and filename
sanitization rules.

The checks include:

- missing required columns
- missing values by column
- duplicate sample IDs
- duplicate values in non-ID columns when `column_rules.<column>.unique` is enabled
- non-numeric values in numeric columns
- out-of-range values in numeric columns when `column_rules.<column>.min` or `max` is enabled
- invalid allowed values
- regex mismatches in non-numeric columns when `column_rules.<column>.regex` is enabled
- length violations in non-numeric columns when `column_rules.<column>.min_length` or `max_length` is enabled
- missing-rate threshold violations for trait columns defined in the schema
- phenotype IDs missing from the genotype list
- genotype IDs missing from the phenotype file

## Backward Compatibility

The legacy `--out` flag still works as an alias for `--report-out`. When you use it, the CLI derives:

- summary JSON at the same path with a `.json` suffix
- per-column summary TSV at the same path with a `_columns.tsv` suffix
- detail TSVs under a sibling `issues/` directory

Directory inputs also write a sibling `batch_summary.tsv`. Single-file inputs do
not.

## Exit Codes

The CLI uses these exit codes:

- `0`: the program ran successfully and no QC findings were recorded
- `1`: the program failed before finishing, for example because of bad paths, invalid schema, malformed JSON, invalid CLI usage, or another execution error
- `2`: the program ran successfully and wrote the normal report, summary JSON, column summary TSV, detail TSV files, and directory-mode `batch_summary.tsv` when applicable, but one or more QC findings were recorded

Treat exit code `2` as "QC issues were found" rather than as a crash. The
checked-in example data may legitimately return `2` because it contains known
QC findings.

On successful runs, `summary.json` keeps the existing top-level `status` and
`has_qc_issues` fields. It also includes `files_clean` and
`files_with_qc_issues`, and each entry in `files` includes `status` and
`has_qc_issues` for automation-friendly single-file and directory-mode runs.
It also includes `tool_version` and `summary_schema_version` metadata:

- `status: "clean"` and `has_qc_issues: false` for clean runs
- `status: "qc_issues"` and `has_qc_issues: true` when QC findings were recorded
- `files_clean` and `files_with_qc_issues` count clean versus QC-issue files in directory mode
- `tool_version` identifies the CLI release and matches the package metadata version
- `summary_schema_version` identifies the machine-readable `summary.json` shape

Directory-mode runs also write a compact `batch_summary.tsv` with one row per
processed file. Its columns mirror each file entry's `status`,
`has_qc_issues`, `row_count`, and `issue_counts` data from `summary.json`.
Single-file runs do not create this extra batch-only TSV.

The top-level `summary_path` and `column_summary_path` fields in `summary.json`
are stored relative to the active `--reports-root`.

## Automation Consumption

For a fixed directory-mode demo against the checked-in sample inputs, run:

```powershell
.\scripts\run_batch_demo.ps1
```

This writes deterministic demo outputs under `.\reports\batch_demo\` and keeps
the CLI exit code unchanged.

For PowerShell automation, treat exit code `1` as an execution failure and
exit code `2` as a successful run that wrote outputs but recorded QC findings:

```powershell
.\scripts\run_batch_demo.ps1

if ($LASTEXITCODE -eq 1) {
  throw "phenotype_qc failed before completing."
}

if ($LASTEXITCODE -eq 2) {
  Write-Host "QC findings were recorded."
}
```

Read `summary.json` with `ConvertFrom-Json`:

```powershell
$summary = Get-Content .\reports\batch_demo\batch_summary.json -Raw | ConvertFrom-Json
$summary.status
$summary.tool_version
$summary.files_with_qc_issues
$summary.files | Select-Object source_file, status, has_qc_issues
```

Read `batch_summary.tsv` for one row per processed input file:

```powershell
$batchRows = Import-Csv .\reports\batch_demo\batch_summary.tsv -Delimiter "`t"
$batchRows | Select-Object source_file, status, has_qc_issues, row_count
```

`batch_summary.tsv` is generated only for directory inputs, including the
checked-in batch demo. Single-file runs do not create it.

See [docs/automation_examples.md](docs/automation_examples.md) for additional
copyable PowerShell automation examples.

See [CHANGELOG.md](CHANGELOG.md) for a short summary of the current milestone.

## Schema Examples

The repository includes these checked-in example schemas as copyable starting
points:

- `config/schema.json`: legacy schema form with required columns, numeric
  columns, allowed values, and missing-rate thresholds
- `config/schema_column_rules.json`: baseline `column_rules` form with required
  columns, numeric columns, allowed values, and missing-rate thresholds
- `config/schema_range_rules.json`: numeric range checks with `min` and `max`
- `config/schema_string_rules.json`: non-numeric string checks with `regex`,
  `min_length`, and `max_length`
- `config/schema_unique_rules.json`: uniqueness checks on a non-ID column with
  `unique: true`
- `config/schema_advanced.json`: a realistic mixed example that combines
  required columns, numeric ranges, allowed values, string rules, non-ID
  uniqueness, missing-rate thresholds, and `allow_empty_string`

Use any of them directly with `--schema`, then copy the closest example into
your own config and adjust the column names and rule values for your study.

## Schema Notes

The schema file must be a JSON object. When present, the CLI supports both the
legacy top-level fields and the optional `column_rules` form.

### Legacy Schema Form

Legacy fields still work:

- `id_column`: non-empty string
- `required_columns`: list of strings
- `numeric_columns`: list of strings
- `allowed_values`: object that maps column names to lists of allowed values
- `missing_rate_thresholds`: object that maps column names to numeric thresholds in the range `0` to `1`

Example:

```json
{
  "id_column": "sample_id",
  "required_columns": ["sample_id", "PH", "EH", "CC"],
  "numeric_columns": ["PH", "EH", "CC"],
  "allowed_values": {
    "CC": [0, 1, "0", "1"]
  },
  "missing_rate_thresholds": {
    "PH": 0.5,
    "EH": 0.5,
    "CC": 0.5
  }
}
```

### `column_rules` Schema Form

The optional `column_rules` field must be an object that maps column names to
rule objects. Each rule object can include:

- `required`: boolean
- `numeric`: boolean
- `allowed_values`: list
- `missing_rate_threshold`: number in the range `0` to `1`
- `allow_empty_string`: boolean
- `unique`: boolean
- `min`: number
- `max`: number
- `regex`: string
- `min_length`: non-negative integer
- `max_length`: non-negative integer

Example:

```json
{
  "id_column": "sample_id",
  "column_rules": {
    "sample_id": {
      "required": true
    },
    "PH": {
      "required": true,
      "numeric": true,
      "missing_rate_threshold": 0.5
    },
    "EH": {
      "required": true,
      "numeric": true,
      "missing_rate_threshold": 0.5
    },
    "CC": {
      "required": true,
      "numeric": true,
      "allowed_values": [0, 1, "0", "1"],
      "missing_rate_threshold": 0.5
    }
  }
}
```

### Precedence When Both Forms Are Present

The CLI builds each column's rules in this order:

1. defaults
2. legacy top-level fields
3. explicit `column_rules` properties

In plain language: the CLI starts with defaults, then applies the legacy
schema fields, then overwrites only the properties that you explicitly set in
`column_rules`. Think of `column_rules` as per-property overrides: it only
changes the properties you spell out, and it does not replace the whole rule
for that column.

For example, if legacy fields say `PH` is numeric and has a missing-rate
threshold, and `column_rules.PH` only says `"required": true`, then `PH` stays
numeric and keeps the legacy threshold. If `column_rules.PH.numeric` is set to
`false`, that one property overrides the legacy numeric setting for `PH`.

When the legacy schema omits `numeric_columns`, the existing default still
applies: every input column other than `id_column` is treated as numeric unless
`column_rules` overrides that column with `numeric: false`.

`allow_empty_string` is supported only inside `column_rules`. When
`column_rules.<column>.allow_empty_string` is `true`, a literal empty field in
that column is treated as an allowed present blank for that column only. This
only changes three checks for that column:

- missing-value counting
- numeric validation
- `allowed_values` validation

It does not change the CLI's global NA parsing or other validations. Tokens such
as `NA`, `NaN`, or whitespace-only strings keep their current behavior; only
cells that are literal empty fields under the current parser are treated as
allowed blanks. When the property is absent or `false`, the current behavior
stays the same.

`unique` is also supported only inside `column_rules`, and only for non-ID
columns in this version. When `column_rules.<column>.unique` is `true`,
duplicate present values in that column are recorded as QC findings under the
`duplicate_column_values` category. Missing values do not participate, and
literal empty fields already excluded by `allow_empty_string: true` for that
same column also do not participate. Setting `column_rules.<id_column>.unique`
to `true` is rejected, because the active `id_column` already has built-in
duplicate checking. When it is absent or `false`, the existing ID duplicate
behavior stays unchanged.

`min` and `max` are also supported only inside `column_rules`. They can be used
independently, and only when both are present does the schema require
`min <= max`. In this version they only apply to numeric columns. Present
numeric values below `min` or above `max` are recorded as QC findings under the
`out_of_range_values` category. Missing values do not participate, literal
empty fields already excluded by `allow_empty_string: true` for that same
column do not participate, equality to the configured bound is allowed, and
non-numeric present values stay only in `non_numeric_values`.

Minimal copyable range-rule example:

```json
{
  "id_column": "sample_id",
  "column_rules": {
    "sample_id": {
      "required": true
    },
    "PH": {
      "required": true,
      "numeric": true,
      "min": 100,
      "max": 130
    }
  }
}
```

The checked-in example at `config/schema_range_rules.json` shows the same
pattern applied to multiple numeric columns.

`regex`, `min_length`, and `max_length` are also supported only inside
`column_rules`. In this version they only apply to non-numeric columns, so a
column using them should usually set `numeric: false` explicitly. `regex` uses
full-string matching with Python regular expressions. `min_length` and
`max_length` can be used independently, and only when both are present does the
schema require `min_length <= max_length`. Present values that fail the regex
are recorded under `regex_mismatches`; present values shorter than
`min_length` or longer than `max_length` are recorded under
`length_violations`. Missing values do not participate, literal empty fields
already excluded by `allow_empty_string: true` for that same column do not
participate, and no trimming, case-folding, or other normalization is applied.

Minimal copyable string-rule example:

```json
{
  "id_column": "sample_id",
  "column_rules": {
    "sample_id": {
      "required": true
    },
    "CODE": {
      "numeric": false,
      "regex": "^[A-Z]{2}-[0-9]{3}$",
      "min_length": 6,
      "max_length": 6
    }
  }
}
```

The checked-in example at `config/schema_string_rules.json` shows the same
pattern using a realistic `visit_code` field, and
`config/schema_advanced.json` shows how those string rules can be combined with
numeric checks, allowed values, non-ID uniqueness, thresholds, and
`allow_empty_string`.

If the schema JSON is malformed or any schema field has the wrong shape, the
CLI exits before reading input tables or writing outputs and prints a clear
`Error:` message to stderr. Non-standard JSON constants such as `NaN` and
`Infinity` are rejected.

Threshold values are fractions between `0` and `1`. If a column's missing rate is greater than its threshold, the CLI records a detail TSV entry and marks the issue in the report and summary JSON.

The Markdown report also includes a per-file missingness table with:

- missing count per column
- missing rate per column
- configured threshold, when present
- whether the column exceeds that threshold

## Reproducibility Notes

- `collect_input_files()` processes directory inputs in sorted path order, and
  directory-mode `batch_summary.tsv` preserves that order
- the helper scripts run the project from the repository root
- Markdown, JSON, and TSV outputs are written as UTF-8 with explicit `\n` line endings
- issue detail TSV files are written in a stable sorted order

## Support Matrix

- Primary local workflow: Windows + PowerShell helper scripts
- CI coverage: Windows and Ubuntu
- Supported entry points: `phenotype-qc` and `python -m phenotype_qc`

## Current Limitations

- The schema format is JSON only in this version
- `batch_summary.tsv` is produced only for directory inputs
- GWAS phenotype export currently supports only single-file inputs
- All generated outputs must stay under the selected reports root
- The CLI reports QC findings but does not modify input files

## Release Checklist

- Run `.\scripts\release_check.ps1`
- Confirm the checked outputs under `.\reports\release_check\`
- Confirm [CHANGELOG.md](CHANGELOG.md) and [docs/release_notes_v0.1.0.md](docs/release_notes_v0.1.0.md) match the release candidate

## Testing

Run the test suite with:

```powershell
pytest -q
```
