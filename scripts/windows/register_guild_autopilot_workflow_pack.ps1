param(
    [string]$RepoPath = "C:\Dev library\AaroneousAutomationSuite",
    [switch]$RunNow
)

$ErrorActionPreference = "Stop"

$registerScript = Join-Path $RepoPath "scripts\windows\register_guild_autopilot_workflow_task.ps1"
if (-not (Test-Path $registerScript)) {
    throw "Registration script missing: $registerScript"
}

$tasks = @(
    @{ Name = "Guild Autopilot - Conservative"; Workflow = "conservative"; Slot = 1; DailyAt = "01:00" },
    @{ Name = "Guild Autopilot - Balanced"; Workflow = "balanced"; Slot = 1; DailyAt = "07:00" },
    @{ Name = "Guild Autopilot - Aggressive"; Workflow = "aggressive"; Slot = 2; DailyAt = "19:00" },
    @{ Name = "Guild Autopilot - Overnight"; Workflow = "overnight"; Slot = 3; DailyAt = "23:00" }
)

foreach ($t in $tasks) {
    $params = @{
        TaskName = [string]$t.Name
        RepoPath = $RepoPath
        Workflow = [string]$t.Workflow
        Slot = [int]$t.Slot
        DailyAt = [string]$t.DailyAt
    }
    if ($RunNow) {
        $params["RunNow"] = $true
    }

    & $registerScript @params
}

Write-Host "Workflow task pack registration complete."
