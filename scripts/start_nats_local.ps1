Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
$BinDir = Join-Path $Root "nats\bin"
$BinPath = Join-Path $BinDir "nats-server.exe"
$TmpDir = Join-Path $Root "nats\.tmp"
$PidFile = Join-Path $Root "nats\nats.pid"
$LogDir = Join-Path $Root "logs"
$LogFile = Join-Path $LogDir "nats.log"
$ErrFile = Join-Path $LogDir "nats.err.log"
$ConfigFile = Join-Path $Root "nats\nats.local.conf"
$DataDir = Join-Path $Root "nats\data\jetstream"
$EnvFile = Join-Path $Root ".env"

function Get-WorkspaceEnvPath {
    param([string]$StartDir)
    $current = Get-Item -LiteralPath $StartDir
    $found = @()
    while ($current) {
        $candidate = Join-Path $current.FullName ".env"
        if (Test-Path $candidate) {
            $found += $candidate
        }
        $current = $current.Parent
    }
    if ($found.Count -gt 0) {
        return $found[$found.Count - 1]
    }
    return Join-Path $StartDir ".env"
}

function Test-PortExcluded {
    param([int]$Port)
    try {
        $ranges = netsh interface ipv4 show excludedportrange protocol=tcp 2>$null
    } catch {
        return $false
    }
    foreach ($line in $ranges) {
        if ($line -match '^\s*(\d+)\s+(\d+)\s*$') {
            $start = [int]$matches[1]
            $end = [int]$matches[2]
            if ($Port -ge $start -and $Port -le $end) { return $true }
        }
    }
    return $false
}

function Test-PortInUse {
    param([int]$Port)
    try {
        $conn = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
        return $null -ne $conn
    } catch {
        return $false
    }
}

function Resolve-NatsPort {
    param([int]$DesiredPort)
    if (-not (Test-PortExcluded $DesiredPort) -and -not (Test-PortInUse $DesiredPort)) {
        return $DesiredPort
    }
    $fallbacks = @(4230, 4231, 4232, 4233, 4240)
    foreach ($port in $fallbacks) {
        if (-not (Test-PortExcluded $port) -and -not (Test-PortInUse $port)) {
            return $port
        }
    }
    return $DesiredPort
}

function Get-NatsTokenFromEnvFile {
    param([string]$Path)
    if (-not (Test-Path $Path)) { return $null }
    foreach ($line in Get-Content $Path) {
        $trim = $line.Trim()
        if (-not $trim) { continue }
        if ($trim.StartsWith("#")) { continue }
        if ($trim -notmatch "=") { continue }
        $parts = $trim -split "=", 2
        if ($parts.Length -lt 2) { continue }
        if ($parts[0].Trim() -ne "NATS_AUTH_TOKEN") { continue }
        $value = $parts[1].Trim()
        if ($value.StartsWith('"') -and $value.EndsWith('"')) {
            $value = $value.Trim('"')
        } elseif ($value.StartsWith("'") -and $value.EndsWith("'")) {
            $value = $value.Trim("'")
        }
        if ($value) { return $value }
    }
    return $null
}

if (Test-Path $PidFile) {
    try {
        $pid = (Get-Content $PidFile -ErrorAction Stop | Select-Object -First 1).Trim()
        if ($pid) {
            $proc = Get-Process -Id $pid -ErrorAction SilentlyContinue
            if ($proc) {
                Write-Host "NATS already running (pid $pid)"
                exit 0
            }
        }
    } catch {
        # ignore
    }
    Remove-Item $PidFile -ErrorAction SilentlyContinue | Out-Null
}

if (-not $env:NATS_AUTH_TOKEN) {
    $token = Get-NatsTokenFromEnvFile -Path $EnvFile
    if ($token) { $env:NATS_AUTH_TOKEN = $token }
}

if (-not $env:NATS_AUTH_TOKEN) {
    Write-Error "NATS_AUTH_TOKEN is not set. Add it to .env or set the environment variable before starting."
    exit 1
}

if (-not $env:NATS_PORT) {
    $env:NATS_PORT = "4222"
}
$desiredPort = [int]$env:NATS_PORT
$port = Resolve-NatsPort -DesiredPort $desiredPort
if ($port -ne $desiredPort) {
    $env:NATS_PORT = "$port"
    if (-not $env:NATS_HTTP_PORT) {
        $env:NATS_HTTP_PORT = "" + ($port + 4000)
    }
    $envPath = Get-WorkspaceEnvPath -StartDir $Root
    if (Test-Path $envPath) {
        $content = Get-Content $envPath
        $updated = $false
        $out = @()
        foreach ($line in $content) {
            if ($line -match '^AGENT_BUS_URL=') {
                $out += "AGENT_BUS_URL=nats://127.0.0.1:$port"
                $updated = $true
            } else {
                $out += $line
            }
        }
        if (-not $updated) {
            $out += "AGENT_BUS_URL=nats://127.0.0.1:$port"
        }
        Set-Content -Path $envPath -Value $out
        Write-Host "Updated AGENT_BUS_URL in $envPath to port $port"
    } else {
        Write-Host "Using fallback NATS port $port (update AGENT_BUS_URL if needed)."
    }
}

if (-not $env:NATS_HTTP_PORT) {
    $env:NATS_HTTP_PORT = "" + ($port + 4000)
}

if (-not (Test-Path $BinPath)) {
    $version = $env:NATS_VERSION
    if (-not $version) { $version = "2.10.22" }
    New-Item -ItemType Directory -Force -Path $BinDir, $TmpDir | Out-Null
    $zipName = "nats-server-v$version-windows-amd64.zip"
    $zipPath = Join-Path $TmpDir $zipName
    $url = "https://github.com/nats-io/nats-server/releases/download/v$version/$zipName"
    if (-not (Test-Path $zipPath)) {
        Write-Host "Downloading NATS server v$version..."
        Invoke-WebRequest -Uri $url -OutFile $zipPath
    }
    Expand-Archive -Force -Path $zipPath -DestinationPath $TmpDir
    $exe = Get-ChildItem -Path $TmpDir -Recurse -Filter "nats-server.exe" | Select-Object -First 1
    if (-not $exe) {
        Write-Error "nats-server.exe not found after extraction."
        exit 1
    }
    Copy-Item -Force -Path $exe.FullName -Destination $BinPath
}

New-Item -ItemType Directory -Force -Path $LogDir, $DataDir | Out-Null
$proc = Start-Process -FilePath $BinPath -ArgumentList "-c `"$ConfigFile`" -p $env:NATS_PORT -m $env:NATS_HTTP_PORT" -WorkingDirectory $Root -PassThru -RedirectStandardOutput $LogFile -RedirectStandardError $ErrFile
$proc.Id | Set-Content -Path $PidFile -Encoding ascii
Write-Host "NATS started (pid $($proc.Id))"
Write-Host "Logs: $LogFile"
