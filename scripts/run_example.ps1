param(
    [string]$PythonExecutable = ".\.venv\Scripts\python.exe",
    [string]$InputPath = ".\data\example.tsv",
    [string]$SchemaPath = ".\config\schema.json",
    [string]$SampleListPath = ".\data\genotype_ids.txt",
    [string]$ReportOut = ".\reports\example\report.md",
    [string]$SummaryOut = ".\reports\example\summary.json",
    [string]$DetailDir = ".\reports\example\issues"
)

$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest
$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$exitCode = 0

Push-Location $repoRoot
try {
    if (-not (Test-Path -LiteralPath $PythonExecutable) -and -not (Get-Command $PythonExecutable -ErrorAction SilentlyContinue)) {
        throw "Python executable not found: $PythonExecutable. Run .\scripts\setup.ps1 first or pass -PythonExecutable."
    }

    foreach ($path in @($InputPath, $SchemaPath, $SampleListPath)) {
        if (-not (Test-Path -LiteralPath $path)) {
            throw "Required example input was not found: $path"
        }
    }

    & $PythonExecutable ".\src\phenotype_qc.py" `
        --input $InputPath `
        --schema $SchemaPath `
        --sample-list $SampleListPath `
        --report-out $ReportOut `
        --summary-out $SummaryOut `
        --detail-dir $DetailDir

    $exitCode = $LASTEXITCODE
}
finally {
    Pop-Location
}

exit $exitCode
