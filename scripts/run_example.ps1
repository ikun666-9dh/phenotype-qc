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
        "--report-out",
        $ReportOut,
        "--summary-out",
        $SummaryOut,
        "--detail-dir",
        $DetailDir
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
