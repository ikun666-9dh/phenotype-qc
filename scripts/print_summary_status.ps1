param(
    [Parameter(Mandatory = $true)]
    [string]$SummaryPath
)

$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest

function Assert-HasProperty {
    param(
        [psobject]$Object,
        [string]$Name,
        [string]$PathLabel
    )

    if (-not $Object.PSObject.Properties.Match($Name).Count) {
        throw "Summary JSON is missing expected field '$Name': $PathLabel"
    }
}

try {
    if (-not (Test-Path -LiteralPath $SummaryPath)) {
        throw "Summary JSON not found: $SummaryPath"
    }

    $resolvedSummaryPath = (Resolve-Path -LiteralPath $SummaryPath).Path

    try {
        $summary = Get-Content -LiteralPath $resolvedSummaryPath -Raw | ConvertFrom-Json
    }
    catch {
        throw "Summary JSON is not valid JSON: $resolvedSummaryPath"
    }

    foreach ($field in @(
        "tool_version",
        "summary_schema_version",
        "status",
        "has_qc_issues",
        "files_processed",
        "files_clean",
        "files_with_qc_issues"
    )) {
        Assert-HasProperty -Object $summary -Name $field -PathLabel $resolvedSummaryPath
    }

    Write-Host "Summary: $resolvedSummaryPath"
    Write-Host "Tool version: $($summary.tool_version)"
    Write-Host "Summary schema version: $($summary.summary_schema_version)"
    Write-Host "Status: $($summary.status)"
    Write-Host "Has QC issues: $($summary.has_qc_issues)"
    Write-Host "Files processed: $($summary.files_processed)"
    Write-Host "Files clean: $($summary.files_clean)"
    Write-Host "Files with QC issues: $($summary.files_with_qc_issues)"
    exit 0
}
catch {
    Write-Error $_
    exit 1
}
