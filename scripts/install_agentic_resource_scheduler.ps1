param(
    [string]$TaskName = "AAS_AgenticResourceMode_Logon",
    [ValidateSet("coding", "heavy-local-inference", "cloud-first", "auto")]
    [string]$SessionProfile,
    [ValidateSet("lean", "balanced", "quality")]
    [string]$Profile = "lean",
    [string]$FallbackModel = "gpt-4o-mini",
    [switch]$NoRgGovernor,
    [switch]$NoLmMemoryGuard,
    [int]$LmMemoryGuardThreshold = 80,
    [int]$LmMemoryGuardCriticalThreshold = 90,
    [int]$LmMemoryGuardPollSec = 45,
    [switch]$ContinuousAdaptiveWatch,
    [int]$AutoWatchPollSeconds = 300,
    [bool]$AutoWatchAdaptivePolling = $true,
    [int]$AutoWatchMinPollSeconds = 90,
    [int]$AutoWatchMaxPollSeconds = 600,
    [double]$AutoWatchPressureCpuPct = 75,
    [double]$AutoWatchPressureMemoryPct = 80,
    [double]$AutoWatchPressureGpuOffloadIntent = 70,
    [bool]$AutoWatchAutoTunePressureThresholds = $true,
    [int]$AutoWatchAutoTuneWindowSamples = 24,
    [int]$AutoWatchAutoTuneMinSamples = 6,
    [int]$AutoWatchAutoTuneHistoryRetainSamples = 240,
    [int]$AutoWatchAutoTuneWarmupPollSeconds = 180,
    [double]$AutoWatchAutoTuneCpuSlackPct = 8,
    [double]$AutoWatchAutoTuneMemorySlackPct = 5,
    [double]$AutoWatchAutoTuneIntentSlackPct = 10,
    [double]$AutoWatchAutoTuneCpuMinPct = 65,
    [double]$AutoWatchAutoTuneCpuMaxPct = 95,
    [double]$AutoWatchAutoTuneMemoryMinPct = 72,
    [double]$AutoWatchAutoTuneMemoryMaxPct = 94,
    [double]$AutoWatchAutoTuneIntentMinPct = 50,
    [double]$AutoWatchAutoTuneIntentMaxPct = 95,
    [int]$AutoWatchMaxLogMB = 25,
    [int]$AutoWatchMaxLogBackups = 4,
    [int]$AutoWatchMaxLogBackupAgeDays = 7,
    [bool]$AutoWatchAutoHeal = $true,
    [int]$AutoWatchGuardPollSeconds = 30,
    [int]$AutoWatchMinSwitchMinutes = 20,
    [int]$AutoWatchTop = 8,
    [switch]$Persist,
    [switch]$Remove,
    [switch]$RunNow,
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$projectRoot = Split-Path -Parent $scriptDir
$modeScript = Join-Path $projectRoot "scripts\apply_agentic_resource_mode.ps1"
$sessionScript = Join-Path $projectRoot "scripts\agentic_session_profile.ps1"
$autoScript = Join-Path $projectRoot "scripts\agentic_auto_profile.ps1"
$autoWatchManagerScript = Join-Path $projectRoot "scripts\agentic_auto_watch_manager.ps1"
$startupFolder = [Environment]::GetFolderPath("Startup")
$startupCmdPath = Join-Path $startupFolder "AAS_AgenticResourceMode_Logon.cmd"

if (-not (Test-Path $modeScript)) {
    throw "Resource mode script not found: $modeScript"
}
if ($SessionProfile -and -not (Test-Path $sessionScript)) {
    throw "Session profile script not found: $sessionScript"
}
if ($SessionProfile -eq "auto" -and -not (Test-Path $autoScript)) {
    throw "Auto profile script not found: $autoScript"
}
if ($SessionProfile -eq "auto" -and $ContinuousAdaptiveWatch -and -not (Test-Path $autoWatchManagerScript)) {
    throw "Auto watch manager script not found: $autoWatchManagerScript"
}
if ($ContinuousAdaptiveWatch -and $SessionProfile -ne "auto") {
    throw "-ContinuousAdaptiveWatch requires -SessionProfile auto"
}
if ($AutoWatchPollSeconds -lt 15) {
    throw "AutoWatchPollSeconds must be at least 15"
}
if ($AutoWatchMinPollSeconds -lt 15) {
    throw "AutoWatchMinPollSeconds must be at least 15"
}
if ($AutoWatchMaxPollSeconds -lt $AutoWatchMinPollSeconds) {
    throw "AutoWatchMaxPollSeconds must be >= AutoWatchMinPollSeconds"
}
if ($AutoWatchAutoTuneWindowSamples -lt 3) {
    throw "AutoWatchAutoTuneWindowSamples must be at least 3"
}
if ($AutoWatchAutoTuneMinSamples -lt 3) {
    throw "AutoWatchAutoTuneMinSamples must be at least 3"
}
if ($AutoWatchAutoTuneMinSamples -gt $AutoWatchAutoTuneWindowSamples) {
    throw "AutoWatchAutoTuneMinSamples must be <= AutoWatchAutoTuneWindowSamples"
}
if ($AutoWatchAutoTuneHistoryRetainSamples -lt $AutoWatchAutoTuneWindowSamples) {
    throw "AutoWatchAutoTuneHistoryRetainSamples must be >= AutoWatchAutoTuneWindowSamples"
}
if ($AutoWatchAutoTuneWarmupPollSeconds -lt $AutoWatchMinPollSeconds -or $AutoWatchAutoTuneWarmupPollSeconds -gt $AutoWatchMaxPollSeconds) {
    throw "AutoWatchAutoTuneWarmupPollSeconds must be within [AutoWatchMinPollSeconds, AutoWatchMaxPollSeconds]"
}
if ($AutoWatchMaxLogMB -lt 1) {
    throw "AutoWatchMaxLogMB must be at least 1"
}
if ($AutoWatchMaxLogBackups -lt 0) {
    throw "AutoWatchMaxLogBackups must be >= 0"
}
if ($AutoWatchMaxLogBackupAgeDays -lt 1) {
    throw "AutoWatchMaxLogBackupAgeDays must be at least 1"
}
if ($AutoWatchGuardPollSeconds -lt 10) {
    throw "AutoWatchGuardPollSeconds must be at least 10"
}
if ($AutoWatchMinSwitchMinutes -lt 0) {
    throw "AutoWatchMinSwitchMinutes must be >= 0"
}
if ($AutoWatchTop -lt 3) {
    throw "AutoWatchTop must be at least 3"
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

function Register-WithSchTasks {
    param(
        [string]$Name,
        [string]$CommandLine
    )

    & schtasks /Create /SC ONLOGON /TN $Name /TR $CommandLine /RL LIMITED /F | Out-Null
    if ($LASTEXITCODE -ne 0) {
        throw "schtasks create failed for task '$Name'"
    }
}

function Install-StartupCommand {
    param([string]$CommandLine)

    $content = @(
        "@echo off",
        "setlocal",
        $CommandLine,
        "endlocal"
    ) -join "`r`n"

    New-Item -ItemType Directory -Path $startupFolder -Force | Out-Null
    $content | Out-File -FilePath $startupCmdPath -Encoding ascii -Force
}

function Remove-StartupCommand {
    if (Test-Path $startupCmdPath) {
        Remove-Item $startupCmdPath -Force -ErrorAction SilentlyContinue
    }
}

function Remove-WithSchTasks {
    param([string]$Name)

    & schtasks /Delete /TN $Name /F | Out-Null
    if ($LASTEXITCODE -ne 0) {
        throw "schtasks delete failed for task '$Name'"
    }
}

function Start-WithSchTasks {
    param([string]$Name)

    & schtasks /Run /TN $Name | Out-Null
    if ($LASTEXITCODE -ne 0) {
        throw "schtasks run failed for task '$Name'"
    }
}

if ($Remove) {
    if ($DryRun) {
        Write-Host "Dry-run: would remove scheduled task '$TaskName'" -ForegroundColor DarkGray
        exit 0
    }

    $existing = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
    if (-not $existing) {
        try {
            Remove-WithSchTasks -Name $TaskName
            Write-Host "Removed task via schtasks: $TaskName" -ForegroundColor Green
        } catch {
            Write-Host "Task not found: $TaskName" -ForegroundColor Yellow
        }
        Remove-StartupCommand
        exit 0
    }

    try {
        Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
        Write-Host "Removed task: $TaskName" -ForegroundColor Green
    } catch {
        Remove-WithSchTasks -Name $TaskName
        Write-Host "Removed task via schtasks: $TaskName" -ForegroundColor Green
    }
    Remove-StartupCommand
    exit 0
}

$hostExe = Resolve-PowerShellHost

$targetScript = $modeScript
$arguments = @(
    "-NoProfile",
    "-ExecutionPolicy", "Bypass"
)

if ($SessionProfile) {
    if ($SessionProfile -eq "auto") {
        if ($ContinuousAdaptiveWatch) {
            $targetScript = $autoWatchManagerScript
            $arguments += @(
                "-File", "`"$targetScript`"",
                "-Start",
                "-PollSeconds", "$AutoWatchPollSeconds",
                "-AdaptivePolling:$AutoWatchAdaptivePolling",
                "-MinPollSeconds", "$AutoWatchMinPollSeconds",
                "-MaxPollSeconds", "$AutoWatchMaxPollSeconds",
                "-PressureCpuPct", "$AutoWatchPressureCpuPct",
                "-PressureMemoryPct", "$AutoWatchPressureMemoryPct",
                "-PressureGpuOffloadIntent", "$AutoWatchPressureGpuOffloadIntent",
                "-AutoTunePressureThresholds:$AutoWatchAutoTunePressureThresholds",
                "-AutoTuneWindowSamples", "$AutoWatchAutoTuneWindowSamples",
                "-AutoTuneMinSamples", "$AutoWatchAutoTuneMinSamples",
                "-AutoTuneHistoryRetainSamples", "$AutoWatchAutoTuneHistoryRetainSamples",
                "-AutoTuneWarmupPollSeconds", "$AutoWatchAutoTuneWarmupPollSeconds",
                "-AutoTuneCpuSlackPct", "$AutoWatchAutoTuneCpuSlackPct",
                "-AutoTuneMemorySlackPct", "$AutoWatchAutoTuneMemorySlackPct",
                "-AutoTuneIntentSlackPct", "$AutoWatchAutoTuneIntentSlackPct",
                "-AutoTuneCpuMinPct", "$AutoWatchAutoTuneCpuMinPct",
                "-AutoTuneCpuMaxPct", "$AutoWatchAutoTuneCpuMaxPct",
                "-AutoTuneMemoryMinPct", "$AutoWatchAutoTuneMemoryMinPct",
                "-AutoTuneMemoryMaxPct", "$AutoWatchAutoTuneMemoryMaxPct",
                "-AutoTuneIntentMinPct", "$AutoWatchAutoTuneIntentMinPct",
                "-AutoTuneIntentMaxPct", "$AutoWatchAutoTuneIntentMaxPct",
                "-MaxLogMB", "$AutoWatchMaxLogMB",
                "-MaxLogBackups", "$AutoWatchMaxLogBackups",
                "-MaxLogBackupAgeDays", "$AutoWatchMaxLogBackupAgeDays",
                "-AutoHeal:$AutoWatchAutoHeal",
                "-GuardPollSeconds", "$AutoWatchGuardPollSeconds",
                "-MinSwitchMinutes", "$AutoWatchMinSwitchMinutes",
                "-Top", "$AutoWatchTop",
                "-FallbackModel", "`"$FallbackModel`""
            )
        } else {
            $targetScript = $autoScript
            $arguments += @(
                "-File", "`"$targetScript`"",
                "-FallbackModel", "`"$FallbackModel`""
            )
        }
    } else {
        $targetScript = $sessionScript
        $arguments += @(
            "-File", "`"$targetScript`"",
            "-SessionProfile", $SessionProfile,
            "-FallbackModel", "`"$FallbackModel`""
        )
    }
    if ($Persist) {
        $arguments += "-Persist"
    }
} else {
    $arguments += @(
        "-File", "`"$targetScript`"",
        "-Profile", $Profile,
        "-FallbackModel", "`"$FallbackModel`""
    )

    if ($NoRgGovernor) {
        $arguments += "-NoRgGovernor"
    }
    if ($NoLmMemoryGuard) {
        $arguments += "-NoLmMemoryGuard"
    }
    $arguments += @("-LmMemoryGuardThreshold", "$LmMemoryGuardThreshold")
    $arguments += @("-LmMemoryGuardCriticalThreshold", "$LmMemoryGuardCriticalThreshold")
    $arguments += @("-LmMemoryGuardPollSec", "$LmMemoryGuardPollSec")
    if ($Persist) {
        $arguments += "-Persist"
    }
}

$argumentLine = $arguments -join " "
$taskCommand = "`"$hostExe`" $argumentLine"

if ($DryRun) {
    Write-Host "Dry-run: scheduled task plan" -ForegroundColor Cyan
    Write-Host "  Name: $TaskName" -ForegroundColor Gray
    Write-Host "  Host: $hostExe" -ForegroundColor Gray
    Write-Host "  Args: $argumentLine" -ForegroundColor Gray
    Write-Host "  Trigger: At logon" -ForegroundColor Gray
    exit 0
}

$action = New-ScheduledTaskAction -Execute $hostExe -Argument $argumentLine -WorkingDirectory $projectRoot
$trigger = New-ScheduledTaskTrigger -AtLogOn
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 30)
$currentUser = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
$principal = New-ScheduledTaskPrincipal -UserId $currentUser -LogonType Interactive -RunLevel Limited

$task = New-ScheduledTask -Action $action -Trigger $trigger -Settings $settings -Principal $principal
$installedVia = "Register-ScheduledTask"
try {
    Register-ScheduledTask -TaskName $TaskName -InputObject $task -Force -ErrorAction Stop | Out-Null
} catch {
    $canUseSchTasks = $taskCommand.Length -le 261
    if ($canUseSchTasks) {
        try {
            Register-WithSchTasks -Name $TaskName -CommandLine $taskCommand
            $installedVia = "schtasks"
        } catch {
            Install-StartupCommand -CommandLine $taskCommand
            $installedVia = "startup-folder"
        }
    } else {
        Install-StartupCommand -CommandLine $taskCommand
        $installedVia = "startup-folder"
    }
}

Write-Host "Installed auto-apply entry: $TaskName" -ForegroundColor Green
Write-Host "Install method: $installedVia" -ForegroundColor DarkGray
Write-Host "Command: $hostExe $argumentLine" -ForegroundColor DarkGray
if ($installedVia -eq "startup-folder") {
    Write-Host "Startup command file: $startupCmdPath" -ForegroundColor DarkGray
}

if ($RunNow) {
    if ($installedVia -eq "startup-folder") {
        Start-Process -FilePath "cmd.exe" -ArgumentList "/c", "`"$startupCmdPath`"" -WindowStyle Hidden
    } else {
        try {
            Start-ScheduledTask -TaskName $TaskName
        } catch {
            Start-WithSchTasks -Name $TaskName
        }
    }
    Write-Host "Task started: $TaskName" -ForegroundColor Green
}
