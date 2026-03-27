param(
    [int]$WatchSeconds = 0,
    [int]$PollMs = 250,
    [ValidateSet("Idle", "BelowNormal", "Normal")]
    [string]$Priority = "BelowNormal",
    [int]$MaxCores = 2,
    [string]$LogPath,
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"

if ($PollMs -lt 100) {
    throw "PollMs must be at least 100"
}

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path

$logicalCores = [Environment]::ProcessorCount
if ($MaxCores -lt 0) {
    throw "MaxCores cannot be negative"
}

$effectiveCores = [Math]::Min($MaxCores, $logicalCores)
$affinityMask = [int64]0
for ($i = 0; $i -lt $effectiveCores; $i++) {
    $affinityMask = $affinityMask -bor ([int64]1 -shl $i)
}

if (-not $LogPath) {
    $stamp = Get-Date -Format "yyyyMMdd_HHmmss"
    $LogPath = Join-Path $repoRoot "artifacts\diagnostics\rg_governor_$stamp.csv"
}

Write-Host "rg governor: priority=$Priority maxCores=$effectiveCores/$logicalCores poll=${PollMs}ms" -ForegroundColor Cyan
if ($WatchSeconds -gt 0) {
    Write-Host "watch window: $WatchSeconds seconds" -ForegroundColor DarkGray
} else {
    Write-Host "watch window: continuous (Ctrl+C to stop)" -ForegroundColor DarkGray
}
if ($DryRun) {
    Write-Host "dry-run: no process changes will be applied" -ForegroundColor Yellow
}

$until = if ($WatchSeconds -gt 0) { (Get-Date).AddSeconds($WatchSeconds) } else { $null }
$seen = @{}
$samples = New-Object System.Collections.Generic.List[object]

while ($true) {
    if ($until -and (Get-Date) -ge $until) {
        break
    }

    $procs = Get-CimInstance Win32_Process -Filter "Name='rg.exe'" -ErrorAction SilentlyContinue
    foreach ($p in $procs) {
        $procId = [int]$p.ProcessId
        if ($seen.ContainsKey($procId)) {
            continue
        }

        $parent = $null
        $grandParent = $null
        if ($p.ParentProcessId) {
            $parent = Get-CimInstance Win32_Process -Filter "ProcessId=$($p.ParentProcessId)" -ErrorAction SilentlyContinue
            if ($parent -and $parent.ParentProcessId) {
                $grandParent = Get-CimInstance Win32_Process -Filter "ProcessId=$($parent.ParentProcessId)" -ErrorAction SilentlyContinue
            }
        }

        $priorityApplied = "(unchanged)"
        $affinityApplied = "(unchanged)"
        $applyError = $null

        try {
            if (-not $DryRun) {
                $proc = Get-Process -Id $procId -ErrorAction Stop
                $proc.PriorityClass = [System.Diagnostics.ProcessPriorityClass]::$Priority
                $priorityApplied = $Priority

                if ($effectiveCores -gt 0) {
                    $proc.ProcessorAffinity = [intptr]$affinityMask
                    $affinityApplied = "0x{0:X}" -f $affinityMask
                } else {
                    $affinityApplied = "full"
                }
            } else {
                $priorityApplied = $Priority
                $affinityApplied = if ($effectiveCores -gt 0) { "0x{0:X}" -f $affinityMask } else { "full" }
            }
        } catch {
            $rawError = $_.Exception.Message
            if ($rawError -like "*Cannot find a process with the process identifier*") {
                $applyError = "process exited before throttle"
            } else {
                $applyError = $rawError
            }
        }

        $row = [pscustomobject]@{
            SeenAt = Get-Date
            PID = $procId
            ParentPID = $p.ParentProcessId
            Parent = if ($parent) { $parent.Name } else { $null }
            GrandParentPID = if ($parent) { $parent.ParentProcessId } else { $null }
            GrandParent = if ($grandParent) { $grandParent.Name } else { $null }
            Priority = $priorityApplied
            Affinity = $affinityApplied
            Error = $applyError
            CommandLine = $p.CommandLine
        }

        $seen[$procId] = $true
        [void]$samples.Add($row)

        if ($applyError) {
            if ($applyError -eq "process exited before throttle") {
                Write-Host "[info] rg pid ${procId}: $applyError" -ForegroundColor DarkGray
            } else {
                Write-Host "[warn] rg pid ${procId}: $applyError" -ForegroundColor Yellow
            }
        } else {
            Write-Host "[governed] rg pid $procId parent=$($row.Parent) priority=$priorityApplied affinity=$affinityApplied" -ForegroundColor Green
        }
    }

    Start-Sleep -Milliseconds $PollMs
}

if ($samples.Count -eq 0) {
    Write-Host "No rg.exe processes observed." -ForegroundColor DarkGray
    exit 0
}

$logDir = Split-Path -Parent $LogPath
if ($logDir) {
    New-Item -ItemType Directory -Path $logDir -Force | Out-Null
}

$samples |
    Select-Object SeenAt, PID, ParentPID, Parent, GrandParentPID, GrandParent, Priority, Affinity, Error, CommandLine |
    Export-Csv -NoTypeInformation -Path $LogPath

Write-Host "Governed $($samples.Count) rg process(es)." -ForegroundColor Green
Write-Host "Wrote log: $LogPath" -ForegroundColor DarkGray
