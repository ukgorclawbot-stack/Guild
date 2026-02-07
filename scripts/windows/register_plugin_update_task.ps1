param(
    [string]$TaskName = "AAS Plugin Updates",
    [string]$RepoPath = "C:\Dev library\AaroneousAutomationSuite",
    [string]$PythonExe = "",
    [string]$PluginId = "",
    [switch]$Auto,
    [switch]$CheckOnly,
    [int]$IntervalMinutes = 60,
    [switch]$RunNow
)

$ErrorActionPreference = "Stop"

$runner = Join-Path $RepoPath "scripts\windows\run_plugin_updates.ps1"
if (-not (Test-Path $runner)) {
    throw "Runner script not found: $runner"
}

if (-not $PythonExe) {
    $PythonExe = Join-Path $RepoPath ".venv\Scripts\python.exe"
}
if (-not (Test-Path $PythonExe)) {
    throw "Python executable not found at $PythonExe. Provide -PythonExe or create .venv."
}

$argumentList = @(
    "-NoProfile",
    "-ExecutionPolicy", "Bypass",
    "-File", "`"$runner`"",
    "-RepoPath", "`"$RepoPath`"",
    "-PythonExe", "`"$PythonExe`""
)
if ($PluginId) {
    $argumentList += @("-PluginId", "`"$PluginId`"")
}
if ($Auto) {
    $argumentList += "-Auto"
}
if ($CheckOnly) {
    $argumentList += "-CheckOnly"
}

$arguments = $argumentList -join " "

$principalCheck = New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
$runLevel = "Highest"
if (-not $principalCheck.IsInRole([Security.Principal.WindowsBuiltinRole]::Administrator)) {
    $runLevel = "Limited"
}

$startTime = (Get-Date).AddMinutes(1)
$trigger = New-ScheduledTaskTrigger -Once -At $startTime -RepetitionInterval (New-TimeSpan -Minutes $IntervalMinutes) -RepetitionDuration ([TimeSpan]::MaxValue)
$principal = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType Interactive -RunLevel $runLevel
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 5)
$action = New-ScheduledTaskAction -Execute "powershell.exe" -Argument $arguments

Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger -Principal $principal -Settings $settings -Force | Out-Null

Write-Host "Scheduled task created: $TaskName"
Write-Host "Runner: $runner"
Write-Host "Arguments: $arguments"
Write-Host "Interval: $IntervalMinutes minutes"

if ($RunNow) {
    Start-ScheduledTask -TaskName $TaskName
    Write-Host "Task started."
}
