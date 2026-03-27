param(
    [int]$MemoryThresholdPct = 80,
    [int]$CriticalThresholdPct = 90,
    [int]$PollSeconds = 45,
    [switch]$Continuous,
    [int]$WatchSeconds = 0,
    [string]$KeepIdentifier,
    [switch]$AllowUnloadKeep,
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"

if ($MemoryThresholdPct -lt 1 -or $MemoryThresholdPct -gt 100) {
    throw "MemoryThresholdPct must be between 1 and 100"
}
if ($CriticalThresholdPct -lt 1 -or $CriticalThresholdPct -gt 100) {
    throw "CriticalThresholdPct must be between 1 and 100"
}
if ($CriticalThresholdPct -lt $MemoryThresholdPct) {
    throw "CriticalThresholdPct must be greater than or equal to MemoryThresholdPct"
}
if ($PollSeconds -lt 5) {
    throw "PollSeconds must be at least 5"
}

function Parse-JsonArray {
    param([string]$Raw)

    if (-not $Raw) {
        return @()
    }

    $parsed = $Raw | ConvertFrom-Json -ErrorAction Stop
    if ($parsed -is [System.Array]) {
        return $parsed
    }
    if ($null -eq $parsed) {
        return @()
    }
    return @($parsed)
}

function Get-MemoryPercent {
    $os = Get-CimInstance Win32_OperatingSystem
    $totalMemMb = if ($os.TotalVisibleMemorySize) { $os.TotalVisibleMemorySize / 1024 } else { 0 }
    $freeMemMb = if ($os.FreePhysicalMemory) { $os.FreePhysicalMemory / 1024 } else { 0 }
    if ($totalMemMb -le 0) {
        return 0
    }
    return [math]::Round((1 - ($freeMemMb / $totalMemMb)) * 100, 2)
}

function Resolve-KeepIdentifiers {
    param([string]$Explicit)

    $keep = New-Object System.Collections.Generic.HashSet[string]([System.StringComparer]::OrdinalIgnoreCase)

    if ($Explicit) {
        [void]$keep.Add($Explicit)
    }
    if ($env:OPENAI_MODEL) {
        [void]$keep.Add($env:OPENAI_MODEL)
    }
    $userOpenAiModel = [Environment]::GetEnvironmentVariable("OPENAI_MODEL", "User")
    if ($userOpenAiModel) {
        [void]$keep.Add($userOpenAiModel)
    }

    return $keep
}

function Is-BusyModel {
    param($Model)

    $status = [string]$Model.status
    if (-not $status) {
        return $false
    }
    return $status.ToUpperInvariant() -eq "BUSY"
}

function Invoke-GuardCycle {
    param(
        [string]$LmsPath,
        [System.Collections.Generic.HashSet[string]]$KeepSet
    )

    $memPct = Get-MemoryPercent
    $raw = & $LmsPath ps --json
    $loaded = Parse-JsonArray -Raw $raw

    if (-not $loaded -or $loaded.Count -eq 0) {
        Write-Host "[guard] memory ${memPct}% - no loaded models" -ForegroundColor DarkGray
        return
    }

    if ($memPct -lt $MemoryThresholdPct) {
        Write-Host "[guard] memory ${memPct}% below threshold ${MemoryThresholdPct}%" -ForegroundColor DarkGray
        return
    }

    $unloaded = 0
    foreach ($m in $loaded) {
        $identifier = [string]$m.identifier
        if (-not $identifier) {
            $identifier = [string]$m.id
        }
        if (-not $identifier) {
            continue
        }

        if (Is-BusyModel -Model $m) {
            continue
        }

        $isKeep = $KeepSet.Contains($identifier)
        if ($isKeep -and -not ($AllowUnloadKeep -and $memPct -ge $CriticalThresholdPct)) {
            continue
        }

        if ($isKeep -and $AllowUnloadKeep -and $memPct -ge $CriticalThresholdPct) {
            Write-Host "[guard] critical memory ${memPct}% unloading kept model: $identifier" -ForegroundColor Yellow
        } else {
            Write-Host "[guard] memory ${memPct}% unloading model: $identifier" -ForegroundColor Yellow
        }

        if (-not $DryRun) {
            & $LmsPath unload $identifier | Out-Null
            if ($LASTEXITCODE -ne 0) {
                Write-Host "[guard] unload failed for: $identifier" -ForegroundColor Yellow
                continue
            }
        }

        $unloaded += 1
    }

    if ($unloaded -eq 0) {
        Write-Host "[guard] memory ${memPct}% - nothing eligible to unload" -ForegroundColor DarkGray
    } else {
        Write-Host "[guard] unloaded $unloaded model(s) at memory ${memPct}%" -ForegroundColor Green
    }
}

$lms = Get-Command lms -ErrorAction SilentlyContinue
if (-not $lms) {
    throw "LM Studio CLI 'lms' not found in PATH"
}

$keepSet = Resolve-KeepIdentifiers -Explicit $KeepIdentifier

if (-not $Continuous) {
    Invoke-GuardCycle -LmsPath $lms.Source -KeepSet $keepSet
    exit 0
}

$modeText = if ($WatchSeconds -gt 0) { "$WatchSeconds seconds" } else { "continuous" }
Write-Host "LM memory guard: threshold=${MemoryThresholdPct}% critical=${CriticalThresholdPct}% poll=${PollSeconds}s mode=$modeText" -ForegroundColor Cyan
if ($DryRun) {
    Write-Host "dry-run: unload calls are skipped" -ForegroundColor Yellow
}

$until = if ($WatchSeconds -gt 0) { (Get-Date).AddSeconds($WatchSeconds) } else { $null }

while ($true) {
    if ($until -and (Get-Date) -ge $until) {
        break
    }

    Invoke-GuardCycle -LmsPath $lms.Source -KeepSet $keepSet
    Start-Sleep -Seconds $PollSeconds
}
