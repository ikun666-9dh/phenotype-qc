# phenotype_qc

`phenotype_qc` is a small Python CLI for validating phenotype/sample tables and writing report outputs for single-file or batch runs.

## Requirements

- Python 3.11 is preferred for the most reproducible local setup
- the pinned dependencies in `requirements.txt` and `requirements-dev.txt`

## Quickstart

Create the local virtual environment and install the pinned dependencies:

```powershell
.\scripts\setup.ps1
```

Run the full test suite with the virtual environment interpreter:

```powershell
.\scripts\test.ps1
```

Run the checked-in example data with fixed outputs under `reports/example/`:

```powershell
.\scripts\run_example.ps1
```

After the example run, you should have:

- `reports/example/report.md`
- `reports/example/summary.json`
- `reports/example/summary_columns.tsv`
- detail TSVs under `reports/example/issues/`

If you need to bypass the PowerShell execution policy for a single run, use:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\setup.ps1
```

## v0.2 CLI

Run the CLI on a single file with schema and genotype sample list support:

```powershell
python .\src\phenotype_qc.py `
  --input .\data\example.tsv `
  --schema .\config\schema.json `
  --sample-list .\data\genotype_ids.txt `
  --report-out .\reports\report.md `
  --summary-out .\reports\summary.json `
  --detail-dir .\reports\issues
```

Run the CLI on a directory for batch processing:

```powershell
python .\src\phenotype_qc.py `
  --input .\data `
  --schema .\config\schema.json `
  --sample-list .\data\genotype_ids.txt `
  --report-out .\reports\batch_report.md `
  --summary-out .\reports\batch_summary.json `
  --detail-dir .\reports\issues
```

The tool now supports:

- CSV or TSV inputs
- auto-detecting comma versus tab delimiters
- a schema JSON file for required columns, numeric columns, and allowed values
- a genotype sample list text file with one sample ID per line
- single-file mode and directory batch mode
- a Markdown report
- a summary JSON file with per-file `column_summary` missingness details
- a per-column summary TSV next to the summary JSON
- issue detail TSV files under `reports/issues/`

All generated outputs must stay under `reports/`.

The checks include:

- missing required columns
- missing values by column
- duplicate sample IDs
- non-numeric values in numeric columns
- invalid allowed values
- missing-rate threshold violations for trait columns defined in the schema
- phenotype IDs missing from the genotype list
- genotype IDs missing from the phenotype file

## Backward Compatibility

The legacy `--out` flag still works as an alias for `--report-out`. When you use it, the CLI derives:

- summary JSON at the same path with a `.json` suffix
- per-column summary TSV at the same path with a `_columns.tsv` suffix
- detail TSVs under a sibling `issues/` directory

## Schema Notes

The checked-in `config/schema.json` includes missing-rate threshold examples
for this project, and the CLI applies thresholds from whichever schema file
you pass to `--schema`.

The schema file must be a JSON object. When present, the CLI supports both the legacy top-level fields and the optional `column_rules` form.

Legacy fields still work:

- `id_column` to be a non-empty string
- `required_columns` to be a list of strings
- `numeric_columns` to be a list of strings
- `allowed_values` to be an object that maps column names to lists of allowed values
- `missing_rate_thresholds` to be an object that maps column names to numeric thresholds in the range `0` to `1`

The optional `column_rules` field must be an object that maps column names to rule objects. Each rule object can include:

- `required`: boolean
- `numeric`: boolean
- `allowed_values`: list
- `missing_rate_threshold`: number in the range `0` to `1`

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
      "missing_rate_threshold": 0.2
    },
    "CC": {
      "allowed_values": [0, 1, "0", "1"]
    }
  }
}
```

If both legacy fields and `column_rules` are present, the CLI merges them and `column_rules` wins per property for the same column. For example, `column_rules.PH.numeric` overrides the legacy `numeric_columns` rule for `PH`, while legacy settings for other properties on `PH` still apply unless `column_rules` also overrides them.

When the legacy schema omits `numeric_columns`, the existing default still applies: every input column other than `id_column` is treated as numeric unless `column_rules` overrides that column with `numeric: false`.

If the schema JSON is malformed or any schema field has the wrong shape, the CLI exits before reading input tables or writing outputs and prints a clear `Error:` message to stderr. Non-standard JSON constants such as `NaN` and `Infinity` are rejected.

The schema JSON can also define per-column missing-rate thresholds:

```json
{
  "missing_rate_thresholds": {
    "PH": 0.2,
    "EH": 0.1
  }
}
```

Threshold values are fractions between `0` and `1`. If a column's missing rate is greater than its threshold, the CLI records a detail TSV entry and marks the issue in the report and summary JSON.

The Markdown report also includes a per-file missingness table with:

- missing count per column
- missing rate per column
- configured threshold, when present
- whether the column exceeds that threshold

## Reproducibility Notes

- `collect_input_files()` processes directory inputs in sorted path order
- the helper scripts run the project from the repository root
- Markdown, JSON, and TSV outputs are written as UTF-8 with explicit `\n` line endings
- issue detail TSV files are written in a stable sorted order

## Testing

Run the test suite with:

```powershell
pytest -q
```
