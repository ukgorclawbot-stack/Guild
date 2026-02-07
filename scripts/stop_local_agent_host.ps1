Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $repoRoot

$processes = Get-CimInstance Win32_Process -ErrorAction SilentlyContinue |
  Where-Object { $_.CommandLine -and $_.CommandLine.ToLowerInvariant().Contains("plugins.local_agent_host.cli") }

if (-not $processes) {
  Write-Host "No local agent host processes found."
  exit 0
}

$portsByPid = @{}
if (Get-Command Get-NetTCPConnection -ErrorAction SilentlyContinue) {
  foreach ($conn in Get-NetTCPConnection -State Listen -ErrorAction SilentlyContinue) {
    if (-not $portsByPid.ContainsKey($conn.OwningProcess)) {
      $portsByPid[$conn.OwningProcess] = @()
    }
    $portsByPid[$conn.OwningProcess] += $conn.LocalPort
  }
}

foreach ($proc in $processes) {
  $ports = $null
  if ($portsByPid.ContainsKey($proc.ProcessId)) {
    $ports = ($portsByPid[$proc.ProcessId] | Sort-Object -Unique) -join ", "
  }
  try {
    Stop-Process -Id $proc.ProcessId -Force -ErrorAction SilentlyContinue
    if ($ports) {
      Write-Host "Stopped local agent host pid $($proc.ProcessId) (ports: $ports)."
    } else {
      Write-Host "Stopped local agent host pid $($proc.ProcessId)."
    }
  } catch {
  }
}

Write-Host "Done."
