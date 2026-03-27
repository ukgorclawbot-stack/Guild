param(
    [ValidateSet("lean", "balanced", "quality")]
    [string]$Profile = "lean",
    [string]$Model,
    [string]$Identifier,
    [int]$Port = 1234,
    [switch]$StartServer,
    [switch]$UnloadOthers,
    [switch]$SetEnv,
    [switch]$Persist,
    [switch]$PreferCode,
    [string]$GpuOffload,
    [int]$ContextLength,
    [int]$Parallel,
    [int]$TtlSeconds = -1,
    [double]$MaxModelGiB,
    [int]$FailedTargetSuppressHours = 24,
    [int]$FailedTargetRetentionDays = 14,
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"

function Get-ProfileDefaults {
    param([string]$Name)

    switch ($Name) {
        "lean" {
            return @{
                GpuOffload = "max"
                ContextLength = 4096
                Parallel = 1
                TtlSeconds = 900
                MaxModelGiB = 8.0
            }
        }
        "balanced" {
            return @{
                GpuOffload = "max"
                ContextLength = 8192
                Parallel = 2
                TtlSeconds = 1800
                MaxModelGiB = 16.0
            }
        }
        "quality" {
            return @{
                GpuOffload = "max"
                ContextLength = 16384
                Parallel = 2
                TtlSeconds = 0
                MaxModelGiB = 64.0
            }
        }
    }
}

function Resolve-Number {
    param(
        [double]$Value,
        [double]$Fallback
    )

    if ($Value -gt 0) {
        return $Value
    }

    return $Fallback
}

function Resolve-Integer {
    param(
        [int]$Value,
        [int]$Fallback,
        [switch]$AllowZero
    )

    if ($AllowZero) {
        if ($Value -ge 0) {
            return $Value
        }
        return $Fallback
    }

    if ($Value -gt 0) {
        return $Value
    }

    return $Fallback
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

function Select-Model {
    param(
        [array]$Models,
        [string]$ModelHint,
        [double]$MaxGiB,
        [switch]$PreferCodeTasks
    )

    if (-not $Models -or $Models.Count -eq 0) {
        return $null
    }

    if ($ModelHint) {
        foreach ($m in $Models) {
            $keys = @($m.modelKey, $m.path, $m.selectedVariant, $m.displayName)
            foreach ($key in $keys) {
                if (-not $key) {
                    continue
                }
                if ($key -eq $ModelHint -or $key.ToLower().Contains($ModelHint.ToLower())) {
                    return $m
                }
            }
        }
    }

    $maxBytes = [int64]($MaxGiB * 1GB)
    $withinLimit = @($Models | Where-Object { $_.sizeBytes -and [int64]$_.sizeBytes -le $maxBytes })
    $candidates = if ($withinLimit.Count -gt 0) { $withinLimit } else { $Models }

    $scored = foreach ($m in $candidates) {
        $score = 0
        $key = [string]$m.modelKey

        if ($m.trainedForToolUse -eq $true) {
            $score += 100
        }
        if ($PreferCodeTasks -and $key -match "coder|code|devstral") {
            $score += 40
        }
        if ($PreferCodeTasks -and $key -notmatch "coder|code|devstral" -and $m.sizeBytes -and [int64]$m.sizeBytes -lt [int64](3GB)) {
            $score -= 25
        }
        if ($m.vision -eq $false) {
            $score += 10
        }

        [pscustomobject]@{
            Score = $score
            Model = $m
            SizeBytes = if ($m.sizeBytes) { [int64]$m.sizeBytes } else { [int64]::MaxValue }
        }
    }

    $winner = $scored |
        Sort-Object -Property @{Expression = "Score"; Descending = $true }, @{Expression = "SizeBytes"; Descending = $false } |
        Select-Object -First 1

    return $winner.Model
}

function Save-EnvVar {
    param(
        [string]$Name,
        [string]$Value,
        [switch]$PersistUser
    )

    Set-Item -Path "Env:$Name" -Value $Value
    if ($PersistUser) {
        [Environment]::SetEnvironmentVariable($Name, $Value, "User")
    }
}

function Load-JsonObject {
    param([string]$Path)

    if (-not (Test-Path $Path)) {
        return $null
    }

    try {
        return Get-Content $Path -Raw | ConvertFrom-Json -ErrorAction Stop
    } catch {
        return $null
    }
}

function Save-JsonObject {
    param(
        [string]$Path,
        [object]$Data
    )

    $dir = Split-Path -Parent $Path
    if ($dir) {
        New-Item -ItemType Directory -Path $dir -Force | Out-Null
    }

    $json = $Data | ConvertTo-Json -Depth 8
    Set-Content -Path $Path -Value $json -Encoding utf8
}

function Get-FailedTargetEntry {
    param(
        [object]$Cache,
        [string]$ModelKey,
        [string]$Target
    )

    if (-not $Cache -or -not $Cache.models -or -not $ModelKey -or -not $Target) {
        return $null
    }

    $modelNode = $Cache.models.PSObject.Properties[$ModelKey]
    if (-not $modelNode) {
        return $null
    }

    return $modelNode.Value.PSObject.Properties[$Target].Value
}

function Set-FailedTargetEntry {
    param(
        [object]$Cache,
        [string]$ModelKey,
        [string]$Target,
        [bool]$Succeeded
    )

    if (-not $Cache.models) {
        $Cache | Add-Member -MemberType NoteProperty -Name "models" -Value ([pscustomobject]@{})
    }

    $modelNode = $Cache.models.PSObject.Properties[$ModelKey]
    if (-not $modelNode) {
        $Cache.models | Add-Member -MemberType NoteProperty -Name $ModelKey -Value ([pscustomobject]@{})
        $modelNode = $Cache.models.PSObject.Properties[$ModelKey]
    }

    if ($Succeeded) {
        $existing = $modelNode.Value.PSObject.Properties[$Target]
        if ($existing) {
            $modelNode.Value.PSObject.Properties.Remove($Target)
        }
        return
    }

    $existingEntry = $modelNode.Value.PSObject.Properties[$Target].Value
    $count = 1
    if ($existingEntry -and $existingEntry.failures) {
        $count = [int]$existingEntry.failures + 1
    }

    $newEntry = [pscustomobject]@{
        target = $Target
        failures = $count
        last_failure = (Get-Date).ToString("s")
    }

    if ($modelNode.Value.PSObject.Properties[$Target]) {
        $modelNode.Value.PSObject.Properties.Remove($Target)
    }
    $modelNode.Value | Add-Member -MemberType NoteProperty -Name $Target -Value $newEntry
}

function Should-SuppressFailedTarget {
    param(
        [object]$Entry,
        [int]$SuppressHours
    )

    if (-not $Entry -or -not $Entry.failures) {
        return $false
    }

    $requiredFailures = 2
    if ($Entry.target -and [string]$Entry.target -match "@") {
        $requiredFailures = 1
    }

    if ([int]$Entry.failures -lt $requiredFailures) {
        return $false
    }

    if (-not $Entry.last_failure) {
        return $false
    }

    $last = [datetime]::MinValue
    if (-not [datetime]::TryParse([string]$Entry.last_failure, [ref]$last)) {
        return $false
    }

    $age = ((Get-Date) - $last).TotalHours
    return $age -lt $SuppressHours
}

function Prune-FailedTargetCache {
    param(
        [object]$Cache,
        [int]$RetentionDays
    )

    if (-not $Cache -or -not $Cache.models) {
        return
    }

    $cutoff = (Get-Date).AddDays(-$RetentionDays)
    $modelNames = @($Cache.models.PSObject.Properties | ForEach-Object { $_.Name })
    foreach ($modelName in $modelNames) {
        $modelNode = $Cache.models.PSObject.Properties[$modelName].Value
        if (-not $modelNode) {
            $Cache.models.PSObject.Properties.Remove($modelName)
            continue
        }

        $targetNames = @($modelNode.PSObject.Properties | ForEach-Object { $_.Name })
        foreach ($targetName in $targetNames) {
            $entry = $modelNode.PSObject.Properties[$targetName].Value
            if (-not $entry -or -not $entry.last_failure) {
                continue
            }

            $last = [datetime]::MinValue
            if ([datetime]::TryParse([string]$entry.last_failure, [ref]$last)) {
                if ($last -lt $cutoff) {
                    $modelNode.PSObject.Properties.Remove($targetName)
                }
            }
        }

        if ($modelNode.PSObject.Properties.Count -eq 0) {
            $Cache.models.PSObject.Properties.Remove($modelName)
        }
    }
}

$defaults = Get-ProfileDefaults -Name $Profile

if (-not $GpuOffload) {
    $GpuOffload = $defaults.GpuOffload
}
$ContextLength = Resolve-Integer -Value $ContextLength -Fallback $defaults.ContextLength
$Parallel = Resolve-Integer -Value $Parallel -Fallback $defaults.Parallel
$TtlSeconds = Resolve-Integer -Value $TtlSeconds -Fallback $defaults.TtlSeconds -AllowZero
$MaxModelGiB = Resolve-Number -Value $MaxModelGiB -Fallback $defaults.MaxModelGiB

$lms = Get-Command lms -ErrorAction SilentlyContinue
if (-not $lms) {
    if ($DryRun) {
        if (-not $Identifier) {
            if ($Model) {
                $Identifier = "aas-local-" + ($Model -replace "[^a-zA-Z0-9]+", "-").Trim("-").ToLower()
            }
            if (-not $Identifier) {
                $Identifier = "aas-local-dry-run"
            }
        }

        $previewModel = if ($Model) { $Model } else { "unresolved (lms missing)" }
        Write-Host "Profile: $Profile" -ForegroundColor Cyan
        Write-Host "Selected model: $previewModel (dry-run preview)" -ForegroundColor Cyan
        Write-Host "Load options: gpu=$GpuOffload context=$ContextLength parallel=$Parallel ttl=$TtlSeconds identifier=$Identifier" -ForegroundColor DarkGray
        Write-Host "Dry-run: LM Studio CLI 'lms' not found; skipping model discovery/load/unload/status." -ForegroundColor Yellow
        if ($SetEnv) {
            Write-Host "Dry-run: environment update skipped" -ForegroundColor DarkGray
        }
        exit 0
    }

    throw "LM Studio CLI 'lms' not found in PATH"
}

if ($StartServer -and -not $DryRun) {
    Write-Host "Starting LM Studio server on port $Port..." -ForegroundColor Cyan
    & $lms.Source server start --port $Port | Out-Null
}

$lsRaw = & $lms.Source ls --llm --json
$models = Parse-JsonArray -Raw $lsRaw
if (-not $models -or $models.Count -eq 0) {
    throw "No local LLM models found in LM Studio"
}

$selected = Select-Model -Models $models -ModelHint $Model -MaxGiB $MaxModelGiB -PreferCodeTasks:$PreferCode
if (-not $selected) {
    throw "Could not resolve a model to load"
}

$selectedVariant = if ($selected.selectedVariant) { [string]$selected.selectedVariant } else { [string]$selected.path }
$selectedKey = [string]$selected.modelKey
$selectedSizeGiB = if ($selected.sizeBytes) { [math]::Round(([double]$selected.sizeBytes / 1GB), 2) } else { 0 }

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$projectRoot = Split-Path -Parent $scriptDir
$failedTargetCachePath = Join-Path $projectRoot "artifacts\lmstudio_load_target_failures.json"
$failedTargetCache = Load-JsonObject -Path $failedTargetCachePath
if (-not $failedTargetCache) {
    $failedTargetCache = [pscustomobject]@{ models = [pscustomobject]@{} }
}

Prune-FailedTargetCache -Cache $failedTargetCache -RetentionDays $FailedTargetRetentionDays

if (-not $Identifier) {
    $Identifier = "aas-local-" + ($selectedKey -replace "[^a-zA-Z0-9]+", "-").Trim("-").ToLower()
}

Write-Host "Profile: $Profile" -ForegroundColor Cyan
Write-Host "Selected model: $selectedKey ($selectedSizeGiB GiB)" -ForegroundColor Cyan
Write-Host "Load options: gpu=$GpuOffload context=$ContextLength parallel=$Parallel ttl=$TtlSeconds identifier=$Identifier" -ForegroundColor DarkGray

if (-not $DryRun) {
    $baseLoadArgs = @(
        "--gpu", $GpuOffload,
        "--context-length", "$ContextLength",
        "--parallel", "$Parallel",
        "--identifier", $Identifier,
        "-y"
    )

    if ($TtlSeconds -gt 0) {
        $baseLoadArgs += @("--ttl", "$TtlSeconds")
    }

    $loadTargets = @()
    foreach ($target in @($selectedVariant, $selectedKey, [string]$selected.path)) {
        if (-not $target) {
            continue
        }
        if ($loadTargets -contains $target) {
            continue
        }

        $cacheEntry = Get-FailedTargetEntry -Cache $failedTargetCache -ModelKey $selectedKey -Target $target
        $shouldSuppress = Should-SuppressFailedTarget -Entry $cacheEntry -SuppressHours $FailedTargetSuppressHours
        if ($shouldSuppress) {
            Write-Host "Skipping known failing load target: $target" -ForegroundColor DarkGray
            continue
        }

        $loadTargets += $target
    }

    $loaded = $false

    $loadedBeforeRaw = & $lms.Source ps --json
    $loadedBefore = Parse-JsonArray -Raw $loadedBeforeRaw
    $existingIdentifier = $loadedBefore | Where-Object {
        ($_.identifier -and $_.identifier -eq $Identifier) -or ($_.id -and $_.id -eq $Identifier)
    } | Select-Object -First 1

    if ($existingIdentifier) {
        $existingKey = [string]$existingIdentifier.modelKey
        if ($existingKey -and $existingKey -eq $selectedKey) {
            Write-Host "Identifier already loaded for selected model; reusing existing session." -ForegroundColor DarkGray
            $loaded = $true
        } else {
            Write-Host "Identifier $Identifier already loaded for different model; unloading it first." -ForegroundColor Yellow
            & $lms.Source unload $Identifier | Out-Null
        }
    }

    foreach ($target in $loadTargets) {
        if ($loaded) {
            break
        }
        Write-Host "Attempting load target: $target" -ForegroundColor DarkGray
        $loadArgs = @("load", $target) + $baseLoadArgs
        & $lms.Source @loadArgs
        if ($LASTEXITCODE -eq 0) {
            $loaded = $true
            Set-FailedTargetEntry -Cache $failedTargetCache -ModelKey $selectedKey -Target $target -Succeeded $true
            break
        } else {
            Set-FailedTargetEntry -Cache $failedTargetCache -ModelKey $selectedKey -Target $target -Succeeded $false
        }
    }

    if (-not $loaded) {
        throw "Failed to load model via LM Studio CLI for targets: $($loadTargets -join ', ')"
    }

    Save-JsonObject -Path $failedTargetCachePath -Data $failedTargetCache
}

if ($UnloadOthers) {
    $loadedRaw = & $lms.Source ps --json
    $loaded = Parse-JsonArray -Raw $loadedRaw
    foreach ($entry in $loaded) {
        $loadedId = $entry.identifier
        if (-not $loadedId) {
            $loadedId = $entry.id
        }
        if (-not $loadedId) {
            continue
        }
        if ($loadedId -eq $Identifier) {
            continue
        }

        Write-Host "Unloading model: $loadedId" -ForegroundColor Yellow
        if (-not $DryRun) {
            & $lms.Source unload $loadedId | Out-Null
        }
    }
}

if ($SetEnv -and -not $DryRun) {
    $baseUrl = "http://localhost:$Port/v1"
    Save-EnvVar -Name "LM_STUDIO_URL" -Value "http://localhost:$Port" -PersistUser:$Persist
    Save-EnvVar -Name "OPENAI_BASE_URL" -Value $baseUrl -PersistUser:$Persist
    Save-EnvVar -Name "OPENAI_MODEL" -Value $Identifier -PersistUser:$Persist
    Save-EnvVar -Name "LM_STUDIO_DEFAULT_MODEL" -Value $selectedKey -PersistUser:$Persist

    if (-not $env:OPENAI_API_KEY) {
        Save-EnvVar -Name "OPENAI_API_KEY" -Value "lm-studio" -PersistUser:$Persist
    }

    Write-Host "Environment updated for local routing" -ForegroundColor Green
} elseif ($SetEnv -and $DryRun) {
    Write-Host "Dry-run: environment update skipped" -ForegroundColor DarkGray
}

$loadedFinalRaw = & $lms.Source ps --json
$loadedFinal = Parse-JsonArray -Raw $loadedFinalRaw

if (-not $loadedFinal -or $loadedFinal.Count -eq 0) {
    Write-Host "No models are currently loaded." -ForegroundColor Yellow
} else {
    Write-Host "Loaded models:" -ForegroundColor Green
    $loadedFinal |
        Select-Object identifier, modelKey, path, ttl, contextLength, gpuOffload |
        Format-Table -AutoSize
}
