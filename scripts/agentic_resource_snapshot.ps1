param(
    [int]$Top = 10,
    [string]$OutputPath,
    [int]$ExternalCommandTimeoutSec = 5,
    [int]$CimTimeoutSec = 5,
    [switch]$Quiet
)

$ErrorActionPreference = "Stop"

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$projectRoot = Split-Path -Parent $scriptDir
$traceEnabled = ($env:AAS_SNAPSHOT_TRACE -eq "1")

function Write-TraceStep {
    param([string]$Message)
    if ($traceEnabled) {
        Write-Host "[trace] $Message" -ForegroundColor DarkGray
    }
}

if (-not $OutputPath) {
    $stamp = Get-Date -Format "yyyyMMdd_HHmmss"
    $OutputPath = Join-Path $projectRoot "artifacts\diagnostics\agentic_resource_snapshot_$stamp.json"
}

function Get-GpuMetrics {
    $nvidiaSmi = Get-Command nvidia-smi -ErrorAction SilentlyContinue
    if (-not $nvidiaSmi) {
        return @()
    }

    $result = Invoke-ExternalCommandWithTimeout `
        -FilePath $nvidiaSmi.Source `
        -Arguments @("--query-gpu=name,utilization.gpu,memory.used,memory.total", "--format=csv,noheader,nounits") `
        -TimeoutSec $ExternalCommandTimeoutSec
    if (-not $result -or $result.ExitCode -ne 0 -or [string]::IsNullOrWhiteSpace($result.StdOut)) {
        return @()
    }

    $rows = @()
    foreach ($line in ($result.StdOut -split "`r?`n")) {
        if ([string]::IsNullOrWhiteSpace($line)) {
            continue
        }

        $parts = $line -split ","
        if ($parts.Count -lt 4) {
            continue
        }

        $util = 0.0
        $memUsed = 0.0
        $memTotal = 0.0
        if (-not [double]::TryParse($parts[1].Trim(), [ref]$util)) {
            continue
        }
        if (-not [double]::TryParse($parts[2].Trim(), [ref]$memUsed)) {
            continue
        }
        if (-not [double]::TryParse($parts[3].Trim(), [ref]$memTotal)) {
            continue
        }

        $rows += [pscustomobject]@{
            name = $parts[0].Trim()
            util_percent = [math]::Round($util, 2)
            memory_used_mb = [math]::Round($memUsed, 2)
            memory_total_mb = [math]::Round($memTotal, 2)
            memory_percent = if ($memTotal -gt 0) { [math]::Round(($memUsed / $memTotal) * 100, 2) } else { 0 }
        }
    }

    return $rows
}

function Invoke-CimQuery {
    param(
        [string]$ClassName,
        [string]$Filter
    )

    try {
        $params = @{
            ClassName = $ClassName
            ErrorAction = "Stop"
            OperationTimeoutSec = $CimTimeoutSec
        }
        if ($Filter) {
            $params["Filter"] = $Filter
        }
        return Get-CimInstance @params
    } catch {
        return $null
    }
}

function Invoke-ExternalCommandWithTimeout {
    param(
        [string]$FilePath,
        [string[]]$Arguments,
        [int]$TimeoutSec = 5
    )

    $stdoutPath = [System.IO.Path]::GetTempFileName()
    $stderrPath = [System.IO.Path]::GetTempFileName()

    try {
        $escaped = @()
        foreach ($arg in $Arguments) {
            if ($null -eq $arg) {
                continue
            }
            $text = [string]$arg
            if ($text -match '[\s"]') {
                $text = '"' + ($text.Replace('"', '\"')) + '"'
            }
            $escaped += $text
        }
        $argumentLine = ($escaped -join " ")

        $proc = Start-Process `
            -FilePath $FilePath `
            -ArgumentList $argumentLine `
            -NoNewWindow `
            -PassThru `
            -RedirectStandardOutput $stdoutPath `
            -RedirectStandardError $stderrPath `
            -ErrorAction Stop

        if (-not $proc.WaitForExit($TimeoutSec * 1000)) {
            try {
                $proc.Kill()
            } catch {
            }
            return $null
        }

        $stdout = Get-Content -LiteralPath $stdoutPath -Raw -ErrorAction SilentlyContinue
        $stderr = Get-Content -LiteralPath $stderrPath -Raw -ErrorAction SilentlyContinue

        return [pscustomobject]@{
            ExitCode = [int]$proc.ExitCode
            StdOut = $stdout
            StdErr = $stderr
        }
    } catch {
        return $null
    } finally {
        Remove-Item -LiteralPath $stdoutPath -ErrorAction SilentlyContinue
        Remove-Item -LiteralPath $stderrPath -ErrorAction SilentlyContinue
    }
}

function Get-LmStudioLoadedModels {
    $lms = Get-Command lms -ErrorAction SilentlyContinue
    if (-not $lms) {
        return @()
    }

    try {
        $result = Invoke-ExternalCommandWithTimeout -FilePath $lms.Source -Arguments @("ps", "--json") -TimeoutSec $ExternalCommandTimeoutSec
        if (-not $result -or $result.ExitCode -ne 0 -or [string]::IsNullOrWhiteSpace($result.StdOut)) {
            return @()
        }
        $parsed = $result.StdOut | ConvertFrom-Json
        if ($parsed -is [System.Array]) {
            return $parsed
        }
        if ($null -eq $parsed) {
            return @()
        }
        return @($parsed)
    } catch {
        return @()
    }
}

function Get-DeveloperActivity {
    $rows = @()

    $perf = Invoke-CimQuery -ClassName "Win32_PerfFormattedData_PerfProc_Process"
    if (-not $perf) {
        return [pscustomobject]@{
            ide_cpu_percent = 0.0
            active_processes = @()
        }
    }

    foreach ($p in $perf) {
        $name = [string]$p.Name
        if (-not $name) {
            continue
        }

        if ($name -notmatch '^(Code|Code - Insiders|Kiro|Cursor|opencode-cli)$') {
            continue
        }

        $cpu = 0.0
        if (-not [double]::TryParse([string]$p.PercentProcessorTime, [ref]$cpu)) {
            continue
        }

        $rows += [pscustomobject]@{
            process = $name
            pid = [int]$p.IDProcess
            cpu_percent = [math]::Round($cpu, 2)
        }
    }

    $ideCpu = 0.0
    if ($rows.Count -gt 0) {
        $ideCpu = [double](($rows | Measure-Object -Property cpu_percent -Sum).Sum)
    }

    return [pscustomobject]@{
        ide_cpu_percent = [math]::Round($ideCpu, 2)
        active_processes = $rows
    }
}

function Read-ScalarTextFile {
    param([string]$Path)

    if (-not (Test-Path -LiteralPath $Path)) {
        return $null
    }

    try {
        $raw = Get-Content -LiteralPath $Path -Raw -ErrorAction Stop
    } catch {
        return $null
    }

    if ($null -eq $raw) {
        return $null
    }

    $normalized = ("" + $raw).Trim()
    if ([string]::IsNullOrWhiteSpace($normalized)) {
        return $null
    }

    return $normalized
}

Write-TraceStep "collecting cpu metrics"
$cpuLoad = 0.0
try {
    $cpuSamples = Invoke-CimQuery -ClassName "Win32_Processor"
    if ($cpuSamples) {
        $cpuSamples = $cpuSamples | Measure-Object -Property LoadPercentage -Average
    }
    if ($cpuSamples.Average -ne $null) {
        $cpuLoad = [math]::Round($cpuSamples.Average, 2)
    }
} catch {
    $cpuLoad = 0.0
}

Write-TraceStep "collecting os memory metrics"
$os = Invoke-CimQuery -ClassName "Win32_OperatingSystem"
$totalMemMb = if ($os.TotalVisibleMemorySize) { [math]::Round($os.TotalVisibleMemorySize / 1024, 2) } else { 0 }
$freeMemMb = if ($os.FreePhysicalMemory) { [math]::Round($os.FreePhysicalMemory / 1024, 2) } else { 0 }
$usedMemMb = [math]::Round($totalMemMb - $freeMemMb, 2)
$memPct = if ($totalMemMb -gt 0) { [math]::Round(($usedMemMb / $totalMemMb) * 100, 2) } else { 0 }

Write-TraceStep "collecting process cpu list"
$allProcs = Get-Process | Sort-Object -Property CPU -Descending
$topCpu = $allProcs |
    Select-Object -First $Top Id, ProcessName, CPU, @{Name = "WorkingSetMB"; Expression = { [math]::Round($_.WorkingSet64 / 1MB, 2) }}

Write-TraceStep "collecting process memory list"
$topRam = Get-Process |
    Sort-Object -Property WorkingSet64 -Descending |
    Select-Object -First $Top Id, ProcessName, @{Name = "WorkingSetMB"; Expression = { [math]::Round($_.WorkingSet64 / 1MB, 2) }}, CPU

Write-TraceStep "collecting rg process ancestry"
$rgProcs = Invoke-CimQuery -ClassName "Win32_Process" -Filter "Name='rg.exe'"
$rgRows = @()
foreach ($p in $rgProcs) {
    $parentName = $null
    if ($p.ParentProcessId) {
        $parent = Invoke-CimQuery -ClassName "Win32_Process" -Filter "ProcessId=$($p.ParentProcessId)"
        if ($parent) {
            $parentName = $parent.Name
        }
    }

    $rgRows += [pscustomobject]@{
        pid = $p.ProcessId
        parent_pid = $p.ParentProcessId
        parent = $parentName
        command_line = $p.CommandLine
    }
}

Write-TraceStep "collecting gpu metrics"
$gpus = @(Get-GpuMetrics)
Write-TraceStep "collecting lmstudio model list"
$loadedModels = @(Get-LmStudioLoadedModels)
Write-TraceStep "collecting developer activity"
$developerActivity = Get-DeveloperActivity
$rgGovernorPidPath = Join-Path $projectRoot "artifacts\rg_governor.pid"
$lmGuardPidPath = Join-Path $projectRoot "artifacts\lm_memory_guard.pid"

$rgGovernorPid = Read-ScalarTextFile -Path $rgGovernorPidPath
$lmGuardPid = Read-ScalarTextFile -Path $lmGuardPidPath
$rgGovernorRunning = $false
$lmGuardRunning = $false

if ($rgGovernorPid) {
    $rgGovProc = Get-Process -Id $rgGovernorPid -ErrorAction SilentlyContinue
    $rgGovernorRunning = $null -ne $rgGovProc
}
if ($lmGuardPid) {
    $lmGuardProc = Get-Process -Id $lmGuardPid -ErrorAction SilentlyContinue
    $lmGuardRunning = $null -ne $lmGuardProc
}

Write-TraceStep "building snapshot payload"
$snapshot = [pscustomobject]@{
    timestamp = (Get-Date).ToString("s")
    system = [pscustomobject]@{
        cpu_percent = $cpuLoad
        memory_percent = $memPct
        memory_used_mb = $usedMemMb
        memory_total_mb = $totalMemMb
    }
    gpus = $gpus
    developer_activity = $developerActivity
    lmstudio = [pscustomobject]@{
        loaded_model_count = @($loadedModels).Count
        loaded_models = $loadedModels
    }
    guards = [pscustomobject]@{
        rg_governor_pid = $rgGovernorPid
        rg_governor_running = $rgGovernorRunning
        lm_memory_guard_pid = $lmGuardPid
        lm_memory_guard_running = $lmGuardRunning
    }
    rg = [pscustomobject]@{
        process_count = @($rgRows).Count
        processes = $rgRows
    }
    top_cpu_processes = $topCpu
    top_memory_processes = $topRam
}

$outDir = Split-Path -Parent $OutputPath
if ($outDir) {
    New-Item -ItemType Directory -Path $outDir -Force | Out-Null
}

Write-TraceStep "serializing snapshot json"
$json = $snapshot | ConvertTo-Json -Depth 8
Write-TraceStep "snapshot json serialized"
$utf8NoBom = New-Object System.Text.UTF8Encoding($false)

$outputFileName = Split-Path -Leaf $OutputPath
$tempOutputPath = if ($outDir) {
    Join-Path $outDir (".{0}.tmp.{1}" -f $outputFileName, $PID)
} else {
    "{0}.tmp.{1}" -f $OutputPath, $PID
}

try {
    [System.IO.File]::WriteAllText($tempOutputPath, $json, $utf8NoBom)
    Move-Item -LiteralPath $tempOutputPath -Destination $OutputPath -Force
} finally {
    if (Test-Path -LiteralPath $tempOutputPath) {
        Remove-Item -LiteralPath $tempOutputPath -Force -ErrorAction SilentlyContinue
    }
}

Write-TraceStep "snapshot write complete"

if (-not $Quiet) {
    Write-Host "Snapshot written: $OutputPath" -ForegroundColor Green
    Write-Host "CPU: $cpuLoad%  MEM: $memPct% ($usedMemMb/$totalMemMb MB)  LM models: $(@($loadedModels).Count)  rg: $(@($rgRows).Count)" -ForegroundColor Cyan
}
