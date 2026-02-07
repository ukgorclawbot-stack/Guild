param(
  [string]$PythonExe = "python",
  [string]$Provider,
  [switch]$TailscaleFunnel,
  [switch]$NoTailscaleFunnel,
  [string]$TailscaleHostname,
  [string]$TailscaleUrl,
  [string]$TailscaleBin,
  [Alias("Host")][string]$BindHost,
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

function Get-EnvFlag {
  param([string]$Name, [bool]$Default = $false)
  $raw = [Environment]::GetEnvironmentVariable($Name)
  if (-not $raw) {
    return $Default
  }
  return @("1","true","yes","y","on") -contains $raw.Trim().ToLowerInvariant()
}

function Get-DotEnvValue {
  param([string]$Path, [string]$Key)
  if (-not (Test-Path $Path)) {
    return $null
  }
  foreach ($line in Get-Content $Path -ErrorAction SilentlyContinue) {
    $trim = $line.Trim()
    if (-not $trim -or $trim.StartsWith("#")) {
      continue
    }
    if ($trim.StartsWith("export ")) {
      $trim = $trim.Substring(7).Trim()
    }
    $idx = $trim.IndexOf("=")
    if ($idx -lt 1) {
      continue
    }
    $name = $trim.Substring(0, $idx).Trim()
    if ($name -ne $Key) {
      continue
    }
    $value = $trim.Substring($idx + 1).Trim()
    if ($value.Length -ge 2) {
      if (($value.StartsWith('"') -and $value.EndsWith('"')) -or ($value.StartsWith("'") -and $value.EndsWith("'"))) {
        $value = $value.Substring(1, $value.Length - 2)
      }
    }
    return $value
  }
  return $null
}

$rotateTokenEnabled = Get-EnvFlag -Name "AAS_LOCAL_AGENT_TOKEN_ROTATE" -Default $false

$dotenvPath = Join-Path $repoRoot ".env"
if (-not $rotateTokenEnabled) {
  $dotenvToken = Get-DotEnvValue -Path $dotenvPath -Key "AAS_LOCAL_AGENT_TOKEN"
  if ($dotenvToken) {
    $env:AAS_LOCAL_AGENT_TOKEN = $dotenvToken
  }
} else {
  $env:AAS_LOCAL_AGENT_TOKEN = $null
}

$dotenvTunnelToken = Get-DotEnvValue -Path $dotenvPath -Key "AAS_LOCAL_AGENT_TUNNEL_AUTH_TOKEN"
if (-not $dotenvTunnelToken) {
  $dotenvTunnelToken = Get-DotEnvValue -Path $dotenvPath -Key "NGROK_AUTH_TOKEN"
}
if ($dotenvTunnelToken) {
  $env:AAS_LOCAL_AGENT_TUNNEL_AUTH_TOKEN = $dotenvTunnelToken
}

if ($BindHost) {
  $env:AAS_LOCAL_AGENT_HOST = $BindHost
} elseif (-not $env:AAS_LOCAL_AGENT_HOST) {
  $env:AAS_LOCAL_AGENT_HOST = "127.0.0.1"
}

$localAgentDir = Join-Path $repoRoot "artifacts\local_agent"
$lastPortPath = Join-Path $localAgentDir "last_port.txt"
$lastHostPath = Join-Path $localAgentDir "last_host.txt"
$lastTokenPath = Join-Path $localAgentDir "last_token.txt"

if (-not $env:AAS_LOCAL_AGENT_TOKEN -and (Test-Path $lastTokenPath)) {
  $env:AAS_LOCAL_AGENT_TOKEN = (Get-Content $lastTokenPath -ErrorAction SilentlyContinue).Trim()
}

if (-not $BindHost -and -not $env:AAS_LOCAL_AGENT_HOST -and (Test-Path $lastHostPath)) {
  $env:AAS_LOCAL_AGENT_HOST = (Get-Content $lastHostPath -ErrorAction SilentlyContinue).Trim()
}

if ($Port) {
  $env:AAS_LOCAL_AGENT_PORT = $Port
} elseif (-not $env:AAS_LOCAL_AGENT_PORT) {
  if (Test-Path $lastPortPath) {
    $env:AAS_LOCAL_AGENT_PORT = (Get-Content $lastPortPath -ErrorAction SilentlyContinue).Trim()
  } else {
    $env:AAS_LOCAL_AGENT_PORT = "8031"
  }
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

if (-not $env:AAS_LOCAL_AGENT_TOKEN) {
  Write-Error "AAS_LOCAL_AGENT_TOKEN is missing. Start the local agent first to generate a token."
  exit 1
}

if ($env:AAS_LOCAL_AGENT_TUNNEL_PROVIDER -eq "ngrok" -and -not $env:AAS_LOCAL_AGENT_TUNNEL_AUTH_TOKEN) {
  Write-Error "NGROK_AUTH_TOKEN (or AAS_LOCAL_AGENT_TUNNEL_AUTH_TOKEN) is missing in .env."
  exit 1
}

Write-Host "Checking local agent at http://$($env:AAS_LOCAL_AGENT_HOST):$($env:AAS_LOCAL_AGENT_PORT)"
try {
  $headers = @{ Authorization = "Bearer $env:AAS_LOCAL_AGENT_TOKEN" }
  $null = Invoke-RestMethod -Uri "http://$($env:AAS_LOCAL_AGENT_HOST):$($env:AAS_LOCAL_AGENT_PORT)/system/info" -Headers $headers -Method Get -TimeoutSec 3
} catch {
  Write-Error "Local agent is not reachable. Start it first with start_local_agent.ps1"
  exit 1
}

try {
  $status = Invoke-RestMethod -Uri "http://$($env:AAS_LOCAL_AGENT_HOST):$($env:AAS_LOCAL_AGENT_PORT)/tunnel/status" -Headers @{ Authorization = "Bearer $env:AAS_LOCAL_AGENT_TOKEN" } -Method Get -TimeoutSec 3
  if ($status -and $status.running -and $status.public_url) {
    Write-Host "Tunnel already running: $($status.public_url)"
    exit 0
  }
} catch {
  # ignore and attempt start
}

Write-Host "Starting tunnel provider: $($env:AAS_LOCAL_AGENT_TUNNEL_PROVIDER)"
& $venvPy -m plugins.local_agent_host.cli tunnel-start --provider $env:AAS_LOCAL_AGENT_TUNNEL_PROVIDER --host $env:AAS_LOCAL_AGENT_HOST --port $env:AAS_LOCAL_AGENT_PORT --token $env:AAS_LOCAL_AGENT_TOKEN | Out-File -FilePath (Join-Path $repoRoot "logs\local_agent_tunnel.log")

Write-Host "Tunnel status:"
& $venvPy -m plugins.local_agent_host.cli tunnel-status --host $env:AAS_LOCAL_AGENT_HOST --port $env:AAS_LOCAL_AGENT_PORT --token $env:AAS_LOCAL_AGENT_TOKEN

Write-Host "Done. Tunnel is on-demand; stop it with tunnel-stop or provider tooling."
Write-Host "Logs: $(Resolve-Path (Join-Path $repoRoot "logs\local_agent_tunnel.log"))"
Read-Host "Press Enter to continue"
