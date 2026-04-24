# Automation Examples

These PowerShell examples are meant for simple local automation around the
checked-in batch demo or your own directory-mode runs.

## Run a Deterministic Batch Demo

```powershell
.\scripts\run_batch_demo.ps1
```

This writes outputs under `.\reports\batch_demo\` and preserves the CLI exit
code.

## Check `$LASTEXITCODE`

Treat exit code `1` as an execution failure and exit code `2` as a successful
run with QC findings:

```powershell
.\scripts\run_batch_demo.ps1

switch ($LASTEXITCODE) {
  0 { Write-Host "Run completed without QC findings." }
  1 { throw "phenotype_qc failed before completion." }
  2 { Write-Host "Run completed and QC findings were recorded." }
  default { throw "Unexpected exit code: $LASTEXITCODE" }
}
```

## Determine Clean vs `qc_issues` from `summary.json`

```powershell
$summary = Get-Content .\reports\batch_demo\batch_summary.json -Raw | ConvertFrom-Json

if ($summary.status -eq "clean" -and -not $summary.has_qc_issues) {
  Write-Host "Batch run is clean."
}
elseif ($summary.status -eq "qc_issues" -and $summary.has_qc_issues) {
  Write-Host "Batch run completed with QC findings."
}
else {
  throw "Unexpected summary status payload."
}
```

## Read `summary.json` with `ConvertFrom-Json`

```powershell
$summary = Get-Content .\reports\batch_demo\batch_summary.json -Raw | ConvertFrom-Json

$summary.status
$summary.tool_version
$summary.summary_schema_version
$summary.files_with_qc_issues
$summary.files | Select-Object source_file, status, has_qc_issues
```

## Read Per-File Status from `summary.json.files[]`

```powershell
$summary.files |
  Where-Object { $_.has_qc_issues } |
  Select-Object source_file, status, has_qc_issues
```

## Read `tool_version` and `summary_schema_version`

```powershell
"tool_version={0}" -f $summary.tool_version
"summary_schema_version={0}" -f $summary.summary_schema_version
```

## Read `batch_summary.tsv`

`batch_summary.tsv` is written only for directory inputs.

```powershell
$batchRows = Import-Csv .\reports\batch_demo\batch_summary.tsv -Delimiter "`t"

$batchRows | Select-Object `
  source_file, `
  status, `
  has_qc_issues, `
  row_count, `
  missing_values, `
  invalid_allowed_values
```

## List Only Files with QC Findings from `batch_summary.tsv`

```powershell
$batchRows |
  Where-Object { $_.has_qc_issues -eq "True" } |
  Select-Object source_file, status, missing_values, invalid_allowed_values
```

## Print a Concise Summary Status

```powershell
.\scripts\print_summary_status.ps1 -SummaryPath .\reports\batch_demo\batch_summary.json
```

## Run a Directory-Mode CLI Command Directly

```powershell
phenotype-qc `
  --input .\data `
  --schema .\config\schema.json `
  --sample-list .\data\genotype_ids.txt `
  --report-out .\reports\automation\report.md `
  --summary-out .\reports\automation\summary.json `
  --detail-dir .\reports\automation\issues
```

If the console script is unavailable:

```powershell
python -m phenotype_qc `
  --input .\data `
  --schema .\config\schema.json `
  --sample-list .\data\genotype_ids.txt `
  --report-out .\reports\automation\report.md `
  --summary-out .\reports\automation\summary.json `
  --detail-dir .\reports\automation\issues
```
