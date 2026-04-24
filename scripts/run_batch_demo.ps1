param(
    [string]$PythonExecutable = ".\.venv\Scripts\python.exe",
    [string]$ReportsRoot = ".\reports"
)

$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest
$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$inputPath = Join-Path $repoRoot "data"
$schemaPath = Join-Path $repoRoot "config\schema.json"
$sampleListPath = Join-Path $repoRoot "data\genotype_ids.txt"
$resolvedReportsRoot = if ([IO.Path]::IsPathRooted($ReportsRoot)) {
    $ReportsRoot
}
else {
    Join-Path $repoRoot $ReportsRoot
}
$outputRoot = Join-Path $resolvedReportsRoot "batch_demo"
$reportOut = Join-Path $outputRoot "batch_report.md"
$summaryOut = Join-Path $outputRoot "batch_summary.json"
$columnSummaryOut = Join-Path $outputRoot "batch_summary_columns.tsv"
$batchSummaryOut = Join-Path $outputRoot "batch_summary.tsv"
$detailDir = Join-Path $outputRoot "issues"
$exitCode = 0

function Resolve-PythonCommandPath {
    param(
        [string]$PythonExecutable
    )

    if (Test-Path -LiteralPath $PythonExecutable) {
        return (Resolve-Path $PythonExecutable).Path
    }

    $pythonCommand = Get-Command $PythonExecutable -ErrorAction SilentlyContinue
    if ($pythonCommand -and $pythonCommand.Source) {
        return $pythonCommand.Source
    }

    throw "Python executable not found: $PythonExecutable. Run .\scripts\setup.ps1 first or pass -PythonExecutable."
}

function Resolve-PhenotypeQcCommand {
    param(
        [string]$ResolvedPythonPath
    )

    $pythonDir = Split-Path $ResolvedPythonPath -Parent
    foreach ($candidateName in @("phenotype-qc.exe", "phenotype-qc.cmd")) {
        $candidatePath = Join-Path $pythonDir $candidateName
        if (Test-Path -LiteralPath $candidatePath) {
            return [pscustomobject]@{
                Command           = @($candidatePath)
                UseModuleFallback = $false
            }
        }
    }

    return [pscustomobject]@{
        Command           = @($ResolvedPythonPath, "-m", "phenotype_qc")
        UseModuleFallback = $true
    }
}

Push-Location $repoRoot
try {
    $resolvedPythonPath = Resolve-PythonCommandPath -PythonExecutable $PythonExecutable
    $phenotypeQcCommand = Resolve-PhenotypeQcCommand -ResolvedPythonPath $resolvedPythonPath

    foreach ($path in @($inputPath, $schemaPath, $sampleListPath)) {
        if (-not (Test-Path -LiteralPath $path)) {
            throw "Required batch demo input was not found: $path"
        }
    }

    $commandName = $phenotypeQcCommand.Command[0]
    $commandArgs = @()
    if ($phenotypeQcCommand.Command.Count -gt 1) {
        $commandArgs += $phenotypeQcCommand.Command[1..($phenotypeQcCommand.Command.Count - 1)]
    }
    $commandArgs += @(
        "--input",
        $inputPath,
        "--schema",
        $schemaPath,
        "--sample-list",
        $sampleListPath,
        "--reports-root",
        $resolvedReportsRoot,
        "--report-out",
        $reportOut,
        "--summary-out",
        $summaryOut,
        "--detail-dir",
        $detailDir
    )

    $hadPythonPath = Test-Path Env:PYTHONPATH
    $previousPythonPath = $env:PYTHONPATH

    try {
        if ($phenotypeQcCommand.UseModuleFallback) {
            $srcPath = Join-Path $repoRoot "src"
            if ($hadPythonPath) {
                $env:PYTHONPATH = $srcPath + [IO.Path]::PathSeparator + $previousPythonPath
            }
            else {
                $env:PYTHONPATH = $srcPath
            }
        }

        & $commandName @commandArgs
        $exitCode = $LASTEXITCODE
    }
    finally {
        if ($phenotypeQcCommand.UseModuleFallback) {
            if ($hadPythonPath) {
                $env:PYTHONPATH = $previousPythonPath
            }
            else {
                Remove-Item Env:PYTHONPATH -ErrorAction SilentlyContinue
            }
        }
    }

    if ($exitCode -ne 1) {
        Write-Host "Batch demo report: $reportOut"
        Write-Host "Batch demo summary: $summaryOut"
        Write-Host "Batch demo column summary: $columnSummaryOut"
        Write-Host "Batch demo batch summary: $batchSummaryOut"
        Write-Host "Batch demo detail directory: $detailDir"
    }
}
finally {
    Pop-Location
}

exit $exitCode
