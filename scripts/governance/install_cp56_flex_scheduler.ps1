param(
    [string]$TaskName = "AAS_CP56_Flex_Matrix_15m",
    [ValidateSet("loop", "matrix")]
    [string]$Mode = "matrix",
    [ValidateSet("steady", "aggressive", "observe", "cp5-guard", "cp6-pulse", "dispatch-only")]
    [string]$Profile = "steady",
    [string]$Profiles = "steady,observe,cp6-pulse",
    [int]$EveryMinutes = 15,
    [switch]$AtLogon,
    [int]$Iterations = 1,
    [int]$SleepSec = 0,
    [int]$IterationsPerProfile = 1,
    [int]$SleepBetweenProfilesSec = 10,
    [switch]$ContinueOnError,
    [switch]$NoStrictBeforeCollector,
    [switch]$SkipStrictBaseline,
    [switch]$SkipPostVerify,
    [switch]$DryRun,
    [switch]$Status,
    [switch]$Remove,
    [switch]$RunNow
)

$ErrorActionPreference = "Stop"

if ($EveryMinutes -lt 1) {
    throw "EveryMinutes must be >= 1"
}
if ($Iterations -lt 1) {
    throw "Iterations must be >= 1"
}
if ($SleepSec -lt 0) {
    throw "SleepSec must be >= 0"
}
if ($IterationsPerProfile -lt 1) {
    throw "IterationsPerProfile must be >= 1"
}
if ($SleepBetweenProfilesSec -lt 0) {
    throw "SleepBetweenProfilesSec must be >= 0"
}

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$projectRoot = Split-Path -Parent (Split-Path -Parent $scriptDir)
$runnerScript = Join-Path $scriptDir "cp56_flex_scheduled_run.ps1"
$schedulerCmdDir = Join-Path $projectRoot "artifacts\automation\scheduled_tasks"

if (-not (Test-Path $runnerScript)) {
    throw "Missing script: $runnerScript"
}

function Resolve-PowerShellHost {
    $candidates = @(
        "pwsh",
        "pwsh.exe",
        "powershell",
        "powershell.exe",
        (Join-Path $env:WINDIR "System32\WindowsPowerShell\v1.0\powershell.exe")
    )

    foreach ($candidate in $candidates) {
        if ([string]::IsNullOrWhiteSpace($candidate)) {
            continue
        }
        $cmd = Get-Command $candidate -ErrorAction SilentlyContinue
        if ($cmd) {
            return $cmd.Source
        }
        if (Test-Path $candidate) {
            $resolved = (Resolve-Path -LiteralPath $candidate -ErrorAction SilentlyContinue).Path
            if ($resolved) {
                return $resolved
            }
        }
    }

    throw "No PowerShell host found (pwsh/powershell)."
}

function Resolve-PowerShellHostToken {
    if (Get-Command "pwsh" -ErrorAction SilentlyContinue) {
        return "pwsh"
    }
    if (Get-Command "powershell" -ErrorAction SilentlyContinue) {
        return "powershell"
    }
    return "powershell"
}

function Register-WithSchTasks {
    param(
        [string]$Name,
        [string]$CommandLine,
        [int]$EveryMinutes,
        [bool]$AtLogon
    )

    New-Item -ItemType Directory -Path $schedulerCmdDir -Force | Out-Null
    $cmdPath = Join-Path $schedulerCmdDir ("{0}.cmd" -f $Name)
    $cmdContent = @(
        "@echo off",
        "setlocal",
        $CommandLine,
        "endlocal"
    ) -join "`r`n"
    $cmdContent | Out-File -FilePath $cmdPath -Encoding ascii -Force

    $taskRunner = "`"$cmdPath`""
    & schtasks /Create /SC MINUTE /MO $EveryMinutes /TN $Name /TR $taskRunner /RL LIMITED /F | Out-Null
    if ($LASTEXITCODE -ne 0) {
        throw "schtasks create failed for task '$Name'"
    }

    if ($AtLogon) {
        $logonName = "${Name}_Logon"
        & schtasks /Create /SC ONLOGON /TN $logonName /TR $taskRunner /RL LIMITED /F | Out-Null
        if ($LASTEXITCODE -ne 0) {
            Write-Host "warn: could not create logon companion task '$logonName' (continuing with minute cadence only)" -ForegroundColor Yellow
        }
    }
}

function Remove-WithSchTasks {
    param([string]$Name)

    & schtasks /Delete /TN $Name /F | Out-Null
    $mainExit = $LASTEXITCODE

    $logonName = "${Name}_Logon"
    & schtasks /Delete /TN $logonName /F | Out-Null

    if ($mainExit -ne 0) {
        throw "schtasks delete failed for task '$Name'"
    }

    $cmdPath = Join-Path $schedulerCmdDir ("{0}.cmd" -f $Name)
    if (Test-Path $cmdPath) {
        Remove-Item $cmdPath -Force -ErrorAction SilentlyContinue
    }
}

function Start-WithSchTasks {
    param([string]$Name)

    & schtasks /Run /TN $Name | Out-Null
    if ($LASTEXITCODE -ne 0) {
        throw "schtasks run failed for task '$Name'"
    }
}

function Build-RunnerArgs {
    $args = @(
        "-NoProfile",
        "-ExecutionPolicy", "Bypass",
        "-File", "`"$runnerScript`"",
        "-Mode", $Mode,
        "-Profile", $Profile,
        "-Profiles", "`"$Profiles`"",
        "-Iterations", "$Iterations",
        "-SleepSec", "$SleepSec",
        "-IterationsPerProfile", "$IterationsPerProfile",
        "-SleepBetweenProfilesSec", "$SleepBetweenProfilesSec"
    )

    if ($ContinueOnError) {
        $args += "-ContinueOnError"
    }
    if ($NoStrictBeforeCollector) {
        $args += "-NoStrictBeforeCollector"
    }
    if ($SkipStrictBaseline) {
        $args += "-SkipStrictBaseline"
    }
    if ($SkipPostVerify) {
        $args += "-SkipPostVerify"
    }
    if ($DryRun) {
        $args += "-DryRun"
    }

    return ($args -join " ")
}

if ($Status) {
    $task = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
    if (-not $task) {
        Write-Host "Task not found: $TaskName" -ForegroundColor Yellow
        exit 0
    }

    $taskInfo = Get-ScheduledTaskInfo -TaskName $TaskName -ErrorAction SilentlyContinue
    Write-Host "Task: $TaskName" -ForegroundColor Green
    Write-Host "  State: $($task.State)" -ForegroundColor Gray
    if ($taskInfo) {
        Write-Host "  LastRun: $($taskInfo.LastRunTime)" -ForegroundColor Gray
        Write-Host "  LastResult: $($taskInfo.LastTaskResult)" -ForegroundColor Gray
        Write-Host "  NextRun: $($taskInfo.NextRunTime)" -ForegroundColor Gray
    }
    exit 0
}

if ($Remove) {
    if ($DryRun) {
        Write-Host "Dry-run: would remove scheduled task '$TaskName'" -ForegroundColor DarkGray
        exit 0
    }

    $existing = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
    if ($existing) {
        try {
            Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
            Write-Host "Removed task: $TaskName" -ForegroundColor Green
        } catch {
            Remove-WithSchTasks -Name $TaskName
            Write-Host "Removed task via schtasks: $TaskName" -ForegroundColor Green
        }
        exit 0
    }

    try {
        Remove-WithSchTasks -Name $TaskName
        Write-Host "Removed task via schtasks: $TaskName" -ForegroundColor Green
    } catch {
        Write-Host "Task not found: $TaskName" -ForegroundColor Yellow
    }
    exit 0
}

$hostExe = Resolve-PowerShellHost
$hostToken = Resolve-PowerShellHostToken
$runnerArgs = Build-RunnerArgs
$taskCommand = "`"$hostExe`" $runnerArgs"
$schtasksCommand = "$hostToken $runnerArgs"

if ($DryRun) {
    Write-Host "Dry-run: scheduler install plan" -ForegroundColor Cyan
    Write-Host "  TaskName: $TaskName" -ForegroundColor Gray
    Write-Host "  Mode: $Mode" -ForegroundColor Gray
    Write-Host "  Profiles: $Profiles" -ForegroundColor Gray
    Write-Host "  EveryMinutes: $EveryMinutes" -ForegroundColor Gray
    Write-Host "  AtLogon: $AtLogon" -ForegroundColor Gray
    Write-Host "  Runner: $runnerScript" -ForegroundColor Gray
    Write-Host "  Command: $taskCommand" -ForegroundColor Gray
    Write-Host "  SchtasksCommand: $schtasksCommand" -ForegroundColor Gray
    exit 0
}

$action = New-ScheduledTaskAction -Execute $hostExe -Argument $runnerArgs -WorkingDirectory $projectRoot

$triggers = @()
$startAt = (Get-Date).AddMinutes(1)
$repetitionDuration = New-TimeSpan -Days 3650
$intervalTrigger = New-ScheduledTaskTrigger -Once -At $startAt -RepetitionInterval (New-TimeSpan -Minutes $EveryMinutes) -RepetitionDuration $repetitionDuration
$triggers += $intervalTrigger
if ($AtLogon) {
    $triggers += (New-ScheduledTaskTrigger -AtLogOn)
}

$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
$currentUser = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
$principal = New-ScheduledTaskPrincipal -UserId $currentUser -LogonType Interactive -RunLevel Limited

$task = New-ScheduledTask -Action $action -Trigger $triggers -Settings $settings -Principal $principal
$installedVia = "Register-ScheduledTask"
try {
    Register-ScheduledTask -TaskName $TaskName -InputObject $task -Force | Out-Null
} catch {
    Register-WithSchTasks -Name $TaskName -CommandLine $schtasksCommand -EveryMinutes $EveryMinutes -AtLogon:$AtLogon
    $installedVia = "schtasks"
}

Write-Host "Installed task: $TaskName" -ForegroundColor Green
Write-Host "Install method: $installedVia" -ForegroundColor DarkGray
Write-Host "Command: $taskCommand" -ForegroundColor DarkGray
if ($installedVia -eq "schtasks") {
    Write-Host "Schtasks command: $schtasksCommand" -ForegroundColor DarkGray
}
if ($RunNow) {
    try {
        Start-ScheduledTask -TaskName $TaskName
    } catch {
        Start-WithSchTasks -Name $TaskName
    }
    Write-Host "Task started: $TaskName" -ForegroundColor Green
}
