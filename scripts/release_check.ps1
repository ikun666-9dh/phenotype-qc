param(
    [string]$PythonExecutable = ".\.venv\Scripts\python.exe",
    [switch]$SkipTests
)

$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest
$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$inputPath = Join-Path $repoRoot "data"
$singleInputPath = Join-Path $repoRoot "data\example.tsv"
$schemaPath = Join-Path $repoRoot "config\schema.json"
$sampleListPath = Join-Path $repoRoot "data\genotype_ids.txt"
$singleOutputRoot = Join-Path $repoRoot "reports\release_check\single"
$singleReportOut = Join-Path $singleOutputRoot "report.md"
$singleSummaryOut = Join-Path $singleOutputRoot "summary.json"
$singleDetailDir = Join-Path $singleOutputRoot "issues"
$batchOutputRoot = Join-Path $repoRoot "reports\release_check\batch"
$batchReportOut = Join-Path $batchOutputRoot "report.md"
$batchSummaryOut = Join-Path $batchOutputRoot "summary.json"
$batchBatchSummaryOut = Join-Path $batchOutputRoot "batch_summary.tsv"
$batchDetailDir = Join-Path $batchOutputRoot "issues"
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

function Invoke-PhenotypeQcCommand {
    param(
        [pscustomobject]$PhenotypeQcCommand,
        [string[]]$Arguments,
        [int[]]$ExpectedExitCodes,
        [string]$FailureMessage,
        [switch]$PassthroughOutput
    )

    $commandName = $PhenotypeQcCommand.Command[0]
    $commandArgs = @()
    if ($PhenotypeQcCommand.Command.Count -gt 1) {
        $commandArgs += $PhenotypeQcCommand.Command[1..($PhenotypeQcCommand.Command.Count - 1)]
    }
    $commandArgs += $Arguments

    $hadPythonPath = Test-Path Env:PYTHONPATH
    $previousPythonPath = $env:PYTHONPATH

    try {
        if ($PhenotypeQcCommand.UseModuleFallback) {
            $srcPath = Join-Path $repoRoot "src"
            if ($hadPythonPath) {
                $env:PYTHONPATH = $srcPath + [IO.Path]::PathSeparator + $previousPythonPath
            }
            else {
                $env:PYTHONPATH = $srcPath
            }
        }

        $output = & $commandName @commandArgs
        if ($PassthroughOutput) {
            foreach ($line in @($output)) {
                if ($null -ne $line) {
                    Write-Host $line
                }
            }
        }
        $nativeExitCode = $LASTEXITCODE
    }
    finally {
        if ($PhenotypeQcCommand.UseModuleFallback) {
            if ($hadPythonPath) {
                $env:PYTHONPATH = $previousPythonPath
            }
            else {
                Remove-Item Env:PYTHONPATH -ErrorAction SilentlyContinue
            }
        }
    }

    if ($ExpectedExitCodes -notcontains $nativeExitCode) {
        throw "$FailureMessage Exit code: $nativeExitCode."
    }

    return [pscustomobject]@{
        ExitCode = $nativeExitCode
        Output   = @($output)
    }
}

function Invoke-CheckedScript {
    param(
        [string]$ScriptPath,
        [string[]]$Arguments,
        [int[]]$ExpectedExitCodes,
        [string]$FailureMessage
    )

    $scriptOutput = & $ScriptPath @Arguments
    $scriptExitCode = $LASTEXITCODE

    if ($ExpectedExitCodes -notcontains $scriptExitCode) {
        throw "$FailureMessage Exit code: $scriptExitCode."
    }

    return [pscustomobject]@{
        ExitCode = $scriptExitCode
        Output   = @($scriptOutput)
    }
}

function Assert-PathsExist {
    param(
        [string[]]$Paths
    )

    foreach ($path in $Paths) {
        if (-not (Test-Path -LiteralPath $path)) {
            throw "Expected release-check output was not found: $path"
        }
    }
}

Push-Location $repoRoot
try {
    foreach ($path in @($inputPath, $singleInputPath, $schemaPath, $sampleListPath)) {
        if (-not (Test-Path -LiteralPath $path)) {
            throw "Required release-check input was not found: $path"
        }
    }

    $resolvedPythonPath = Resolve-PythonCommandPath -PythonExecutable $PythonExecutable
    $phenotypeQcCommand = Resolve-PhenotypeQcCommand -ResolvedPythonPath $resolvedPythonPath
    $entryPointLabel = if ($phenotypeQcCommand.UseModuleFallback) {
        "$resolvedPythonPath -m phenotype_qc"
    }
    else {
        $phenotypeQcCommand.Command[0]
    }

    Write-Host "Using Python interpreter: $resolvedPythonPath"
    Write-Host "Using CLI entry point: $entryPointLabel"

    Write-Host "Checking CLI version..."
    $versionResult = Invoke-PhenotypeQcCommand -PhenotypeQcCommand $phenotypeQcCommand -Arguments @("--version") -ExpectedExitCodes @(0) -FailureMessage "Version check failed."
    $versionLines = @($versionResult.Output | Where-Object { -not [string]::IsNullOrWhiteSpace([string]$_) })
    if (-not $versionLines) {
        throw "Version check returned no version text."
    }

    $toolVersion = [string]$versionLines[-1]
    Write-Host "Detected tool version: $toolVersion"

    if (-not $SkipTests) {
        Write-Host "Running test suite..."
        & $resolvedPythonPath -m pytest -q .\tests
        if ($LASTEXITCODE -ne 0) {
            throw "Test suite failed. Exit code: $LASTEXITCODE."
        }
    }

    Write-Host "Running single-file demo..."
    $singleResult = Invoke-CheckedScript -ScriptPath (Join-Path $PSScriptRoot "run_example.ps1") -Arguments @(
        $resolvedPythonPath,
        $singleInputPath,
        $schemaPath,
        $sampleListPath,
        $singleReportOut,
        $singleSummaryOut,
        $singleDetailDir
    ) -ExpectedExitCodes @(0, 2) -FailureMessage "Single-file demo failed."
    $singleExitCode = $singleResult.ExitCode

    Write-Host "Running directory-mode batch demo..."
    $batchResult = Invoke-PhenotypeQcCommand -PhenotypeQcCommand $phenotypeQcCommand -Arguments @(
        "--input",
        $inputPath,
        "--schema",
        $schemaPath,
        "--sample-list",
        $sampleListPath,
        "--report-out",
        $batchReportOut,
        "--summary-out",
        $batchSummaryOut,
        "--detail-dir",
        $batchDetailDir
    ) -ExpectedExitCodes @(0, 2) -FailureMessage "Batch demo failed." -PassthroughOutput
    $batchExitCode = $batchResult.ExitCode

    Assert-PathsExist -Paths @(
        $singleReportOut,
        $singleSummaryOut,
        $batchReportOut,
        $batchSummaryOut,
        $batchBatchSummaryOut
    )

    Write-Host "Release check passed."
    Write-Host "Single-file demo exit code: $singleExitCode"
    Write-Host "Batch demo exit code: $batchExitCode"
    Write-Host "Single-file report: $singleReportOut"
    Write-Host "Single-file summary: $singleSummaryOut"
    Write-Host "Batch report: $batchReportOut"
    Write-Host "Batch summary: $batchSummaryOut"
    Write-Host "Batch batch summary: $batchBatchSummaryOut"
    $exitCode = 0
}
catch {
    Write-Error $_
    $exitCode = 1
}
finally {
    Pop-Location
}

exit $exitCode
