param(
    [string]$RepoPath = "C:\Dev library\AaroneousAutomationSuite",
    [string]$Workflow = "balanced",
    [int]$Slot = 1,
    [string]$Actor = "Autopilot"
)

$ErrorActionPreference = "Stop"

$workflowFile = Join-Path $RepoPath "scripts\windows\guild_autopilot_workflows.json"
$runtimeScript = Join-Path $RepoPath "scripts\windows\start_guild_autopilot_runtime.ps1"

if (-not (Test-Path $workflowFile)) {
    throw "Workflow config missing: $workflowFile"
}
if (-not (Test-Path $runtimeScript)) {
    throw "Runtime script missing: $runtimeScript"
}

$config = Get-Content $workflowFile -Raw | ConvertFrom-Json
$wf = $config.workflows.$Workflow
if (-not $wf) {
    $available = ($config.workflows.PSObject.Properties | ForEach-Object { $_.Name }) -join ", "
    throw "Unknown workflow '$Workflow'. Available: $available"
}

Write-Host "Starting workflow: $Workflow"
Write-Host "Description: $($wf.description)"

$params = @{
    RepoPath = $RepoPath
    Slot = $Slot
    Actor = $Actor
    BatchCycles = [int]$wf.batchCycles
    TimeBudgetMin = [int]$wf.timeBudgetMin
    Iterations = [int]$wf.iterations
    IdleSeconds = [int]$wf.idleSeconds
    PollSeconds = [int]$wf.pollSeconds
    MaxCpu = [double]$wf.maxCpu
    MaxMem = [double]$wf.maxMem
    AllowPriorities = [string]$wf.allowPriorities
    AdditionalSchedulerFlags = [string]$wf.additionalSchedulerFlags
}

if ([bool]$wf.continuous) { $params["Continuous"] = $true }
if ([bool]$wf.allowAssigned) { $params["AllowAssigned"] = $true }
if ([bool]$wf.force) { $params["Force"] = $true }
if ([bool]$wf.useLocalAgentLlm) { $params["UseLocalAgentLlm"] = $true }
if ([bool]$wf.bootstrapInference) { $params["BootstrapInference"] = $true }
if ([bool]$wf.requireInference) { $params["RequireInference"] = $true }

& $runtimeScript @params
exit $LASTEXITCODE
