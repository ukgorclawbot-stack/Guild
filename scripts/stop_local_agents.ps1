Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $repoRoot

$processes = Get-CimInstance Win32_Process -ErrorAction SilentlyContinue |
  Where-Object { $_.CommandLine -and $_.CommandLine.ToLowerInvariant().Contains("plugins.local_agent_host.cli") }

if (-not $processes) {
  Write-Host "No local agent processes found."
  exit 0
}

foreach ($proc in $processes) {
  try {
    Stop-Process -Id $proc.ProcessId -Force -ErrorAction SilentlyContinue
    Write-Host "Stopped local agent pid $($proc.ProcessId)."
  } catch {
  }
}

Write-Host "Done."
