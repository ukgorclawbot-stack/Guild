param(
    [string]$TaskName = "Guild Autopilot Runtime",
    [string]$RepoPath = "C:\Dev library\AaroneousAutomationSuite",
    [int]$Slot = 1,
    [int]$BatchCycles = 24,
    [int]$TimeBudgetMin = 45,
    [int]$Iterations = 3,
    [int]$IdleSeconds = 300,
    [string]$AllowPriorities = "high,medium,low",
    [switch]$Continuous,
    [switch]$RunNow
)

$ErrorActionPreference = "Stop"

$runner = Join-Path $RepoPath "scripts\windows\start_guild_autopilot_runtime.ps1"
if (-not (Test-Path $runner)) {
    throw "Runtime launcher missing: $runner"
}

$runnerArgs = @(
    "-NoProfile",
    "-ExecutionPolicy", "Bypass",
    "-File", "`"$runner`"",
    "-RepoPath", "`"$RepoPath`"",
    "-Slot", "$Slot",
    "-BatchCycles", "$BatchCycles",
    "-TimeBudgetMin", "$TimeBudgetMin",
    "-Iterations", "$Iterations",
    "-IdleSeconds", "$IdleSeconds",
    "-AllowPriorities", "`"$AllowPriorities`""
)

if ($Continuous) {
    $runnerArgs += "-Continuous"
}

$action = New-ScheduledTaskAction -Execute "powershell.exe" -Argument ($runnerArgs -join " ")
$trigger = New-ScheduledTaskTrigger -AtLogOn

$principalCheck = New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
$runLevel = if ($principalCheck.IsInRole([Security.Principal.WindowsBuiltinRole]::Administrator)) { "Highest" } else { "Limited" }
$principal = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType Interactive -RunLevel $runLevel

$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 5)

Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger -Principal $principal -Settings $settings -Force | Out-Null

Write-Host "Scheduled task created: $TaskName"
Write-Host "Runner: $runner"
Write-Host "Slot: $Slot"
if ($Continuous) {
    Write-Host "Mode: continuous"
}
else {
    Write-Host "Mode: batched ($BatchCycles cycles per run)"
}

if ($RunNow) {
    Start-ScheduledTask -TaskName $TaskName
    Write-Host "Task started."
}
