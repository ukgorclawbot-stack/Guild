param(
  [string]$PythonExe = "python",
  [string]$Provider,
  [switch]$TailscaleFunnel,
  [switch]$NoTailscaleFunnel,
  [string]$TailscaleHostname,
  [string]$TailscaleUrl,
  [string]$TailscaleBin
)

$ErrorActionPreference = "Stop"

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $repoRoot

if (-not (Get-Command $PythonExe -ErrorAction SilentlyContinue) -and -not (Test-Path $PythonExe)) {
  Write-Error "Python not found: $PythonExe"
  exit 1
}

$venvDir = Join-Path $repoRoot ".venv"
if (Test-Path $venvDir) {
  $venvPy = Join-Path $venvDir "Scripts\python.exe"
  $venvCfg = Join-Path $venvDir "pyvenv.cfg"
  if (-not (Test-Path $venvPy) -or -not (Test-Path $venvCfg)) {
    Remove-Item -Recurse -Force $venvDir
  }
}
if (-not (Test-Path $venvDir)) {
  & $PythonExe -m venv $venvDir
}

$venvPy = Join-Path $venvDir "Scripts\python.exe"
if (-not (Test-Path $venvPy)) {
  Write-Error "Virtualenv python not found: $venvPy"
  exit 1
}
$venvCfg = Join-Path $venvDir "pyvenv.cfg"
if (-not (Test-Path $venvCfg)) {
  Write-Error "Virtualenv missing pyvenv.cfg. Delete .venv and retry."
  exit 1
}

if (-not $env:AAS_LOCAL_AGENT_TOKEN) {
  $env:AAS_LOCAL_AGENT_TOKEN = Read-Host "Enter AAS_LOCAL_AGENT_TOKEN"
}

$env:AAS_LOCAL_AGENT_HOST = $env:AAS_LOCAL_AGENT_HOST ?? "127.0.0.1"
$env:AAS_LOCAL_AGENT_PORT = $env:AAS_LOCAL_AGENT_PORT ?? "8031"
$env:AAS_LOCAL_AGENT_TUNNEL_PROVIDER = $env:AAS_LOCAL_AGENT_TUNNEL_PROVIDER ?? "ngrok"
if ($Provider) {
  $env:AAS_LOCAL_AGENT_TUNNEL_PROVIDER = $Provider
}
if ($TailscaleFunnel) {
  $env:AAS_LOCAL_AGENT_TUNNEL_TAILSCALE_FUNNEL = "true"
}
if ($NoTailscaleFunnel) {
  $env:AAS_LOCAL_AGENT_TUNNEL_TAILSCALE_FUNNEL = "false"
}
if ($TailscaleHostname) {
  $env:AAS_LOCAL_AGENT_TUNNEL_TAILSCALE_HOSTNAME = $TailscaleHostname
}
if ($TailscaleUrl) {
  $env:AAS_LOCAL_AGENT_TUNNEL_TAILSCALE_URL = $TailscaleUrl
}
if ($TailscaleBin) {
  $env:AAS_LOCAL_AGENT_TUNNEL_TAILSCALE_BIN = $TailscaleBin
}

if (-not (Test-Path (Join-Path $repoRoot "logs"))) {
  New-Item -ItemType Directory -Path (Join-Path $repoRoot "logs") | Out-Null
}

Write-Host "Installing dependencies: aiohttp fastapi uvicorn"
& $venvPy -m pip install --upgrade pip | Out-Null
& $venvPy -m pip install aiohttp fastapi uvicorn | Out-Null

Write-Host "Starting local agent host on http://$($env:AAS_LOCAL_AGENT_HOST):$($env:AAS_LOCAL_AGENT_PORT)"
Start-Process -FilePath $venvPy `
  -WorkingDirectory $repoRoot `
  -ArgumentList "-m plugins.local_agent_host.cli serve --host $($env:AAS_LOCAL_AGENT_HOST) --port $($env:AAS_LOCAL_AGENT_PORT)" `
  -RedirectStandardOutput (Join-Path $repoRoot "logs\local_agent_host.log") `
  -RedirectStandardError (Join-Path $repoRoot "logs\local_agent_host.log") `
  -WindowStyle Hidden

$ready = $false
for ($i = 0; $i -lt 30; $i++) {
  try {
    & $venvPy -m plugins.local_agent_host.cli info --host $env:AAS_LOCAL_AGENT_HOST --port $env:AAS_LOCAL_AGENT_PORT --token $env:AAS_LOCAL_AGENT_TOKEN | Out-Null
    if ($LASTEXITCODE -eq 0) {
      $ready = $true
      break
    }
  } catch {
  }
  Start-Sleep -Seconds 1
}
if ($ready) {
  Write-Host "Local agent is ready."
} else {
  Write-Warning "Local agent did not become ready in time. Tunnel start may fail."
}

Write-Host "Starting tunnel provider: $($env:AAS_LOCAL_AGENT_TUNNEL_PROVIDER)"
& $venvPy -m plugins.local_agent_host.cli tunnel-start --provider $env:AAS_LOCAL_AGENT_TUNNEL_PROVIDER --host $env:AAS_LOCAL_AGENT_HOST --port $env:AAS_LOCAL_AGENT_PORT --token $env:AAS_LOCAL_AGENT_TOKEN | Out-File -FilePath (Join-Path $repoRoot "logs\local_agent_tunnel.log")

Write-Host "Tunnel status:"
& $venvPy -m plugins.local_agent_host.cli tunnel-status --host $env:AAS_LOCAL_AGENT_HOST --port $env:AAS_LOCAL_AGENT_PORT --token $env:AAS_LOCAL_AGENT_TOKEN

Write-Host "System info:"
& $venvPy -m plugins.local_agent_host.cli info --host $env:AAS_LOCAL_AGENT_HOST --port $env:AAS_LOCAL_AGENT_PORT --token $env:AAS_LOCAL_AGENT_TOKEN

Write-Host "Done. Share the tunnel public_url and token with me."
Write-Host "Logs: $(Resolve-Path (Join-Path $repoRoot "logs\local_agent_host.log")) and $(Resolve-Path (Join-Path $repoRoot "logs\local_agent_tunnel.log"))"
Read-Host "Press Enter to continue"
