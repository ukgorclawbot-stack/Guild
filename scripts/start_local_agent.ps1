param(
  [string]$PythonExe = "python",
  [Alias("Host")][string]$BindHost,
  [string]$Port,
  [switch]$AutoTunnel,
  [switch]$RotateToken,
  [Alias("Clean")][switch]$Cleanup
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

$cleanupEnabled = $Cleanup.IsPresent -or (Get-EnvFlag -Name "AAS_LOCAL_AGENT_CLEANUP" -Default $false)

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

$rotateTokenEnabled = $RotateToken.IsPresent -or (Get-EnvFlag -Name "AAS_LOCAL_AGENT_TOKEN_ROTATE" -Default $false)
if ($rotateTokenEnabled) {
  try {
    Remove-Item Env:\AAS_LOCAL_AGENT_TOKEN -ErrorAction SilentlyContinue
  } catch {
  }
  $env:AAS_LOCAL_AGENT_TOKEN = $null
}

$dotenvPath = Join-Path $repoRoot ".env"
if (-not $rotateTokenEnabled) {
  $dotenvToken = Get-DotEnvValue -Path $dotenvPath -Key "AAS_LOCAL_AGENT_TOKEN"
  if ($dotenvToken) {
    $env:AAS_LOCAL_AGENT_TOKEN = $dotenvToken
  }
}

$dotenvTunnelToken = Get-DotEnvValue -Path $dotenvPath -Key "AAS_LOCAL_AGENT_TUNNEL_AUTH_TOKEN"
if (-not $dotenvTunnelToken) {
  $dotenvTunnelToken = Get-DotEnvValue -Path $dotenvPath -Key "NGROK_AUTH_TOKEN"
}
if ($dotenvTunnelToken) {
  $env:AAS_LOCAL_AGENT_TUNNEL_AUTH_TOKEN = $dotenvTunnelToken
}

if (-not $env:AAS_LOCAL_AGENT_TUNNEL_PROVIDER) {
  $env:AAS_LOCAL_AGENT_TUNNEL_PROVIDER = "ngrok"
}

$autoTunnelEnabled = $AutoTunnel.IsPresent -or (Get-EnvFlag -Name "AAS_LOCAL_AGENT_TUNNEL_AUTO_START" -Default $false)

function Test-PortAvailable {
  param([int]$Port)
  try {
    if (Get-Command Get-NetTCPConnection -ErrorAction SilentlyContinue) {
      $inUse = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
      if ($inUse) {
        return $false
      }
    }
  } catch {
    # ignore and fall back to binding check
  }
  try {
    $listener = [System.Net.Sockets.TcpListener]::new([System.Net.IPAddress]::Any, $Port)
    $listener.Start()
    $listener.Stop()
    return $true
  } catch {
    return $false
  }
}

function Stop-LocalAgentProcesses {
  param(
    [int]$StartPort,
    [int]$EndPort,
    [string]$PythonPath
  )
  if (-not (Get-Command Get-NetTCPConnection -ErrorAction SilentlyContinue)) {
    Write-Warning "Get-NetTCPConnection not available; skipping cleanup."
    return
  }
  $ports = $StartPort..$EndPort
  $connections = Get-NetTCPConnection -State Listen -ErrorAction SilentlyContinue |
    Where-Object { $ports -contains $_.LocalPort }
  if (-not $connections) {
    return
  }
  $pythonLower = $PythonPath.ToLowerInvariant()
  foreach ($conn in $connections) {
    $proc = Get-CimInstance Win32_Process -Filter "ProcessId=$($conn.OwningProcess)" -ErrorAction SilentlyContinue
    if (-not $proc) {
      continue
    }
    $exe = if ($proc.ExecutablePath) { $proc.ExecutablePath } else { "" }
    $cmd = if ($proc.CommandLine) { $proc.CommandLine } else { "" }
    if ($exe.ToLowerInvariant() -ne $pythonLower) {
      continue
    }
    if (-not ($cmd.ToLowerInvariant() -match "plugins\\.local_agent_host\\.cli")) {
      continue
    }
    try {
      Stop-Process -Id $conn.OwningProcess -Force -ErrorAction SilentlyContinue
      Write-Host "Stopped local agent pid $($conn.OwningProcess) on port $($conn.LocalPort)."
    } catch {
    }
  }
}

function Get-NextAvailablePort {
  param([int]$StartPort, [int]$MaxTries = 50)
  for ($i = 0; $i -lt $MaxTries; $i++) {
    $candidate = $StartPort + $i
    if (Test-PortAvailable -Port $candidate) {
      return $candidate
    }
  }
  throw "No available port found from $StartPort to $($StartPort + $MaxTries - 1)."
}

$localAgentDir = Join-Path $repoRoot "artifacts\local_agent"
$lastPortPath = Join-Path $localAgentDir "last_port.txt"
$lastHostPath = Join-Path $localAgentDir "last_host.txt"
$lastTokenPath = Join-Path $localAgentDir "last_token.txt"

if ($BindHost) {
  $env:AAS_LOCAL_AGENT_HOST = $BindHost
} elseif (-not $env:AAS_LOCAL_AGENT_HOST) {
  if (Test-Path $lastHostPath) {
    $env:AAS_LOCAL_AGENT_HOST = (Get-Content $lastHostPath -ErrorAction SilentlyContinue).Trim()
  }
  if (-not $env:AAS_LOCAL_AGENT_HOST) {
    $env:AAS_LOCAL_AGENT_HOST = "127.0.0.1"
  }
}

$basePort = 8031
if ($Port) {
  if (-not [int]::TryParse($Port, [ref]$basePort)) {
    Write-Error "Invalid port: $Port"
    exit 1
  }
} elseif ($env:AAS_LOCAL_AGENT_PORT) {
  if (-not [int]::TryParse($env:AAS_LOCAL_AGENT_PORT, [ref]$basePort)) {
    Write-Error "Invalid AAS_LOCAL_AGENT_PORT: $env:AAS_LOCAL_AGENT_PORT"
    exit 1
  }
} elseif (Test-Path $lastPortPath) {
  $lastPortValue = (Get-Content $lastPortPath -ErrorAction SilentlyContinue).Trim()
  if ($lastPortValue -and [int]::TryParse($lastPortValue, [ref]$basePort)) {
    # ok
  }
}
if ($basePort -le 0) {
  $basePort = 8031
}

$maxTries = 50
if ($cleanupEnabled) {
  Stop-LocalAgentProcesses -StartPort $basePort -EndPort ($basePort + $maxTries - 1) -PythonPath $venvPy
}

if (-not $rotateTokenEnabled -and -not $env:AAS_LOCAL_AGENT_TOKEN -and (Test-Path $lastTokenPath)) {
  $env:AAS_LOCAL_AGENT_TOKEN = (Get-Content $lastTokenPath -ErrorAction SilentlyContinue).Trim()
}

function New-AlnumToken {
  param([int]$Length = 48)
  $chars = @()
  $chars += 48..57 | ForEach-Object { [char]$_ }
  $chars += 65..90 | ForEach-Object { [char]$_ }
  $chars += 97..122 | ForEach-Object { [char]$_ }
  $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
  $bytes = New-Object byte[] $Length
  $rng.GetBytes($bytes)
  $builder = New-Object System.Text.StringBuilder
  foreach ($b in $bytes) {
    [void]$builder.Append($chars[$b % $chars.Count])
  }
  return $builder.ToString()
}

function Get-LocalAgentStatus {
  param(
    [Alias("Host")][string]$BindHost,
    [int]$Port,
    [string]$Token
  )
  $baseUrl = "http://$BindHost`:$Port"
  try {
    $null = Invoke-RestMethod -Uri "$baseUrl/health" -Method Get -TimeoutSec 2
  } catch {
    return "unreachable"
  }
  if (-not $Token) {
    return "unauthorized"
  }
  try {
    $headers = @{ Authorization = "Bearer $Token" }
    $null = Invoke-RestMethod -Uri "$baseUrl/system/info" -Method Get -Headers $headers -TimeoutSec 2
    return "ready"
  } catch {
    $resp = $_.Exception.Response
    if ($resp -and $resp.StatusCode -eq 401) {
      return "unauthorized"
    }
    return "unreachable"
  }
}

function Get-TunnelStatus {
  param(
    [string]$BindHost,
    [int]$Port,
    [string]$Token
  )
  try {
    $headers = @{ Authorization = "Bearer $Token" }
    return Invoke-RestMethod -Uri "http://$BindHost`:$Port/tunnel/status" -Headers $headers -Method Get -TimeoutSec 3
  } catch {
    return $null
  }
}

function Start-Tunnel {
  param(
    [string]$BindHost,
    [int]$Port,
    [string]$Token,
    [string]$Provider
  )
  $providerValue = if ($Provider) { $Provider } else { "ngrok" }
  if ($providerValue -eq "ngrok" -and -not $env:AAS_LOCAL_AGENT_TUNNEL_AUTH_TOKEN) {
    Write-Warning "NGROK_AUTH_TOKEN (or AAS_LOCAL_AGENT_TUNNEL_AUTH_TOKEN) missing; skipping tunnel auto-start."
    return
  }
  try {
    $headers = @{ Authorization = "Bearer $Token" }
    $payload = @{ provider = $providerValue } | ConvertTo-Json
    $status = Invoke-RestMethod -Uri "http://$BindHost`:$Port/tunnel/start" -Headers $headers -Method Post -Body $payload -ContentType "application/json" -TimeoutSec 10
    if ($status -and $status.public_url) {
      Write-Host "Tunnel running: $($status.public_url)"
    } else {
      Write-Host "Tunnel started."
    }
  } catch {
    Write-Warning "Failed to start tunnel: $($_.Exception.Message)"
  }
}

$selectedPort = $null
for ($i = 0; $i -lt $maxTries; $i++) {
  $candidate = $basePort + $i
  $status = Get-LocalAgentStatus -BindHost $env:AAS_LOCAL_AGENT_HOST -Port $candidate -Token $env:AAS_LOCAL_AGENT_TOKEN
  if ($status -eq "ready") {
    if (-not (Test-Path $localAgentDir)) {
      New-Item -ItemType Directory -Path $localAgentDir | Out-Null
    }
    Set-Content -Path $lastPortPath -Value $candidate.ToString()
    Set-Content -Path $lastHostPath -Value $env:AAS_LOCAL_AGENT_HOST
    if ($env:AAS_LOCAL_AGENT_TOKEN) {
      Set-Content -Path $lastTokenPath -Value $env:AAS_LOCAL_AGENT_TOKEN
    }
    Write-Host "Local agent already running at http://$($env:AAS_LOCAL_AGENT_HOST):$candidate"
    if ($autoTunnelEnabled) {
      $tunnelStatus = Get-TunnelStatus -BindHost $env:AAS_LOCAL_AGENT_HOST -Port $candidate -Token $env:AAS_LOCAL_AGENT_TOKEN
      if ($tunnelStatus -and $tunnelStatus.running -and $tunnelStatus.public_url) {
        Write-Host "Tunnel already running: $($tunnelStatus.public_url)"
      } else {
        Start-Tunnel -BindHost $env:AAS_LOCAL_AGENT_HOST -Port $candidate -Token $env:AAS_LOCAL_AGENT_TOKEN -Provider $env:AAS_LOCAL_AGENT_TUNNEL_PROVIDER
      }
    }
    Write-Host "Reuse complete."
    exit 0
  }
  if ($status -eq "unauthorized") {
    continue
  }
  if (Test-PortAvailable -Port $candidate) {
    $selectedPort = $candidate
    break
  }
}
if (-not $selectedPort) {
  Write-Error "No available port found from $basePort to $($basePort + $maxTries - 1)."
  exit 1
}
if ($selectedPort -ne $basePort) {
  Write-Warning "Port $basePort in use; using $selectedPort."
}
$env:AAS_LOCAL_AGENT_PORT = $selectedPort.ToString()

if (-not (Test-Path $localAgentDir)) {
  New-Item -ItemType Directory -Path $localAgentDir | Out-Null
}
if (-not $env:AAS_LOCAL_AGENT_TOKEN) {
  $generatedToken = New-AlnumToken
  $env:AAS_LOCAL_AGENT_TOKEN = $generatedToken
  Write-Host "Generated local agent token: $generatedToken"
}
Set-Content -Path $lastPortPath -Value $env:AAS_LOCAL_AGENT_PORT
Set-Content -Path $lastHostPath -Value $env:AAS_LOCAL_AGENT_HOST
if ($env:AAS_LOCAL_AGENT_TOKEN) {
  Set-Content -Path $lastTokenPath -Value $env:AAS_LOCAL_AGENT_TOKEN
}

if (-not (Test-Path (Join-Path $repoRoot "logs"))) {
  New-Item -ItemType Directory -Path (Join-Path $repoRoot "logs") | Out-Null
}

Write-Host "Installing dependencies: aiohttp fastapi uvicorn"
& $venvPy -m pip install --upgrade pip | Out-Null
& $venvPy -m pip install aiohttp fastapi uvicorn | Out-Null

Write-Host "Starting local agent host on http://$($env:AAS_LOCAL_AGENT_HOST):$($env:AAS_LOCAL_AGENT_PORT)"
$stdoutLog = Join-Path $repoRoot "logs\local_agent_host.log"
$stderrLog = Join-Path $repoRoot "logs\local_agent_host.err.log"
Start-Process -FilePath $venvPy `
  -WorkingDirectory $repoRoot `
  -ArgumentList "-m plugins.local_agent_host.cli serve --host $($env:AAS_LOCAL_AGENT_HOST) --port $($env:AAS_LOCAL_AGENT_PORT)" `
  -RedirectStandardOutput $stdoutLog `
  -RedirectStandardError $stderrLog `
  -WindowStyle Hidden

$ready = $false
for ($i = 0; $i -lt 30; $i++) {
  try {
    $headers = @{ Authorization = "Bearer $env:AAS_LOCAL_AGENT_TOKEN" }
    $null = Invoke-RestMethod -Uri "http://$($env:AAS_LOCAL_AGENT_HOST):$($env:AAS_LOCAL_AGENT_PORT)/system/info" -Headers $headers -Method Get -TimeoutSec 3
    $ready = $true
    break
  } catch {
  }
  Start-Sleep -Seconds 1
}
if ($ready) {
  Write-Host "Local agent is ready."
  if ($autoTunnelEnabled) {
    $tunnelStatus = Get-TunnelStatus -BindHost $env:AAS_LOCAL_AGENT_HOST -Port $env:AAS_LOCAL_AGENT_PORT -Token $env:AAS_LOCAL_AGENT_TOKEN
    if ($tunnelStatus -and $tunnelStatus.running -and $tunnelStatus.public_url) {
      Write-Host "Tunnel already running: $($tunnelStatus.public_url)"
    } else {
      Start-Tunnel -BindHost $env:AAS_LOCAL_AGENT_HOST -Port $env:AAS_LOCAL_AGENT_PORT -Token $env:AAS_LOCAL_AGENT_TOKEN -Provider $env:AAS_LOCAL_AGENT_TUNNEL_PROVIDER
    }
  }
} else {
  Write-Warning "Local agent did not become ready in time."
}

if ($autoTunnelEnabled) {
  Write-Host "Done. Tunnel auto-start is enabled."
} else {
  Write-Host "Done. Use start_local_agent_tunnel.ps1 to open a tunnel on-demand."
}
Write-Host "Logs: $(Resolve-Path $stdoutLog)"
Write-Host "Errors: $(Resolve-Path $stderrLog)"
Read-Host "Press Enter to continue"
