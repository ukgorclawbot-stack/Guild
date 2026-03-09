param(
    [string]$RepoPath = "C:\Dev library\AaroneousAutomationSuite",
    [int]$Slot = 1,
    [int]$BatchCycles = 12,
    [int]$TimeBudgetMin = 45,
    [int]$Iterations = 3,
    [int]$IdleSeconds = 300,
    [int]$PollSeconds = 15,
    [double]$MaxCpu = 70,
    [double]$MaxMem = 85,
    [string]$AllowPriorities = "high,medium,low",
    [switch]$Continuous,
    [switch]$AllowAssigned,
    [switch]$Force,
    [switch]$UseLocalAgentLlm,
    [switch]$BootstrapInference,
    [switch]$RequireInference,
    [string]$AdditionalSchedulerFlags = "",
    [string]$Actor = "Autopilot"
)

$ErrorActionPreference = "Stop"

$pythonExe = Join-Path $RepoPath ".venv\Scripts\python.exe"
$scheduler = Join-Path $RepoPath "scripts\guild_idle_scheduler.py"
$supervisor = Join-Path $RepoPath "scripts\guild_idle_supervisor.py"

if (-not (Test-Path $pythonExe)) {
    throw "Python executable not found: $pythonExe"
}
if (-not (Test-Path $scheduler)) {
    throw "Scheduler script not found: $scheduler"
}
if (-not (Test-Path $supervisor)) {
    throw "Supervisor script not found: $supervisor"
}

Push-Location $RepoPath
try {
    $schedulerTokens = @(
        "--actor", $Actor,
        "--slot", "$Slot",
        "--time-budget-min", "$TimeBudgetMin",
        "--iterations", "$Iterations",
        "--idle-seconds", "$IdleSeconds",
        "--poll-seconds", "$PollSeconds",
        "--max-cpu", "$MaxCpu",
        "--max-mem", "$MaxMem",
        "--allow-priorities", $AllowPriorities
    )

    if (-not $Continuous) {
        $schedulerTokens += @("--once", "--batch-cycles", "$BatchCycles")
    }
    if ($AllowAssigned) {
        $schedulerTokens += "--allow-assigned"
    }
    if ($Force) {
        $schedulerTokens += "--force"
    }
    if ($UseLocalAgentLlm) {
        $schedulerTokens += "--use-local-agent-llm"
    }
    if ($BootstrapInference) {
        $schedulerTokens += "--bootstrap-inference"
    }
    if ($RequireInference) {
        $schedulerTokens += "--require-inference"
    }
    if ($AdditionalSchedulerFlags) {
        $schedulerTokens += ($AdditionalSchedulerFlags -split '\\s+' | Where-Object { $_ -and $_.Trim() })
    }

    $passthrough = ($schedulerTokens | ForEach-Object {
        if ($_ -match "\s") { '"' + $_ + '"' } else { $_ }
    }) -join " "

    Write-Host "Starting Guild autopilot runtime..."
    Write-Host "Repo: $RepoPath"
    Write-Host "Slot: $Slot"
    if ($Continuous) {
        Write-Host "Mode: continuous"
    }
    else {
        Write-Host "Mode: batched once ($BatchCycles cycles)"
    }

    & $pythonExe `
        $supervisor `
        "--repo-root" $RepoPath `
        "--python" $pythonExe `
        "--slot" "$Slot" `
        "--restart-backoff-sec" "15" `
        "--passthrough" $passthrough
    exit $LASTEXITCODE
}
finally {
    Pop-Location
}
