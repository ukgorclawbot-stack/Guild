param(
    [int]$KeepLatest = 40,
    [int]$MaxAgeDays = 14,
    [int]$InvalidGraceMinutes = 30,
    [switch]$DryRun,
    [switch]$Quiet
)

$ErrorActionPreference = "Stop"

if ($KeepLatest -lt 1) {
    $KeepLatest = 1
}
if ($MaxAgeDays -lt 0) {
    $MaxAgeDays = 0
}
if ($InvalidGraceMinutes -lt 0) {
    $InvalidGraceMinutes = 0
}

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$projectRoot = Split-Path -Parent $scriptDir
$diagnosticsDir = Join-Path $projectRoot "artifacts\diagnostics"
$pattern = "agentic_resource_snapshot_*.json"

function Test-SnapshotValidity {
    param(
        [string]$Path,
        [long]$Length
    )

    if ($Length -le 2) {
        return [pscustomobject]@{
            is_valid = $false
            reason = "empty"
        }
    }

    try {
        $raw = Get-Content -LiteralPath $Path -Raw -ErrorAction Stop
    } catch {
        return [pscustomobject]@{
            is_valid = $false
            reason = "read_error"
        }
    }

    if ([string]::IsNullOrWhiteSpace($raw)) {
        return [pscustomobject]@{
            is_valid = $false
            reason = "blank"
        }
    }

    try {
        $parsed = $raw | ConvertFrom-Json -ErrorAction Stop
    } catch {
        return [pscustomobject]@{
            is_valid = $false
            reason = "invalid_json"
        }
    }

    if (-not $parsed -or -not $parsed.system -or -not $parsed.top_memory_processes) {
        return [pscustomobject]@{
            is_valid = $false
            reason = "missing_required_fields"
        }
    }

    return [pscustomobject]@{
        is_valid = $true
        reason = "ok"
    }
}

if (-not (Test-Path -LiteralPath $diagnosticsDir)) {
    if (-not $Quiet) {
        Write-Host "No diagnostics directory found at $diagnosticsDir" -ForegroundColor Gray
    }
    exit 0
}

$files = Get-ChildItem -LiteralPath $diagnosticsDir -Filter $pattern -File -ErrorAction SilentlyContinue |
    Sort-Object LastWriteTime -Descending

if (-not $files -or $files.Count -eq 0) {
    if (-not $Quiet) {
        Write-Host "No snapshot artifacts found in $diagnosticsDir" -ForegroundColor Gray
    }
    exit 0
}

$now = Get-Date
$validSeen = 0
$validCount = 0
$invalidCount = 0
$removedCount = 0
$keptCount = 0
$removeReasons = [ordered]@{
    invalid = 0
    keep_latest = 0
    max_age = 0
}

foreach ($file in $files) {
    $age = $now - $file.LastWriteTime
    $ageMinutes = [double]$age.TotalMinutes
    $ageDays = [double]$age.TotalDays
    $validity = Test-SnapshotValidity -Path $file.FullName -Length $file.Length

    $remove = $false
    $removeReason = ""

    if ([bool]$validity.is_valid) {
        $validCount++
        $validSeen++

        if ($ageDays -ge $MaxAgeDays) {
            $remove = $true
            $removeReason = "max_age"
        } elseif ($validSeen -gt $KeepLatest) {
            $remove = $true
            $removeReason = "keep_latest"
        }
    } else {
        $invalidCount++
        if ($ageMinutes -ge $InvalidGraceMinutes) {
            $remove = $true
            $removeReason = "invalid"
        }
    }

    if (-not $remove) {
        $keptCount++
        continue
    }

    if ($DryRun) {
        $removedCount++
        $removeReasons[$removeReason]++
        if (-not $Quiet) {
            Write-Host "[dry-run] remove $($file.Name) reason=$removeReason detail=$($validity.reason)" -ForegroundColor DarkGray
        }
        continue
    }

    try {
        Remove-Item -LiteralPath $file.FullName -Force -ErrorAction Stop
        $removedCount++
        $removeReasons[$removeReason]++
        if (-not $Quiet) {
            Write-Host "removed $($file.Name) reason=$removeReason detail=$($validity.reason)" -ForegroundColor DarkGray
        }
    } catch {
        $keptCount++
        if (-not $Quiet) {
            Write-Host "failed to remove $($file.Name): $($_.Exception.Message)" -ForegroundColor Yellow
        }
    }
}

if (-not $Quiet) {
    $mode = if ($DryRun) { "dry-run" } else { "apply" }
    Write-Host "Snapshot cleanup ($mode): total=$($files.Count) valid=$validCount invalid=$invalidCount removed=$removedCount kept=$keptCount keep_latest=$KeepLatest max_age_days=$MaxAgeDays invalid_grace_minutes=$InvalidGraceMinutes" -ForegroundColor Cyan
    Write-Host "Removal reason counts: invalid=$($removeReasons.invalid) keep_latest=$($removeReasons.keep_latest) max_age=$($removeReasons.max_age)" -ForegroundColor Gray
}
