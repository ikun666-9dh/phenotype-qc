param(
    [string]$PythonExecutable,
    [string]$VenvPath = ".\.venv"
)

$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest
$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path

function Invoke-Python {
    param(
        [string[]]$Command,
        [string[]]$Arguments
    )

    $commandName = $Command[0]
    $commandArgs = @()
    if ($Command.Count -gt 1) {
        $commandArgs += $Command[1..($Command.Count - 1)]
    }
    $commandArgs += $Arguments

    & $commandName @commandArgs
}

function Invoke-CheckedCommand {
    param(
        [string[]]$Command,
        [string[]]$Arguments,
        [string]$FailureMessage
    )

    Invoke-Python -Command $Command -Arguments $Arguments
    if ($LASTEXITCODE -ne 0) {
        throw $FailureMessage
    }
}

function Get-PythonVersion {
    param(
        [string[]]$Command
    )

    try {
        $version = Invoke-Python -Command $Command -Arguments @(
            "-c",
            "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}')"
        ) 2>$null
        if ($LASTEXITCODE -ne 0) {
            return $null
        }

        $versionText = [string]$version
        if ([string]::IsNullOrWhiteSpace($versionText)) {
            return $null
        }

        return $versionText.Trim()
    }
    catch {
        return $null
    }
}

function Resolve-BootstrapPython {
    param(
        [string]$PythonExecutable
    )

    if ($PythonExecutable) {
        $pythonVersion = Get-PythonVersion -Command @($PythonExecutable)
        if ([string]::IsNullOrWhiteSpace($pythonVersion)) {
            throw "The provided Python executable could not be used: $PythonExecutable"
        }

        return [pscustomobject]@{
            Command      = @($PythonExecutable)
            Label        = $PythonExecutable
            Version      = $pythonVersion
            Preference   = "explicit executable"
        }
    }

    $candidates = @()
    if (Get-Command py -ErrorAction SilentlyContinue) {
        $candidates += [pscustomobject]@{
            Command    = @("py", "-3.11")
            Label      = "py -3.11"
            Preference = "preferred Python 3.11"
        }
        $candidates += [pscustomobject]@{
            Command    = @("py", "-3.12")
            Label      = "py -3.12"
            Preference = "fallback Python 3.12"
        }
        $candidates += [pscustomobject]@{
            Command    = @("py")
            Label      = "py"
            Preference = "default Python launcher target"
        }
    }
    elseif (Get-Command python -ErrorAction SilentlyContinue) {
        $candidates += [pscustomobject]@{
            Command    = @("python")
            Label      = "python"
            Preference = "python command fallback"
        }
    }

    foreach ($candidate in $candidates) {
        $pythonVersion = Get-PythonVersion -Command $candidate.Command
        if (-not [string]::IsNullOrWhiteSpace($pythonVersion)) {
            return [pscustomobject]@{
                Command    = $candidate.Command
                Label      = $candidate.Label
                Preference = $candidate.Preference
                Version    = $pythonVersion
            }
        }
    }

    if (Get-Command py -ErrorAction SilentlyContinue) {
        throw "No suitable Python runtime found. Tried: py -3.11, py -3.12, and py."
    }

    throw "No Python interpreter was found. Install Python 3.11 or 3.12, or pass -PythonExecutable."
}

$bootstrapPythonInfo = Resolve-BootstrapPython -PythonExecutable $PythonExecutable
$bootstrapPython = $bootstrapPythonInfo.Command
$pythonVersion = $bootstrapPythonInfo.Version

Write-Host "Selected Python interpreter: $($bootstrapPythonInfo.Label) [$($bootstrapPythonInfo.Preference)]"
Write-Host "Detected Python version: $pythonVersion"

if ($pythonVersion -notmatch "^3\.(11|12)\.") {
    Write-Warning "Python 3.11 is preferred for reproducible local setup, with 3.12 as the next fallback. Continuing with $pythonVersion."
}

Push-Location $repoRoot
try {
    if (-not (Test-Path -LiteralPath $VenvPath)) {
        Invoke-CheckedCommand -Command $bootstrapPython -Arguments @("-m", "venv", $VenvPath) -FailureMessage "Failed to create the virtual environment at $VenvPath."
    }

    $venvPython = Join-Path $VenvPath "Scripts\python.exe"
    if (-not (Test-Path -LiteralPath $venvPython)) {
        throw "Virtual environment Python was not created at $venvPython."
    }

    Invoke-CheckedCommand -Command @($venvPython) -Arguments @("-m", "pip", "install", "--upgrade", "pip") -FailureMessage "Failed to upgrade pip in $VenvPath."
    Invoke-CheckedCommand -Command @($venvPython) -Arguments @("-m", "pip", "install", "-r", ".\requirements-dev.txt") -FailureMessage "Failed to install dependencies from .\requirements-dev.txt."
    Invoke-CheckedCommand -Command @($venvPython) -Arguments @("-m", "pip", "install", "--no-build-isolation", "-e", ".") -FailureMessage "Failed to install phenotype_qc in editable mode."

    Write-Host "Setup complete."
    Write-Host "Activate with: $(Join-Path $VenvPath 'Scripts\Activate.ps1')"
    Write-Host "Run with: python -m phenotype_qc or phenotype-qc"
}
finally {
    Pop-Location
}
