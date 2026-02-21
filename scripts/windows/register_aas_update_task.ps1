param(
    [string]$TaskName = "AAS Self Update",
    [string]$RepoPath = "C:\Dev library\AaroneousAutomationSuite",
    [string]$InstallRoot = "C:\Program Files\AAS Hub",
    [string]$Manifest = "",
    [string]$Channel = "stable",
    [string]$CurrentVersion = "auto",
    [string]$AssetId = "windows-x64",
    [string]$PublicKey = "",
    [string]$PublicKeyRing = "",
    [string]$KeyId = "",
    [switch]$RequireSignature,
    [int]$IntervalMinutes = 360,
    [switch]$RunNow
)

$ErrorActionPreference = "Stop"

$runner = Join-Path $RepoPath "scripts\windows\run_aas_self_update.ps1"
if (-not (Test-Path $runner)) {
    throw "Runner script not found: $runner"
}

$argsList = @(
    "-NoProfile",
    "-ExecutionPolicy", "Bypass",
    "-File", "`"$runner`"",
    "-RepoPath", "`"$RepoPath`"",
    "-InstallRoot", "`"$InstallRoot`"",
    "-Channel", "`"$Channel`"",
    "-CurrentVersion", "`"$CurrentVersion`"",
    "-AssetId", "`"$AssetId`""
)
if ($Manifest) {
    $argsList += @("-Manifest", "`"$Manifest`"")
}
if ($PublicKey) {
    $argsList += @("-PublicKey", "`"$PublicKey`"")
}
if ($PublicKeyRing) {
    $argsList += @("-PublicKeyRing", "`"$PublicKeyRing`"")
}
if ($KeyId) {
    $argsList += @("-KeyId", "`"$KeyId`"")
}
if ($RequireSignature) {
    $argsList += "-RequireSignature"
}

$arguments = $argsList -join " "

$principalCheck = New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
$runLevel = "Highest"
if (-not $principalCheck.IsInRole([Security.Principal.WindowsBuiltinRole]::Administrator)) {
    $runLevel = "Limited"
}

$startTime = (Get-Date).AddMinutes(2)
$trigger = New-ScheduledTaskTrigger -Once -At $startTime -RepetitionInterval (New-TimeSpan -Minutes $IntervalMinutes) -RepetitionDuration ([TimeSpan]::MaxValue)
$principal = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType Interactive -RunLevel $runLevel
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 2 -RestartInterval (New-TimeSpan -Minutes 5)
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
