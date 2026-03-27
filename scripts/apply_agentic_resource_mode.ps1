param(
    [ValidateSet("lean", "balanced", "quality")]
    [string]$Profile = "lean",
    [switch]$StartServer,
    [switch]$Persist,
    [switch]$NoUnloadOthers,
    [switch]$NoRgGovernor,
    [int]$RgMaxCores = 2,
    [int]$RgPollMs = 250,
    [ValidateSet("Idle", "BelowNormal", "Normal")]
    [string]$RgPriority = "BelowNormal",
    [int]$RgWatchSeconds = 0,
    [int]$CpuThreshold = 80,
    [int]$MemoryThreshold = 88,
    [int]$GpuUtilThreshold = 85,
    [int]$GpuMemoryThreshold = 90,
    [bool]$CpuSoft = $true,
    [int]$CpuSoftGpuUtilMax = 55,
    [int]$CpuSoftGpuMemoryMax = 70,
    [string]$FallbackModel,
    [bool]$PreferLocal = $true,
    [switch]$SkipGpuCheck,
    [switch]$Status,
    [switch]$StopRgGovernor,
    [switch]$StopLmMemoryGuard,
    [switch]$StopBackgroundGuards,
    [switch]$NoLocalModelLoad,
    [switch]$NoLmMemoryGuard,
    [int]$LmMemoryGuardThreshold = 80,
    [int]$LmMemoryGuardCriticalThreshold = 90,
    [int]$LmMemoryGuardPollSec = 45,
    [int]$LmMemoryGuardWatchSeconds = 0,
    [string]$SessionTag,
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$projectRoot = Split-Path -Parent $scriptDir
$artifactsDir = Join-Path $projectRoot "artifacts"
$rgGovernorPidFile = Join-Path $artifactsDir "rg_governor.pid"
$lmMemoryGuardPidFile = Join-Path $artifactsDir "lm_memory_guard.pid"
$statusFile = Join-Path $artifactsDir "agentic_resource_status.json"
$sessionEnvelopeFile = Join-Path $artifactsDir "agent_session_envelope.json"
$autoWatchPidFile = Join-Path $artifactsDir "agentic_auto_watch.pid"
$repoRegistryPath = Join-Path $projectRoot "config\workspace\repos.txt"
$rgGovernorScript = Join-Path $projectRoot "scripts\workspace\rg_governor.ps1"
$lmMemoryGuardScript = Join-Path $projectRoot "scripts\lmstudio_memory_guard.ps1"
$lmProfileScript = Join-Path $projectRoot "scripts\lmstudio_apply_resource_profile.ps1"
$routeScript = Join-Path $projectRoot "scripts\route_llm.ps1"

function Get-RgGovernorProcess {
    if (-not (Test-Path $rgGovernorPidFile)) {
        return $null
    }
    $existingPid = Get-Content $rgGovernorPidFile -ErrorAction SilentlyContinue
    if (-not $existingPid) {
        return $null
    }
    return Get-Process -Id $existingPid -ErrorAction SilentlyContinue
}

function Get-LmMemoryGuardProcess {
    if (-not (Test-Path $lmMemoryGuardPidFile)) {
        return $null
    }
    $existingPid = Get-Content $lmMemoryGuardPidFile -ErrorAction SilentlyContinue
    if (-not $existingPid) {
        return $null
    }
    return Get-Process -Id $existingPid -ErrorAction SilentlyContinue
}

function Set-EnvValue {
    param(
        [string]$Name,
        [string]$Value,
        [switch]$PersistUser,
        [switch]$SkipWhenDryRun
    )

    if ($DryRun -and $SkipWhenDryRun) {
        return
    }

    Set-Item -Path "Env:$Name" -Value $Value
    if ($PersistUser) {
        [Environment]::SetEnvironmentVariable($Name, $Value, "User")
    }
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

function Unload-LoadedLmModels {
    $lms = Get-Command lms -ErrorAction SilentlyContinue
    if (-not $lms) {
        Write-Host "LM Studio CLI not found; skipping unload." -ForegroundColor Yellow
        return
    }

    $raw = & $lms.Source ps --json
    $loaded = Parse-JsonArray -Raw $raw
    if (-not $loaded -or $loaded.Count -eq 0) {
        Write-Host "No loaded LM Studio models to unload." -ForegroundColor DarkGray
        return
    }

    $count = 0
    foreach ($entry in $loaded) {
        $identifier = [string]$entry.identifier
        if (-not $identifier) {
            $identifier = [string]$entry.id
        }
        if (-not $identifier) {
            continue
        }

        Write-Host "Unloading model: $identifier" -ForegroundColor Yellow
        if (-not $DryRun) {
            & $lms.Source unload $identifier | Out-Null
        }
        $count += 1
    }

    Write-Host "Unload request issued for $count model(s)." -ForegroundColor Green
}

function Get-EnvEffective {
    param([string]$Name)

    foreach ($scope in @("Process", "User", "Machine")) {
        $value = [Environment]::GetEnvironmentVariable($Name, $scope)
        if ($value) {
            return [pscustomobject]@{ Value = $value; Scope = $scope }
        }
    }

    return [pscustomobject]@{ Value = $null; Scope = "unset" }
}

function Get-EnvAtScope {
    param(
        [string]$Name,
        [ValidateSet("Process", "User", "Machine")]
        [string]$Scope
    )

    return [Environment]::GetEnvironmentVariable($Name, $Scope)
}

function Parse-NullableDouble {
    param([string]$Value)

    if (-not $Value) {
        return $null
    }

    $parsed = 0.0
    if ([double]::TryParse($Value, [ref]$parsed)) {
        return [math]::Round($parsed, 2)
    }

    return $null
}

function Parse-NullableBool {
    param([string]$Value)

    if (-not $Value) {
        return $null
    }

    $normalized = $Value.Trim().ToLower()
    if (@("1", "true", "yes", "on") -contains $normalized) {
        return $true
    }
    if (@("0", "false", "no", "off") -contains $normalized) {
        return $false
    }

    return $null
}

function Get-OrCreateAgentSessionId {
    $existingProcess = [Environment]::GetEnvironmentVariable("AAS_AGENT_SESSION_ID", "Process")
    if ($existingProcess) {
        return $existingProcess
    }

    $existingUser = [Environment]::GetEnvironmentVariable("AAS_AGENT_SESSION_ID", "User")
    if ($existingUser) {
        Set-Item -Path "Env:AAS_AGENT_SESSION_ID" -Value $existingUser
        return $existingUser
    }

    if (Test-Path $sessionEnvelopeFile) {
        try {
            $existingEnvelope = Get-Content $sessionEnvelopeFile -Raw | ConvertFrom-Json
            if ($existingEnvelope.session_id) {
                $sessionId = [string]$existingEnvelope.session_id
                Set-Item -Path "Env:AAS_AGENT_SESSION_ID" -Value $sessionId
                if ($Persist) {
                    [Environment]::SetEnvironmentVariable("AAS_AGENT_SESSION_ID", $sessionId, "User")
                }
                return $sessionId
            }
        } catch {
        }
    }

    $sessionIdNew = "sess-{0}-{1}" -f (Get-Date -Format "yyyyMMddHHmmss"), (Get-Random -Minimum 1000 -Maximum 9999)
    Set-Item -Path "Env:AAS_AGENT_SESSION_ID" -Value $sessionIdNew
    if ($Persist) {
        [Environment]::SetEnvironmentVariable("AAS_AGENT_SESSION_ID", $sessionIdNew, "User")
    }
    return $sessionIdNew
}

function Get-SessionStartedAt {
    $started = [Environment]::GetEnvironmentVariable("AAS_AGENT_SESSION_STARTED_AT", "Process")
    if ($started) {
        return $started
    }

    $startedUser = [Environment]::GetEnvironmentVariable("AAS_AGENT_SESSION_STARTED_AT", "User")
    if ($startedUser) {
        Set-Item -Path "Env:AAS_AGENT_SESSION_STARTED_AT" -Value $startedUser
        return $startedUser
    }

    if (Test-Path $sessionEnvelopeFile) {
        try {
            $existingEnvelope = Get-Content $sessionEnvelopeFile -Raw | ConvertFrom-Json
            if ($existingEnvelope.timestamps -and $existingEnvelope.timestamps.started_at) {
                $fromFile = [string]$existingEnvelope.timestamps.started_at
                Set-Item -Path "Env:AAS_AGENT_SESSION_STARTED_AT" -Value $fromFile
                if ($Persist) {
                    [Environment]::SetEnvironmentVariable("AAS_AGENT_SESSION_STARTED_AT", $fromFile, "User")
                }
                return $fromFile
            }
        } catch {
        }
    }

    $newStarted = (Get-Date).ToString("s")
    Set-Item -Path "Env:AAS_AGENT_SESSION_STARTED_AT" -Value $newStarted
    if ($Persist) {
        [Environment]::SetEnvironmentVariable("AAS_AGENT_SESSION_STARTED_AT", $newStarted, "User")
    }
    return $newStarted
}

function Get-WorkspaceReadRepos {
    $primaryRepo = Split-Path -Leaf $projectRoot
    $repos = @()

    if (Test-Path $repoRegistryPath) {
        try {
            $lines = Get-Content $repoRegistryPath -ErrorAction Stop
            foreach ($line in $lines) {
                $trimmed = [string]$line
                if (-not $trimmed) {
                    continue
                }
                $trimmed = $trimmed.Trim()
                if (-not $trimmed -or $trimmed.StartsWith("#")) {
                    continue
                }

                $repoName = Split-Path -Leaf $trimmed
                if ($repoName -and $repoName -ne $primaryRepo) {
                    $repos += $repoName
                }
            }
        } catch {
        }
    }

    if (-not $repos) {
        return @()
    }

    return @($repos | Sort-Object -Unique)
}

function Get-AdaptiveWatchRunning {
    if (-not (Test-Path $autoWatchPidFile)) {
        return $false
    }

    $watchPid = Get-Content $autoWatchPidFile -ErrorAction SilentlyContinue
    if (-not $watchPid) {
        return $false
    }

    $watchProc = Get-Process -Id $watchPid -ErrorAction SilentlyContinue
    return $null -ne $watchProc
}

function Write-AgentSessionEnvelope {
    if ($DryRun) {
        return
    }

    $sessionId = Get-OrCreateAgentSessionId
    $startedAt = Get-SessionStartedAt
    $updatedAt = (Get-Date).ToString("s")
    $primaryRepo = Split-Path -Leaf $projectRoot
    $readRepos = Get-WorkspaceReadRepos
    $resolvedSessionTag = if ($SessionTag) { $SessionTag } elseif ($env:AAS_SESSION_PROFILE) { $env:AAS_SESSION_PROFILE } else { "unknown" }
    $resolvedFallbackModel = if ($FallbackModel) { $FallbackModel } elseif ($env:OPENAI_FALLBACK_MODEL) { $env:OPENAI_FALLBACK_MODEL } else { $null }

    $payload = [pscustomobject]@{
        schema_version = "0.1"
        session_id = $sessionId
        agent = [pscustomobject]@{
            name = "agentic-resource-runtime"
            model = $env:OPENAI_MODEL
            host = "powershell"
        }
        workspace = [pscustomobject]@{
            primary_repo = $primaryRepo
            read_repos = $readRepos
            write_repos = @($primaryRepo)
            session_tag = $resolvedSessionTag
        }
        resource_mode = [pscustomobject]@{
            routing = $env:AAS_LLM_ROUTE_STATUS
            route_reason = $env:AAS_LLM_ROUTE_REASON
            fallback_model = $resolvedFallbackModel
            rg_governor = (-not $NoRgGovernor)
            lm_memory_guard = (-not $NoLmMemoryGuard)
            adaptive_watch = (Get-AdaptiveWatchRunning)
            gpu_offload_intent = Parse-NullableDouble -Value $env:AAS_GPU_OFFLOAD_INTENT
            focus_window_active = Parse-NullableBool -Value $env:AAS_FOCUS_WINDOW_ACTIVE
        }
        metrics = [pscustomobject]@{
            cpu_percent = Parse-NullableDouble -Value $env:AAS_LLM_ROUTE_CPU
            memory_percent = Parse-NullableDouble -Value $env:AAS_LLM_ROUTE_MEMORY
            gpu_percent = Parse-NullableDouble -Value $env:AAS_LLM_ROUTE_GPU
            gpu_memory_percent = Parse-NullableDouble -Value $env:AAS_LLM_ROUTE_GPU_MEMORY
            ide_cpu_percent = Parse-NullableDouble -Value $env:AAS_IDE_CPU_PERCENT
        }
        timestamps = [pscustomobject]@{
            started_at = $startedAt
            updated_at = $updatedAt
        }
    }

    $json = $payload | ConvertTo-Json -Depth 8
    $written = $false
    for ($i = 0; $i -lt 3; $i++) {
        try {
            Set-Content -Path $sessionEnvelopeFile -Value $json -Encoding utf8
            $written = $true
            break
        } catch {
            Start-Sleep -Milliseconds 120
        }
    }

    if (-not $written) {
        Write-Host "[warn] Could not update session envelope: $sessionEnvelopeFile" -ForegroundColor Yellow
    }
}

function Write-ResourceStatus {
    if ($DryRun) {
        return
    }

    $payload = [pscustomobject]@{
        timestamp = (Get-Date).ToString("s")
        profile = $Profile
        session_tag = $SessionTag
        route_status = $env:AAS_LLM_ROUTE_STATUS
        route_reason = $env:AAS_LLM_ROUTE_REASON
        route_cpu = $env:AAS_LLM_ROUTE_CPU
        route_memory = $env:AAS_LLM_ROUTE_MEMORY
        route_gpu = $env:AAS_LLM_ROUTE_GPU
        route_gpu_memory = $env:AAS_LLM_ROUTE_GPU_MEMORY
        openai_base_url = $env:OPENAI_BASE_URL
        openai_model = $env:OPENAI_MODEL
        prefer_local = $PreferLocal
        no_local_model_load = [bool]$NoLocalModelLoad
        rg_governor_enabled = (-not $NoRgGovernor)
        rg_governor_pid = if (Test-Path $rgGovernorPidFile) { Get-Content $rgGovernorPidFile -ErrorAction SilentlyContinue } else { $null }
        lm_memory_guard_enabled = (-not $NoLmMemoryGuard)
        lm_memory_guard_pid = if (Test-Path $lmMemoryGuardPidFile) { Get-Content $lmMemoryGuardPidFile -ErrorAction SilentlyContinue } else { $null }
        lm_memory_guard_threshold = $LmMemoryGuardThreshold
        lm_memory_guard_critical_threshold = $LmMemoryGuardCriticalThreshold
        lm_memory_guard_poll_sec = $LmMemoryGuardPollSec
        cpu_threshold = $CpuThreshold
        memory_threshold = $MemoryThreshold
        gpu_util_threshold = $GpuUtilThreshold
        gpu_memory_threshold = $GpuMemoryThreshold
        cpu_soft = $CpuSoft
        cpu_soft_gpu_util_max = $CpuSoftGpuUtilMax
        cpu_soft_gpu_memory_max = $CpuSoftGpuMemoryMax
        fallback_model = $FallbackModel
        dry_run = [bool]$DryRun
    }

    $json = $payload | ConvertTo-Json -Depth 5
    $written = $false
    for ($i = 0; $i -lt 3; $i++) {
        try {
            Set-Content -Path $statusFile -Value $json -Encoding utf8
            $written = $true
            break
        } catch {
            Start-Sleep -Milliseconds 120
        }
    }

    if (-not $written) {
        Write-Host "[warn] Could not update status file: $statusFile" -ForegroundColor Yellow
    }
}

function Stop-RgGovernorInternal {
    $rgProc = Get-RgGovernorProcess
    if ($rgProc) {
        if ($DryRun) {
            Write-Host "Dry-run: would stop rg governor (PID: $($rgProc.Id))" -ForegroundColor DarkGray
        } else {
            Write-Host "Stopping rg governor (PID: $($rgProc.Id))..." -ForegroundColor Yellow
            Stop-Process -Id $rgProc.Id -Force -ErrorAction SilentlyContinue
        }
    } else {
        Write-Host "rg governor is not running." -ForegroundColor Gray
    }

    if (-not $DryRun) {
        Remove-Item $rgGovernorPidFile -ErrorAction SilentlyContinue
    }
}

function Stop-LmMemoryGuardInternal {
    $guardProc = Get-LmMemoryGuardProcess
    if ($guardProc) {
        if ($DryRun) {
            Write-Host "Dry-run: would stop LM memory guard (PID: $($guardProc.Id))" -ForegroundColor DarkGray
        } else {
            Write-Host "Stopping LM memory guard (PID: $($guardProc.Id))..." -ForegroundColor Yellow
            Stop-Process -Id $guardProc.Id -Force -ErrorAction SilentlyContinue
        }
    } else {
        Write-Host "LM memory guard is not running." -ForegroundColor Gray
    }

    if (-not $DryRun) {
        Remove-Item $lmMemoryGuardPidFile -ErrorAction SilentlyContinue
    }
}

function Show-Status {
    $rgProc = Get-RgGovernorProcess
    if ($rgProc) {
        Write-Host "rg governor: running (PID: $($rgProc.Id))" -ForegroundColor Green
    } else {
        Write-Host "rg governor: not running" -ForegroundColor Yellow
    }

    $lmGuardProc = Get-LmMemoryGuardProcess
    if ($lmGuardProc) {
        Write-Host "lm memory guard: running (PID: $($lmGuardProc.Id))" -ForegroundColor Green
    } else {
        Write-Host "lm memory guard: not running" -ForegroundColor Yellow
    }

    $openaiBase = Get-EnvEffective -Name "OPENAI_BASE_URL"
    $openaiModel = Get-EnvEffective -Name "OPENAI_MODEL"
    Write-Host "OPENAI_BASE_URL: $($openaiBase.Value) [$($openaiBase.Scope)]" -ForegroundColor Gray
    Write-Host "OPENAI_MODEL: $($openaiModel.Value) [$($openaiModel.Scope)]" -ForegroundColor Gray

    $openaiBaseUser = Get-EnvAtScope -Name "OPENAI_BASE_URL" -Scope "User"
    $openaiModelUser = Get-EnvAtScope -Name "OPENAI_MODEL" -Scope "User"
    if ($openaiBase.Scope -eq "Process" -and $openaiBaseUser -and $openaiBaseUser -ne $openaiBase.Value) {
        Write-Host "OPENAI_BASE_URL (User): $openaiBaseUser" -ForegroundColor DarkGray
    }
    if ($openaiModel.Scope -eq "Process" -and $openaiModelUser -and $openaiModelUser -ne $openaiModel.Value) {
        Write-Host "OPENAI_MODEL (User): $openaiModelUser" -ForegroundColor DarkGray
    }

    if (Test-Path $statusFile) {
        try {
            $last = Get-Content $statusFile -Raw | ConvertFrom-Json
            $lastRouteStatus = if ($last.route_status) { $last.route_status } else { "unknown" }
            $lastRouteReason = if ($last.route_reason) { $last.route_reason } else { "n/a" }
            $lastCpu = if ($last.route_cpu) { $last.route_cpu } else { "n/a" }
            $lastMem = if ($last.route_memory) { $last.route_memory } else { "n/a" }
            $lastGpu = if ($last.route_gpu) { $last.route_gpu } else { "n/a" }
            $lastGpuMem = if ($last.route_gpu_memory) { $last.route_gpu_memory } else { "n/a" }
            Write-Host "Last apply: $($last.timestamp)" -ForegroundColor Gray
            if ($last.session_tag) {
                Write-Host "Last session tag: $($last.session_tag)" -ForegroundColor Gray
            }
            Write-Host "Last route: $lastRouteStatus ($lastRouteReason)" -ForegroundColor Gray
            Write-Host "Last route metrics: CPU $lastCpu% MEM $lastMem% GPU $lastGpu%/$lastGpuMem%" -ForegroundColor Gray
            if ($null -ne $last.prefer_local) {
                Write-Host "Last prefer local: $($last.prefer_local)" -ForegroundColor Gray
            }
            if ($last.lm_memory_guard_threshold) {
                Write-Host "Last memory guard: threshold $($last.lm_memory_guard_threshold)% critical $($last.lm_memory_guard_critical_threshold)% poll $($last.lm_memory_guard_poll_sec)s" -ForegroundColor Gray
            }
        } catch {
            Write-Host "Last apply: unreadable status file" -ForegroundColor Yellow
        }
    } else {
        Write-Host "Last apply: none recorded" -ForegroundColor Gray
    }

    $lms = Get-Command lms -ErrorAction SilentlyContinue
    if ($lms) {
        Write-Host "Loaded LM Studio models:" -ForegroundColor Gray
        try {
            & $lms.Source ps
        } catch {
            Write-Host "(unable to query lms ps)" -ForegroundColor Yellow
        }
    }
}

if ($Status) {
    Show-Status
    exit 0
}

if ($StopBackgroundGuards) {
    Stop-RgGovernorInternal
    Stop-LmMemoryGuardInternal
    exit 0
}

if ($StopRgGovernor) {
    Stop-RgGovernorInternal
    exit 0
}

if ($StopLmMemoryGuard) {
    Stop-LmMemoryGuardInternal
    exit 0
}

if (-not (Test-Path $lmProfileScript)) {
    throw "Missing script: $lmProfileScript"
}
if (-not (Test-Path $routeScript)) {
    throw "Missing script: $routeScript"
}

New-Item -ItemType Directory -Path $artifactsDir -Force | Out-Null

Set-EnvValue -Name "AAS_LLM_ROUTE_CPU_THRESHOLD" -Value "$CpuThreshold" -PersistUser:$Persist -SkipWhenDryRun
Set-EnvValue -Name "AAS_LLM_ROUTE_MEMORY_THRESHOLD" -Value "$MemoryThreshold" -PersistUser:$Persist -SkipWhenDryRun
Set-EnvValue -Name "AAS_LLM_ROUTE_GPU_THRESHOLD" -Value "$GpuUtilThreshold" -PersistUser:$Persist -SkipWhenDryRun
Set-EnvValue -Name "AAS_LLM_ROUTE_GPU_MEMORY_THRESHOLD" -Value "$GpuMemoryThreshold" -PersistUser:$Persist -SkipWhenDryRun
Set-EnvValue -Name "AAS_LLM_ROUTE_CPU_SOFT" -Value ($(if ($CpuSoft) { "true" } else { "false" })) -PersistUser:$Persist -SkipWhenDryRun
Set-EnvValue -Name "AAS_LLM_ROUTE_CPU_SOFT_GPU_UTIL_MAX" -Value "$CpuSoftGpuUtilMax" -PersistUser:$Persist -SkipWhenDryRun
Set-EnvValue -Name "AAS_LLM_ROUTE_CPU_SOFT_GPU_MEMORY_MAX" -Value "$CpuSoftGpuMemoryMax" -PersistUser:$Persist -SkipWhenDryRun
Set-EnvValue -Name "AAS_LLM_ROUTE_PREFER_LOCAL" -Value ($(if ($PreferLocal) { "true" } else { "false" })) -PersistUser:$Persist -SkipWhenDryRun

if ($SkipGpuCheck) {
    Set-EnvValue -Name "AAS_LLM_ROUTE_SKIP_GPU" -Value "true" -PersistUser:$Persist -SkipWhenDryRun
} else {
    Set-EnvValue -Name "AAS_LLM_ROUTE_SKIP_GPU" -Value "false" -PersistUser:$Persist -SkipWhenDryRun
}

if ($FallbackModel) {
    Set-EnvValue -Name "OPENAI_FALLBACK_MODEL" -Value $FallbackModel -PersistUser:$Persist -SkipWhenDryRun
}

if ($SessionTag) {
    Set-EnvValue -Name "AAS_SESSION_PROFILE" -Value $SessionTag -PersistUser:$Persist -SkipWhenDryRun
}

Set-EnvValue -Name "AAS_LM_MEMORY_GUARD" -Value $(if ($NoLmMemoryGuard) { "false" } else { "true" }) -PersistUser:$Persist -SkipWhenDryRun
Set-EnvValue -Name "AAS_LM_MEMORY_GUARD_THRESHOLD" -Value "$LmMemoryGuardThreshold" -PersistUser:$Persist -SkipWhenDryRun
Set-EnvValue -Name "AAS_LM_MEMORY_GUARD_CRITICAL_THRESHOLD" -Value "$LmMemoryGuardCriticalThreshold" -PersistUser:$Persist -SkipWhenDryRun
Set-EnvValue -Name "AAS_LM_MEMORY_GUARD_POLL_SEC" -Value "$LmMemoryGuardPollSec" -PersistUser:$Persist -SkipWhenDryRun
Set-EnvValue -Name "AAS_LM_MEMORY_GUARD_WATCH_SECONDS" -Value "$LmMemoryGuardWatchSeconds" -PersistUser:$Persist -SkipWhenDryRun

if ($NoLocalModelLoad) {
    Write-Host "[1/3] Skipping local model load (NoLocalModelLoad enabled)" -ForegroundColor Cyan
    if ($FallbackModel) {
        Set-EnvValue -Name "OPENAI_MODEL" -Value $FallbackModel -PersistUser:$Persist -SkipWhenDryRun
    }

    if ($DryRun) {
        Write-Host "Dry-run: would unload currently loaded LM Studio models" -ForegroundColor DarkGray
    } else {
        Unload-LoadedLmModels
    }
} else {
    Write-Host "[1/3] Applying LM Studio resource profile ($Profile)" -ForegroundColor Cyan
    $lmParams = @{
        Profile = $Profile
        PreferCode = $true
        SetEnv = $true
    }
    if ($StartServer) {
        $lmParams["StartServer"] = $true
    }
    if (-not $NoUnloadOthers) {
        $lmParams["UnloadOthers"] = $true
    }
    if ($Persist) {
        $lmParams["Persist"] = $true
    }
    if ($DryRun) {
        $lmParams["DryRun"] = $true
    }
    & $lmProfileScript @lmParams
}

Write-Host "[2/3] Routing LLM endpoint for current load" -ForegroundColor Cyan
$routeParams = @{
    CpuThreshold = $CpuThreshold
    MemoryThreshold = $MemoryThreshold
    GpuUtilThreshold = $GpuUtilThreshold
    GpuMemoryThreshold = $GpuMemoryThreshold
    PreferLocal = $PreferLocal
    CpuSoft = $(if ($CpuSoft) { "true" } else { "false" })
    CpuSoftGpuUtilMax = $CpuSoftGpuUtilMax
    CpuSoftGpuMemoryMax = $CpuSoftGpuMemoryMax
}
if ($SkipGpuCheck) {
    $routeParams["SkipGpuCheck"] = $true
}
if ($FallbackModel) {
    $routeParams["FallbackModel"] = $FallbackModel
}
if (-not $DryRun) {
    & $routeScript @routeParams
} else {
    Write-Host "Dry-run: route_llm skipped" -ForegroundColor DarkGray
}

Write-Host "[3/3] Managing background guards" -ForegroundColor Cyan
$pwshCmd = Get-Command pwsh -ErrorAction SilentlyContinue
$hostExe = if ($pwshCmd) { $pwshCmd.Source } else { "powershell" }

if ($NoRgGovernor) {
    Set-EnvValue -Name "AAS_RG_GOVERNOR" -Value "false" -PersistUser:$Persist -SkipWhenDryRun
    Stop-RgGovernorInternal
} else {
    Set-EnvValue -Name "AAS_RG_GOVERNOR" -Value "true" -PersistUser:$Persist -SkipWhenDryRun
    Set-EnvValue -Name "AAS_RG_GOVERNOR_PRIORITY" -Value $RgPriority -PersistUser:$Persist -SkipWhenDryRun
    Set-EnvValue -Name "AAS_RG_GOVERNOR_MAX_CORES" -Value "$RgMaxCores" -PersistUser:$Persist -SkipWhenDryRun
    Set-EnvValue -Name "AAS_RG_GOVERNOR_POLL_MS" -Value "$RgPollMs" -PersistUser:$Persist -SkipWhenDryRun
    Set-EnvValue -Name "AAS_RG_GOVERNOR_WATCH_SECONDS" -Value "$RgWatchSeconds" -PersistUser:$Persist -SkipWhenDryRun

    if (-not (Test-Path $rgGovernorScript)) {
        Write-Host "[warn] rg governor script not found: $rgGovernorScript" -ForegroundColor Yellow
    } else {
        $existing = Get-RgGovernorProcess
        if ($existing) {
            Write-Host "rg governor already running (PID: $($existing.Id))" -ForegroundColor Gray
        } else {
            if ($DryRun) {
                Write-Host "Dry-run: would start rg governor with priority=$RgPriority maxCores=$RgMaxCores" -ForegroundColor DarkGray
            } else {
                $govArgs = @(
                    "-NoProfile",
                    "-ExecutionPolicy", "Bypass",
                    "-File", "`"$rgGovernorScript`"",
                    "-Priority", $RgPriority,
                    "-MaxCores", "$RgMaxCores",
                    "-PollMs", "$RgPollMs"
                )
                if ($RgWatchSeconds -gt 0) {
                    $govArgs += @("-WatchSeconds", "$RgWatchSeconds")
                }

                $govStdOut = Join-Path $artifactsDir "rg_governor.out.log"
                $govStdErr = Join-Path $artifactsDir "rg_governor.err.log"
                $governorProc = Start-Process -FilePath $hostExe -ArgumentList $govArgs -WindowStyle Hidden -PassThru -RedirectStandardOutput $govStdOut -RedirectStandardError $govStdErr
                $governorProc.Id | Out-File $rgGovernorPidFile
                Write-Host "rg governor started (PID: $($governorProc.Id))" -ForegroundColor Green
            }
        }
    }
}

if ($NoLmMemoryGuard) {
    Stop-LmMemoryGuardInternal
} else {
    if (-not (Test-Path $lmMemoryGuardScript)) {
        Write-Host "[warn] LM memory guard script not found: $lmMemoryGuardScript" -ForegroundColor Yellow
    } else {
        $existingGuard = Get-LmMemoryGuardProcess
        if ($existingGuard) {
            Write-Host "LM memory guard already running (PID: $($existingGuard.Id))" -ForegroundColor Gray
        } else {
            if ($DryRun) {
                Write-Host "Dry-run: would start LM memory guard with threshold=$LmMemoryGuardThreshold%" -ForegroundColor DarkGray
            } else {
                $guardArgs = @(
                    "-NoProfile",
                    "-ExecutionPolicy", "Bypass",
                    "-File", "`"$lmMemoryGuardScript`"",
                    "-MemoryThresholdPct", "$LmMemoryGuardThreshold",
                    "-CriticalThresholdPct", "$LmMemoryGuardCriticalThreshold",
                    "-PollSeconds", "$LmMemoryGuardPollSec",
                    "-Continuous"
                )
                if ($LmMemoryGuardWatchSeconds -gt 0) {
                    $guardArgs += @("-WatchSeconds", "$LmMemoryGuardWatchSeconds")
                }

                $guardStdOut = Join-Path $artifactsDir "lm_memory_guard.out.log"
                $guardStdErr = Join-Path $artifactsDir "lm_memory_guard.err.log"
                $guardProc = Start-Process -FilePath $hostExe -ArgumentList $guardArgs -WindowStyle Hidden -PassThru -RedirectStandardOutput $guardStdOut -RedirectStandardError $guardStdErr
                $guardProc.Id | Out-File $lmMemoryGuardPidFile
                Write-Host "LM memory guard started (PID: $($guardProc.Id))" -ForegroundColor Green
            }
        }
    }
}

Write-Host "Agentic resource mode applied." -ForegroundColor Green
Write-ResourceStatus
Write-AgentSessionEnvelope
Show-Status
