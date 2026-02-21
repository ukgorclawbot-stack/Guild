param(
    [string]$TaskName = "AAS Orchestrator Startup",
    [string]$InstallRoot = "C:\Program Files\AAS Hub",
    [string]$ExecutablePath = "",
    [string]$FallbackRepoPath = "C:\Dev library\AaroneousAutomationSuite",
    [switch]$RunNow
)

$ErrorActionPreference = "Stop"

if (-not $ExecutablePath) {
    $ExecutablePath = Join-Path $InstallRoot "AAS Hub.exe"
}

$action = $null
if (Test-Path $ExecutablePath) {
    $action = New-ScheduledTaskAction -Execute $ExecutablePath
} else {
    $bootScript = Join-Path $FallbackRepoPath "scripts\aas_boot_all.py"
    if (-not (Test-Path $bootScript)) {
        throw "Startup executable and fallback script both missing. Checked: $ExecutablePath and $bootScript"
    }
    $pythonExe = Join-Path $FallbackRepoPath ".venv\Scripts\python.exe"
    if (-not (Test-Path $pythonExe)) {
        $pythonExe = "python"
    }
    $args = "`"$bootScript`" --startup-profile headless --no-dashboard"
    $action = New-ScheduledTaskAction -Execute $pythonExe -Argument $args -WorkingDirectory $FallbackRepoPath
}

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
Write-Host "Executable: $ExecutablePath"

if ($RunNow) {
    Start-ScheduledTask -TaskName $TaskName
    Write-Host "Startup task started."
}
