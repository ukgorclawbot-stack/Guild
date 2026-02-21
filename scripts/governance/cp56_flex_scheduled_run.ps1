param(
    [ValidateSet("loop", "matrix")]
    [string]$Mode = "matrix",
    [ValidateSet("steady", "aggressive", "observe", "cp5-guard", "cp6-pulse", "dispatch-only")]
    [string]$Profile = "steady",
    [string]$Profiles = "steady,observe,cp6-pulse",
    [int]$Iterations = 1,
    [int]$SleepSec = 0,
    [int]$IterationsPerProfile = 1,
    [int]$SleepBetweenProfilesSec = 10,
    [switch]$ContinueOnError,
    [switch]$NoStrictBeforeCollector,
    [switch]$SkipStrictBaseline,
    [switch]$SkipPostVerify,
    [switch]$DryRun,
    [switch]$PreferWslBash,
    [int]$MaxLogMB = 15,
    [int]$MaxLogBackups = 6
)

$ErrorActionPreference = "Stop"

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
if ($MaxLogMB -lt 1) {
    throw "MaxLogMB must be >= 1"
}
if ($MaxLogBackups -lt 0) {
    throw "MaxLogBackups must be >= 0"
}

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$projectRoot = Split-Path -Parent (Split-Path -Parent $scriptDir)
$loopScript = Join-Path $scriptDir "cp56_flex_loop.sh"
$matrixScript = Join-Path $scriptDir "cp56_flex_matrix.sh"
$logDir = Join-Path $projectRoot "artifacts\automation"
$logPath = Join-Path $logDir "cp56_flex_scheduler.log"
$latestNonZeroPath = Join-Path $logDir "cp56_flex_scheduler_latest_nonzero.json"
$runStamp = Get-Date -Format "yyyyMMdd_HHmmss"
$runLogPath = Join-Path $logDir ("cp56_flex_scheduler_{0}_{1}.log" -f $runStamp, $PID)

if (-not (Test-Path $loopScript)) {
    throw "Missing script: $loopScript"
}
if (-not (Test-Path $matrixScript)) {
    throw "Missing script: $matrixScript"
}

function Resolve-BashHost {
    $preferWslBashEffective = [bool]$PreferWslBash
    if (-not $preferWslBashEffective) {
        $preferRaw = [string]($env:AAS_CP56_PREFER_WSL_BASH)
        if (-not [string]::IsNullOrWhiteSpace($preferRaw)) {
            $prefer = $preferRaw.Trim().ToLowerInvariant()
            $preferWslBashEffective = @("1", "true", "yes", "on") -contains $prefer
        }
    }

    $candidates = @()
    if ($preferWslBashEffective) {
        $candidates += @(
            "C:\Windows\System32\bash.exe",
            "C:\Program Files\Git\bin\bash.exe",
            "C:\Program Files\Git\usr\bin\bash.exe",
            "bash.exe",
            "bash"
        )
    } else {
        $candidates += @(
            "C:\Program Files\Git\bin\bash.exe",
            "C:\Program Files\Git\usr\bin\bash.exe",
            "bash.exe",
            "bash",
            "C:\Windows\System32\bash.exe"
        )
    }

    foreach ($candidate in $candidates) {
        $cmd = Get-Command $candidate -ErrorAction SilentlyContinue
        if ($cmd) {
            return $cmd.Source
        }
        if (Test-Path $candidate) {
            return (Resolve-Path -LiteralPath $candidate).Path
        }
    }

    throw "No bash executable found (bash.exe/Git Bash)."
}

function Convert-RepoPathForBash {
    param(
        [string]$Path,
        [string]$BashHost
    )

    $normalized = ($Path -replace '\\', '/')

    if ($BashHost -match 'System32\\bash\.exe$') {
        if ($normalized -match '^([A-Za-z]):/(.*)$') {
            $drive = $matches[1].ToLowerInvariant()
            $rest = $matches[2]
            return "/mnt/$drive/$rest"
        }
    }

    return $normalized
}

function Rotate-Log {
    param(
        [string]$Path,
        [int]$MaxMb,
        [int]$MaxBackups
    )

    if (-not (Test-Path $Path)) {
        return
    }

    $item = Get-Item $Path -ErrorAction SilentlyContinue
    if (-not $item) {
        return
    }

    $sizeMb = [math]::Round(($item.Length / 1MB), 2)
    if ($sizeMb -lt $MaxMb) {
        return
    }

    if ($MaxBackups -eq 0) {
        Remove-Item $Path -Force -ErrorAction SilentlyContinue
        return
    }

    $oldest = "$Path.$MaxBackups"
    if (Test-Path $oldest) {
        Remove-Item $oldest -Force -ErrorAction SilentlyContinue
    }

    for ($i = $MaxBackups - 1; $i -ge 1; $i--) {
        $src = "$Path.$i"
        $dst = "$Path." + ($i + 1)
        if (Test-Path $src) {
            Move-Item $src $dst -Force -ErrorAction SilentlyContinue
        }
    }

    Move-Item $Path "$Path.1" -Force -ErrorAction SilentlyContinue
}

function Write-IndexLog {
    param([string]$Line)

    for ($i = 0; $i -lt 20; $i++) {
        try {
            Add-Content -Path $logPath -Value $Line -Encoding ascii -ErrorAction Stop
            return
        } catch {
            Start-Sleep -Milliseconds 100
        }
    }
}

function Write-LatestNonZeroSummary {
    param(
        [int]$ExitCode
    )

    if ($ExitCode -eq 0) {
        return
    }

    $hint = ""
    if (Test-Path $runLogPath) {
        $firstLine = Get-Content -Path $runLogPath -ErrorAction SilentlyContinue |
            Where-Object { -not [string]::IsNullOrWhiteSpace($_) } |
            Select-Object -First 1
        if ($firstLine) {
            $hint = [string]$firstLine
        }
    }

    $payload = [ordered]@{
        generatedUtc = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
        mode = $Mode
        command = $scriptCommand
        exitCode = $ExitCode
        runLog = $runLogPath
        firstNonEmptyLogLine = $hint
    }

    ($payload | ConvertTo-Json -Depth 5) | Out-File -FilePath $latestNonZeroPath -Encoding utf8 -Force
    Write-IndexLog ("[{0}] latest_nonzero_summary: {1}" -f (Get-Date -Format s), $latestNonZeroPath)
}

New-Item -ItemType Directory -Path $logDir -Force | Out-Null
Rotate-Log -Path $logPath -MaxMb $MaxLogMB -MaxBackups $MaxLogBackups

$bashHost = Resolve-BashHost
$repoBashPath = Convert-RepoPathForBash -Path $projectRoot -BashHost $bashHost
$quotedRoot = "'" + $repoBashPath + "'"

$scriptCommand = ""
if ($Mode -eq "loop") {
    $scriptCommand = "bash scripts/governance/cp56_flex_loop.sh --profile $Profile --iterations $Iterations --sleep-sec $SleepSec"
} else {
    $scriptCommand = "bash scripts/governance/cp56_flex_matrix.sh --profiles '$Profiles' --iterations-per-profile $IterationsPerProfile --sleep-sec $SleepBetweenProfilesSec"
}

if ($ContinueOnError) {
    $scriptCommand += " --continue-on-error"
}
if ($NoStrictBeforeCollector) {
    $scriptCommand += " --no-cp6-strict-before-collector"
}
if ($SkipStrictBaseline) {
    $scriptCommand += " --skip-strict-baseline"
}
if ($SkipPostVerify) {
    $scriptCommand += " --skip-post-verify"
}
if ($DryRun) {
    $scriptCommand += " --dry-run --print-plan"
}

$bashCommand = "cd $quotedRoot && $scriptCommand"

Write-IndexLog ("[{0}] cp56-scheduler start mode={1}" -f (Get-Date -Format s), $Mode)
Write-IndexLog ("[{0}] bash_host: {1}" -f (Get-Date -Format s), $bashHost)
Write-IndexLog ("[{0}] repo_bash_path: {1}" -f (Get-Date -Format s), $repoBashPath)
Write-IndexLog ("[{0}] command: {1}" -f (Get-Date -Format s), $scriptCommand)
Write-IndexLog ("[{0}] run_log: {1}" -f (Get-Date -Format s), $runLogPath)

$previousErrorActionPreference = $ErrorActionPreference
$ErrorActionPreference = "Continue"
$exitCode = 1
$stderrPath = "$runLogPath.stderr"
try {
    if (Test-Path $stderrPath) {
        Remove-Item -Path $stderrPath -Force -ErrorAction SilentlyContinue
    }

    $proc = Start-Process `
        -FilePath $bashHost `
        -ArgumentList @("-lc", $bashCommand) `
        -NoNewWindow `
        -Wait `
        -PassThru `
        -RedirectStandardOutput $runLogPath `
        -RedirectStandardError $stderrPath

    if ($proc -and $null -ne $proc.ExitCode) {
        $exitCode = [int]$proc.ExitCode
    }

    if (Test-Path $stderrPath) {
        Get-Content -Path $stderrPath -ErrorAction SilentlyContinue |
            Out-File -FilePath $runLogPath -Append -Encoding ascii
        Remove-Item -Path $stderrPath -Force -ErrorAction SilentlyContinue
    }
} catch {
    $exitCode = 1
    ($_ | Out-String) | Out-File -FilePath $runLogPath -Append -Encoding ascii
    if (Test-Path $stderrPath) {
        Get-Content -Path $stderrPath -ErrorAction SilentlyContinue |
            Out-File -FilePath $runLogPath -Append -Encoding ascii
        Remove-Item -Path $stderrPath -Force -ErrorAction SilentlyContinue
    }
} finally {
    $ErrorActionPreference = $previousErrorActionPreference
}

Write-LatestNonZeroSummary -ExitCode $exitCode
Write-IndexLog ("[{0}] cp56-scheduler done exit={1}" -f (Get-Date -Format s), $exitCode)
exit $exitCode
