param(
    [string]$PythonExecutable = ".\.venv\Scripts\python.exe",
    [string]$InputPath = ".\data\example.tsv",
    [string]$SchemaPath = ".\config\schema.json",
    [string]$SampleListPath = ".\data\genotype_ids.txt",
    [string]$ReportsRoot = ".\reports",
    [string]$ReportOut = "",
    [string]$SummaryOut = "",
    [string]$DetailDir = ""
)

$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest
$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$resolvedReportsRoot = if ([IO.Path]::IsPathRooted($ReportsRoot)) {
    $ReportsRoot
}
else {
    Join-Path $repoRoot $ReportsRoot
}
$defaultOutputRoot = Join-Path $resolvedReportsRoot "example"
$resolvedReportOut = if ($ReportOut) { $ReportOut } else { Join-Path $defaultOutputRoot "report.md" }
$resolvedSummaryOut = if ($SummaryOut) { $SummaryOut } else { Join-Path $defaultOutputRoot "summary.json" }
$resolvedDetailDir = if ($DetailDir) { $DetailDir } else { Join-Path $defaultOutputRoot "issues" }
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

    foreach ($path in @($InputPath, $SchemaPath, $SampleListPath)) {
        if (-not (Test-Path -LiteralPath $path)) {
            throw "Required example input was not found: $path"
        }
    }

    $commandName = $phenotypeQcCommand.Command[0]
    $commandArgs = @()
    if ($phenotypeQcCommand.Command.Count -gt 1) {
        $commandArgs += $phenotypeQcCommand.Command[1..($phenotypeQcCommand.Command.Count - 1)]
    }
    $commandArgs += @(
        "--input",
        $InputPath,
        "--schema",
        $SchemaPath,
        "--sample-list",
        $SampleListPath,
        "--reports-root",
        $resolvedReportsRoot,
        "--report-out",
        $resolvedReportOut,
        "--summary-out",
        $resolvedSummaryOut,
        "--detail-dir",
        $resolvedDetailDir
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
}
finally {
    Pop-Location
}

exit $exitCode
