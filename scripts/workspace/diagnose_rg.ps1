param(
    [int]$Top = 30,
    [int]$WatchSeconds = 0,
    [int]$PollMs = 250,
    [string]$LogPath
)

$ErrorActionPreference = "Stop"

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path

function Get-RgRows {
    $procs = Get-CimInstance Win32_Process -Filter "Name='rg.exe'" -ErrorAction SilentlyContinue
    if (-not $procs) {
        return @()
    }

    $rows = foreach ($p in $procs) {
        $parent = $null
        $grandParent = $null

        if ($p.ParentProcessId) {
            $parent = Get-CimInstance Win32_Process -Filter "ProcessId=$($p.ParentProcessId)" -ErrorAction SilentlyContinue
            if ($parent -and $parent.ParentProcessId) {
                $grandParent = Get-CimInstance Win32_Process -Filter "ProcessId=$($parent.ParentProcessId)" -ErrorAction SilentlyContinue
            }
        }

        [pscustomobject]@{
            SeenAt = Get-Date
            PID = $p.ProcessId
            ParentPID = $p.ParentProcessId
            Parent = if ($parent) { $parent.Name } else { $null }
            GrandParentPID = if ($parent) { $parent.ParentProcessId } else { $null }
            GrandParent = if ($grandParent) { $grandParent.Name } else { $null }
            CommandLine = $p.CommandLine
        }
    }

    return $rows
}

if ($WatchSeconds -le 0) {
    Write-Host "Active rg.exe processes (if any):" -ForegroundColor Cyan
    $rows = Get-RgRows
    if (-not $rows) {
        Write-Host "(none)" -ForegroundColor DarkGray
        exit 0
    }

    $rows | Select-Object -First $Top | Format-List
    exit 0
}

if ($PollMs -lt 100) {
    throw "PollMs must be at least 100"
}

Write-Host "Watching rg.exe spawns for $WatchSeconds seconds (poll ${PollMs}ms)..." -ForegroundColor Cyan
$until = (Get-Date).AddSeconds($WatchSeconds)
$samples = New-Object System.Collections.Generic.List[object]

while ((Get-Date) -lt $until) {
    $rows = Get-RgRows
    if ($rows) {
        foreach ($row in $rows) {
            [void]$samples.Add($row)
        }
    }
    Start-Sleep -Milliseconds $PollMs
}

if ($samples.Count -eq 0) {
    Write-Host "No rg.exe processes seen during watch window." -ForegroundColor DarkGray
    exit 0
}

$unique = $samples |
    Sort-Object PID, ParentPID, GrandParentPID, CommandLine -Unique

Write-Host "Seen $($samples.Count) samples across $($unique.Count) unique process signatures." -ForegroundColor Green
Write-Host "Top matches:" -ForegroundColor Cyan
$unique |
    Select-Object -First $Top SeenAt, PID, ParentPID, Parent, GrandParentPID, GrandParent, CommandLine |
    Format-List

Write-Host "Parent process summary:" -ForegroundColor Cyan
$samples |
    Group-Object Parent, GrandParent |
    Sort-Object Count -Descending |
    Select-Object -First $Top Count, Name |
    Format-Table -AutoSize

if (-not $LogPath) {
    $stamp = Get-Date -Format "yyyyMMdd_HHmmss"
    $LogPath = Join-Path $repoRoot "artifacts\diagnostics\rg_watch_$stamp.csv"
}

$logDir = Split-Path -Parent $LogPath
if ($logDir) {
    New-Item -ItemType Directory -Path $logDir -Force | Out-Null
}

$samples |
    Select-Object SeenAt, PID, ParentPID, Parent, GrandParentPID, GrandParent, CommandLine |
    Export-Csv -NoTypeInformation -Path $LogPath

Write-Host "Wrote detailed samples to: $LogPath" -ForegroundColor DarkGray
