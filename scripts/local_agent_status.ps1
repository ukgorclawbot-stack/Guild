param(
  [switch]$ShowToken,
  [switch]$ShowTunnel,
  [Alias("Host")][string]$BindHost,
  [string]$Port
)

$ErrorActionPreference = "Stop"

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$localAgentDir = Join-Path $repoRoot "artifacts\local_agent"
$lastPortPath = Join-Path $localAgentDir "last_port.txt"
$lastHostPath = Join-Path $localAgentDir "last_host.txt"
$lastTokenPath = Join-Path $localAgentDir "last_token.txt"
$tunnelStatusPath = Join-Path $localAgentDir "tunnel_status.json"

function Read-LastValue {
  param([string]$Path)
  if (Test-Path $Path) {
    return (Get-Content $Path -ErrorAction SilentlyContinue).Trim()
  }
  return $null
}

$agentHost = $BindHost
if (-not $agentHost) {
  $agentHost = $env:AAS_LOCAL_AGENT_HOST
}
if (-not $agentHost) {
  $agentHost = Read-LastValue -Path $lastHostPath
}
if (-not $agentHost) {
  $agentHost = "127.0.0.1"
}

$portValue = $Port
if (-not $portValue) {
  $portValue = $env:AAS_LOCAL_AGENT_PORT
}
if (-not $portValue) {
  $portValue = Read-LastValue -Path $lastPortPath
}
if (-not $portValue) {
  $portValue = "8031"
}

$token = $env:AAS_LOCAL_AGENT_TOKEN
if (-not $token) {
  $token = Read-LastValue -Path $lastTokenPath
}

Write-Host "Local agent status"
Write-Host "Host: $agentHost"
Write-Host "Port: $portValue"
if ($ShowToken) {
  Write-Host "Token: $token"
} elseif ($token) {
  Write-Host "Token: (set)"
} else {
  Write-Host "Token: (missing)"
}

$baseUrl = "http://$agentHost`:$portValue"
try {
  $null = Invoke-RestMethod -Uri "$baseUrl/health" -Method Get -TimeoutSec 3
  Write-Host "Health: ok"
} catch {
  Write-Host "Health: unreachable"
}

if ($token) {
  try {
    $headers = @{ Authorization = "Bearer $token" }
    $null = Invoke-RestMethod -Uri "$baseUrl/system/info" -Headers $headers -Method Get -TimeoutSec 3
    Write-Host "Auth: ok"
  } catch {
    Write-Host "Auth: failed"
  }
} else {
  Write-Host "Auth: missing token"
}

if (Test-Path $tunnelStatusPath) {
  Write-Host "Tunnel status file: $tunnelStatusPath"
  try {
    $status = Get-Content $tunnelStatusPath -Raw | ConvertFrom-Json
    Write-Host "Tunnel running: $($status.running)"
    Write-Host "Tunnel url: $($status.public_url)"
  } catch {
    Write-Host "Tunnel status: unreadable"
  }
} else {
  Write-Host "Tunnel status file: (none)"
}

if ($ShowTunnel -and $token) {
  try {
    $headers = @{ Authorization = "Bearer $token" }
    $status = Invoke-RestMethod -Uri "$baseUrl/tunnel/status" -Headers $headers -Method Get -TimeoutSec 3
    Write-Host "Tunnel status (live): $($status.running)"
    Write-Host "Tunnel url (live): $($status.public_url)"
  } catch {
    Write-Host "Tunnel status (live): unreachable"
  }
}

if ($ShowTunnel) {
  try {
    $ngrok = Invoke-RestMethod -Uri "http://127.0.0.1:4040/api/tunnels" -Method Get -TimeoutSec 2
    $public = $null
    foreach ($t in $ngrok.tunnels) {
      if ($t.public_url) {
        $public = $t.public_url
        break
      }
    }
    if ($public) {
      Write-Host "Ngrok API url: $public"
    }
  } catch {
    # ignore if ngrok api not running
  }
}
