param(
    [string]$TaskName = "Guild Autopilot Workflow",
    [string]$RepoPath = "C:\Dev library\AaroneousAutomationSuite",
    [string]$Workflow = "balanced",
    [int]$Slot = 1,
    [string]$Actor = "Autopilot",
    [switch]$AtLogon,
    [string]$DailyAt = "",
    [switch]$RunNow
)

$ErrorActionPreference = "Stop"

$starter = Join-Path $RepoPath "scripts\windows\start_guild_autopilot_workflow.ps1"
if (-not (Test-Path $starter)) {
    throw "Workflow starter missing: $starter"
}

$runnerArgs = @(
    "-NoProfile",
    "-ExecutionPolicy", "Bypass",
    "-File", "`"$starter`"",
    "-RepoPath", "`"$RepoPath`"",
    "-Workflow", "`"$Workflow`"",
    "-Slot", "$Slot",
    "-Actor", "`"$Actor`""
) -join " "

$action = New-ScheduledTaskAction -Execute "powershell.exe" -Argument $runnerArgs

$triggers = @()
if ($AtLogon -or [string]::IsNullOrWhiteSpace($DailyAt)) {
    $triggers += New-ScheduledTaskTrigger -AtLogOn
}
if (-not [string]::IsNullOrWhiteSpace($DailyAt)) {
    $dailyTime = [DateTime]::Parse($DailyAt)
    $triggers += New-ScheduledTaskTrigger -Daily -At $dailyTime
}

$principalCheck = New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
$runLevel = if ($principalCheck.IsInRole([Security.Principal.WindowsBuiltinRole]::Administrator)) { "Highest" } else { "Limited" }
$principal = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType Interactive -RunLevel $runLevel
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 5)

Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $triggers -Principal $principal -Settings $settings -Force | Out-Null

Write-Host "Scheduled workflow task created: $TaskName"
Write-Host "Workflow: $Workflow"
Write-Host "Slot: $Slot"

if ($RunNow) {
    Start-ScheduledTask -TaskName $TaskName
    Write-Host "Task started."
}
