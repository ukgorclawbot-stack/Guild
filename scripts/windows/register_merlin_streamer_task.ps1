param(
    [string]$TaskName = "AAS Merlin Streamer",
    [string]$RepoPath = "C:\Dev library\AaroneousAutomationSuite",
    [string]$PythonExe = "",
    [string[]]$EventsDir = @("artifacts/merlin/events", "artifacts/local_agent/logs"),
    [string]$IpcRoot = "artifacts/ipc",
    [string]$StateFile = "artifacts/merlin/datasets/merlin_stream_state.json",
    [double]$PollSec = 1.0,
    [switch]$FromStart,
    [switch]$RunNow
)

$ErrorActionPreference = "Stop"

function Test-PythonExe {
    param([string]$Path)
    if (-not $Path) { return $false }
    return (Test-Path $Path)
}

function Resolve-PythonExe {
    param([string]$RepoPath, [string]$ExplicitPath)
    if ($ExplicitPath) {
        if (Test-PythonExe $ExplicitPath) {
            return $ExplicitPath
        }
        throw "Python executable not found at $ExplicitPath"
    }

    $venv = Join-Path $RepoPath ".venv\Scripts\python.exe"
    if (Test-PythonExe $venv) {
        return $venv
    }

    $localPythonRoot = Join-Path $env:LocalAppData "Programs\Python"
    if (Test-Path $localPythonRoot) {
        $candidates = Get-ChildItem -Path $localPythonRoot -Directory -ErrorAction SilentlyContinue |
            Where-Object { $_.Name -match '^Python3' } |
            Sort-Object -Property Name -Descending
        foreach ($candidate in $candidates) {
            $exe = Join-Path $candidate.FullName "python.exe"
            if (Test-PythonExe $exe) {
                return $exe
            }
        }
    }

    throw "Python executable not found. Provide -PythonExe or create .venv."
}

$runner = Join-Path $RepoPath "scripts\windows\run_merlin_streamer.ps1"
if (-not (Test-Path $runner)) {
    throw "Runner script not found: $runner"
}

$PythonExe = Resolve-PythonExe -RepoPath $RepoPath -ExplicitPath $PythonExe

$argumentList = @(
    "-NoProfile",
    "-ExecutionPolicy", "Bypass",
    "-File", "`"$runner`"",
    "-RepoPath", "`"$RepoPath`"",
    "-PythonExe", "`"$PythonExe`""
)

foreach ($dir in $EventsDir) {
    $argumentList += @("-EventsDir", "`"$dir`"")
}
$argumentList += @(
    "-IpcRoot", "`"$IpcRoot`"",
    "-StateFile", "`"$StateFile`"",
    "-PollSec", $PollSec
)
if ($FromStart) {
    $argumentList += "-FromStart"
}

$arguments = $argumentList -join " "

$principalCheck = New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
$runLevel = "Highest"
if (-not $principalCheck.IsInRole([Security.Principal.WindowsBuiltinRole]::Administrator)) {
    $runLevel = "Limited"
}

$action = New-ScheduledTaskAction -Execute "powershell.exe" -Argument $arguments
$trigger = New-ScheduledTaskTrigger -AtLogOn
$principal = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType Interactive -RunLevel $runLevel
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 5 -RestartInterval (New-TimeSpan -Minutes 1)

Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger -Principal $principal -Settings $settings -Force

Write-Host "Scheduled task created: $TaskName"
Write-Host "Runner: $runner"
Write-Host "Arguments: $arguments"

if ($RunNow) {
    Start-ScheduledTask -TaskName $TaskName
    Write-Host "Task started."
}
