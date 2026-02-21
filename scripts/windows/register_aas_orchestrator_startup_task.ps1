param(
    [string]$TaskName = "AAS Orchestrator Startup",
    [string]$InstallRoot = "C:\Program Files\AAS Hub",
    [string]$ExecutablePath = "",
    [string]$FallbackRepoPath = "C:\Dev library\AaroneousAutomationSuite",
    [string]$StagingRoot = "",
    [string]$HealthUrl = "http://127.0.0.1:8000/health",
    [int]$HealthTimeoutSeconds = 90,
    [switch]$RunNow
)

$ErrorActionPreference = "Stop"

if (-not $ExecutablePath) {
    $ExecutablePath = Join-Path $InstallRoot "AAS Hub.exe"
}
if (-not $StagingRoot) {
    $StagingRoot = Join-Path $FallbackRepoPath "artifacts\updates"
}

$startupRunner = Join-Path $FallbackRepoPath "scripts\windows\start_aas_orchestrator_runtime.ps1"
if (-not (Test-Path $startupRunner)) {
    throw "Startup runner script missing: $startupRunner"
}

$runnerArgs = @(
    "-NoProfile",
    "-ExecutionPolicy", "Bypass",
    "-File", "`"$startupRunner`"",
    "-RepoPath", "`"$FallbackRepoPath`"",
    "-InstallRoot", "`"$InstallRoot`"",
    "-ExecutablePath", "`"$ExecutablePath`"",
    "-StagingRoot", "`"$StagingRoot`"",
    "-HealthUrl", "`"$HealthUrl`"",
    "-HealthTimeoutSeconds", "$HealthTimeoutSeconds"
) -join " "

$action = New-ScheduledTaskAction -Execute "powershell.exe" -Argument $runnerArgs

$principalCheck = New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
$runLevel = "Highest"
if (-not $principalCheck.IsInRole([Security.Principal.WindowsBuiltinRole]::Administrator)) {
    $runLevel = "Limited"
}

$trigger = New-ScheduledTaskTrigger -AtLogOn
$principal = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType Interactive -RunLevel $runLevel
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 2)

Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger -Principal $principal -Settings $settings -Force | Out-Null

Write-Host "Scheduled startup task created: $TaskName"
Write-Host "Executable target: $ExecutablePath"
Write-Host "Startup runner: $startupRunner"

if ($RunNow) {
    Start-ScheduledTask -TaskName $TaskName
    Write-Host "Startup task started."
}
