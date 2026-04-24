param(
    [string]$PythonExecutable = ".\.venv\Scripts\python.exe"
)

$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest
$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$pytestExitCode = 0

Push-Location $repoRoot
try {
    if (-not (Test-Path -LiteralPath $PythonExecutable) -and -not (Get-Command $PythonExecutable -ErrorAction SilentlyContinue)) {
        throw "Python executable not found: $PythonExecutable. Run .\scripts\setup.ps1 first or pass -PythonExecutable."
    }

    $repoTemp = Join-Path ".\.tmp_runtime" ("pytest-temp-" + [Guid]::NewGuid().ToString("N"))

    New-Item -ItemType Directory -Force -Path $repoTemp | Out-Null

    $env:TEMP = (Resolve-Path $repoTemp).Path
    $env:TMP = $env:TEMP

    & $PythonExecutable -m pytest -q .\tests
    $pytestExitCode = $LASTEXITCODE
}
finally {
    Pop-Location
}

exit $pytestExitCode
