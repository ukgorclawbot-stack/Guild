param(
  [string]$PythonExe = "python",
  [string]$Provider,
  [switch]$TailscaleFunnel,
  [switch]$NoTailscaleFunnel,
  [string]$TailscaleHostname,
  [string]$TailscaleUrl,
  [string]$TailscaleBin,
  [string]$Host,
  [string]$Port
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

if ($Host) {
  $env:AAS_LOCAL_AGENT_HOST = $Host
} elseif (-not $env:AAS_LOCAL_AGENT_HOST) {
  $env:AAS_LOCAL_AGENT_HOST = "127.0.0.1"
}
if ($Port) {
  $env:AAS_LOCAL_AGENT_PORT = $Port
} elseif (-not $env:AAS_LOCAL_AGENT_PORT) {
  $env:AAS_LOCAL_AGENT_PORT = "8031"
}
if ($Provider) {
  $env:AAS_LOCAL_AGENT_TUNNEL_PROVIDER = $Provider
} elseif (-not $env:AAS_LOCAL_AGENT_TUNNEL_PROVIDER) {
  $env:AAS_LOCAL_AGENT_TUNNEL_PROVIDER = "ngrok"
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

Write-Host "Checking local agent at http://$($env:AAS_LOCAL_AGENT_HOST):$($env:AAS_LOCAL_AGENT_PORT)"
& $venvPy -m plugins.local_agent_host.cli info --host $env:AAS_LOCAL_AGENT_HOST --port $env:AAS_LOCAL_AGENT_PORT --token $env:AAS_LOCAL_AGENT_TOKEN | Out-Null
if ($LASTEXITCODE -ne 0) {
  Write-Error "Local agent is not reachable. Start it first with start_local_agent.ps1"
  exit 1
}

Write-Host "Starting tunnel provider: $($env:AAS_LOCAL_AGENT_TUNNEL_PROVIDER)"
& $venvPy -m plugins.local_agent_host.cli tunnel-start --provider $env:AAS_LOCAL_AGENT_TUNNEL_PROVIDER --host $env:AAS_LOCAL_AGENT_HOST --port $env:AAS_LOCAL_AGENT_PORT --token $env:AAS_LOCAL_AGENT_TOKEN | Out-File -FilePath (Join-Path $repoRoot "logs\local_agent_tunnel.log")

Write-Host "Tunnel status:"
& $venvPy -m plugins.local_agent_host.cli tunnel-status --host $env:AAS_LOCAL_AGENT_HOST --port $env:AAS_LOCAL_AGENT_PORT --token $env:AAS_LOCAL_AGENT_TOKEN

Write-Host "Done. Tunnel is on-demand; stop it with tunnel-stop or provider tooling."
Write-Host "Logs: $(Resolve-Path (Join-Path $repoRoot "logs\local_agent_tunnel.log"))"
Read-Host "Press Enter to continue"
