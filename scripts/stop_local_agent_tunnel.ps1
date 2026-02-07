param(
  [Alias("Host")][string]$BindHost,
  [string]$Port,
  [string]$Token,
  [switch]$KillNgrok
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $repoRoot

$localAgentDir = Join-Path $repoRoot "artifacts\local_agent"
$lastPortPath = Join-Path $localAgentDir "last_port.txt"
$lastHostPath = Join-Path $localAgentDir "last_host.txt"
$lastTokenPath = Join-Path $localAgentDir "last_token.txt"

function Read-LastValue {
  param([string]$Path)
  if (Test-Path $Path) {
    return (Get-Content $Path -ErrorAction SilentlyContinue).Trim()
  }
  return $null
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

$tokenValue = $Token
if (-not $tokenValue) {
  $tokenValue = $env:AAS_LOCAL_AGENT_TOKEN
}
if (-not $tokenValue) {
  $tokenValue = Read-LastValue -Path $lastTokenPath
}
if (-not $tokenValue) {
  $tokenValue = Get-DotEnvValue -Path (Join-Path $repoRoot ".env") -Key "AAS_LOCAL_AGENT_TOKEN"
}

$baseUrl = "http://$agentHost`:$portValue"
$stopped = $false

if ($tokenValue) {
  try {
    $headers = @{ Authorization = "Bearer $tokenValue" }
    $payload = @{} | ConvertTo-Json
    $status = Invoke-RestMethod -Uri "$baseUrl/tunnel/stop" -Headers $headers -Method Post -Body $payload -ContentType "application/json" -TimeoutSec 5
    Write-Host "Tunnel stopped."
    if ($status -and $status.public_url) {
      Write-Host "Previous tunnel url: $($status.public_url)"
    }
    $stopped = $true
  } catch {
    Write-Warning "Failed to stop tunnel via local agent at $baseUrl."
  }
} else {
  Write-Warning "Missing AAS_LOCAL_AGENT_TOKEN. Provide -Token or set it in the environment."
}

if (-not $stopped -and $KillNgrok) {
  $ngrok = Get-Process ngrok -ErrorAction SilentlyContinue
  if ($ngrok) {
    $ngrok | Stop-Process -Force -ErrorAction SilentlyContinue
    Write-Host "Stopped ngrok process(es)."
  } else {
    Write-Host "No ngrok process found."
  }
}

if (-not $stopped -and -not $KillNgrok) {
  Write-Host "If the tunnel is still running, re-run with -KillNgrok to stop ngrok directly."
}
