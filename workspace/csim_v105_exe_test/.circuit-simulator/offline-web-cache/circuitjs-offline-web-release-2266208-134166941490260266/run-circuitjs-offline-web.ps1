param(
    [switch]$Simple,
    [switch]$NoServer,
    [switch]$Silent,
    [int]$Port = 0
)

$ErrorActionPreference = "Stop"

function Log-Info {
    param([string]$Message)
    if (-not $Silent) {
        Write-Host $Message
    }
}

$scriptRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$shellFile = Join-Path $scriptRoot "offline-home.html"
$launchFile = if (Test-Path -LiteralPath $shellFile) { $shellFile } else { Join-Path $scriptRoot "circuitjs.html" }

if (-not (Test-Path -LiteralPath $launchFile)) {
    throw "Missing $launchFile. Extract the offline package and keep it together with this launcher."
}

$uri = [uri](Get-Item $launchFile).FullName
$url = $uri.AbsoluteUri

if ($Simple) {
    if ($url.Contains('?')) {
        $url += "&hideSidebar=true"
    } else {
        $url += "?hideSidebar=true"
    }
}

function Test-PortAvailable {
    param([int]$TestPort)

    try {
        $socket = New-Object System.Net.Sockets.TcpListener([System.Net.IPAddress]::Loopback, $TestPort)
        $socket.Start()
        $socket.Stop()
        return $true
    } catch {
        return $false
    }
}

function Test-HttpReady {
    param(
        [int]$Port,
        [int]$Attempts = 50
    )

    for ($i = 0; $i -lt $Attempts; $i++) {
        $client = $null
        try {
            $client = New-Object System.Net.Sockets.TcpClient
            $iar = $client.BeginConnect('127.0.0.1', $Port, $null, $null)
            if ($iar.AsyncWaitHandle.WaitOne(300)) {
                $client.EndConnect($iar)
                return $true
            }
        } catch {
        } finally {
            if ($client) {
                $client.Dispose()
            }
            Start-Sleep -Milliseconds 100
        }
    }

    return $false
}

function Start-EmbeddedServer {
    param(
        [string]$Root,
        [int]$ServerPort
    )

    return Start-Job -ArgumentList $Root, $ServerPort -ScriptBlock {
        param($RootPath, $Port)

        Add-Type -AssemblyName System.Web
        $listener = New-Object System.Net.HttpListener
        $listener.Prefixes.Add("http://127.0.0.1:$Port/")
        $listener.Start()

        function Resolve-MimeType {
            param([string]$Path)

            $ext = [System.IO.Path]::GetExtension($Path).ToLowerInvariant()
            switch ($ext) {
                '.html' { return 'text/html; charset=utf-8' }
                '.js' { return 'application/javascript; charset=utf-8' }
                '.css' { return 'text/css; charset=utf-8' }
                '.json' { return 'application/json; charset=utf-8' }
                '.txt' { return 'text/plain; charset=utf-8' }
                '.xml' { return 'application/xml; charset=utf-8' }
                '.woff' { return 'font/woff' }
                '.woff2' { return 'font/woff2' }
                '.ttf' { return 'font/ttf' }
                '.eot' { return 'application/vnd.ms-fontobject' }
                '.svg' { return 'image/svg+xml' }
                '.png' { return 'image/png' }
                '.jpg' { return 'image/jpeg' }
                '.jpeg' { return 'image/jpeg' }
                '.gif' { return 'image/gif' }
                '.ico' { return 'image/x-icon' }
                default { return 'application/octet-stream' }
            }
        }

        try {
            while ($listener.IsListening) {
                $context = $listener.GetContext()
                $relative = [System.Web.HttpUtility]::UrlDecode($context.Request.Url.AbsolutePath.TrimStart('/'))
                if ([string]::IsNullOrWhiteSpace($relative)) {
                    $relative = 'circuitjs.html'
                }

                $filePath = Join-Path $RootPath $relative.Replace('/', '\')
                if (Test-Path -LiteralPath $filePath -PathType Container) {
                    $filePath = Join-Path $filePath 'index.html'
                }

                if (-not (Test-Path -LiteralPath $filePath -PathType Leaf)) {
                    $context.Response.StatusCode = 404
                    $context.Response.Close()
                    continue
                }

                $bytes = [System.IO.File]::ReadAllBytes($filePath)
                $context.Response.ContentType = Resolve-MimeType $filePath
                $context.Response.ContentLength64 = $bytes.Length
                $context.Response.OutputStream.Write($bytes, 0, $bytes.Length)
                $context.Response.OutputStream.Flush()
                $context.Response.Close()
            }
        } finally {
            if ($listener.IsListening) {
                $listener.Stop()
            }
            $listener.Close()
        }
    }
}

function Start-EmbeddedServerProcess {
    param(
        [string]$Root,
        [int]$ServerPort
    )

    $runtimeDir = Join-Path $env:LOCALAPPDATA "CircuitSimulatorOfflineWeb"
    if (-not (Test-Path -LiteralPath $runtimeDir)) {
        New-Item -ItemType Directory -Path $runtimeDir -Force | Out-Null
    }

    $serverScript = Join-Path $runtimeDir "embedded-http-server.ps1"
    $scriptText = @'
param(
    [string]$RootPath,
    [int]$Port
)

Add-Type -AssemblyName System.Web
$listener = New-Object System.Net.HttpListener
$listener.Prefixes.Add("http://127.0.0.1:$Port/")
$listener.Start()

function Resolve-MimeType {
    param([string]$Path)

    $ext = [System.IO.Path]::GetExtension($Path).ToLowerInvariant()
    switch ($ext) {
        '.html' { return 'text/html; charset=utf-8' }
        '.js' { return 'application/javascript; charset=utf-8' }
        '.css' { return 'text/css; charset=utf-8' }
        '.json' { return 'application/json; charset=utf-8' }
        '.txt' { return 'text/plain; charset=utf-8' }
        '.xml' { return 'application/xml; charset=utf-8' }
        '.woff' { return 'font/woff' }
        '.woff2' { return 'font/woff2' }
        '.ttf' { return 'font/ttf' }
        '.eot' { return 'application/vnd.ms-fontobject' }
        '.svg' { return 'image/svg+xml' }
        '.png' { return 'image/png' }
        '.jpg' { return 'image/jpeg' }
        '.jpeg' { return 'image/jpeg' }
        '.gif' { return 'image/gif' }
        '.ico' { return 'image/x-icon' }
        default { return 'application/octet-stream' }
    }
}

try {
    while ($listener.IsListening) {
        $context = $null
        try {
            $context = $listener.GetContext()
            $relative = [System.Web.HttpUtility]::UrlDecode($context.Request.Url.AbsolutePath.TrimStart('/'))
            if ([string]::IsNullOrWhiteSpace($relative)) {
                $relative = 'circuitjs.html'
            }

            $filePath = Join-Path $RootPath $relative.Replace('/', '\')
            if (Test-Path -LiteralPath $filePath -PathType Container) {
                $filePath = Join-Path $filePath 'index.html'
            }

            if (-not (Test-Path -LiteralPath $filePath -PathType Leaf)) {
                $context.Response.StatusCode = 404
                $context.Response.Close()
                continue
            }

            $bytes = [System.IO.File]::ReadAllBytes($filePath)
            $context.Response.ContentType = Resolve-MimeType $filePath
            $context.Response.ContentLength64 = $bytes.Length
            $context.Response.OutputStream.Write($bytes, 0, $bytes.Length)
            $context.Response.OutputStream.Flush()
            $context.Response.Close()
        } catch {
            if ($context -and $context.Response) {
                try {
                    $context.Response.StatusCode = 500
                    $context.Response.Close()
                } catch {}
            }
            continue
        }
    }
} finally {
    if ($listener.IsListening) {
        $listener.Stop()
    }
    $listener.Close()
}
'@
    Set-Content -LiteralPath $serverScript -Value $scriptText -Encoding utf8

    $args = @("-NoProfile", "-ExecutionPolicy", "Bypass", "-File", $serverScript, "-RootPath", $Root, "-Port", "$ServerPort")
    return Start-Process -FilePath "powershell" -ArgumentList $args -PassThru -WindowStyle Hidden
}

function Start-LocalServer {
    param(
        [string]$Root,
        [int]$PreferredPort
    )

    $attempts = @()
    if ($PreferredPort -gt 0) {
        $attempts = @($PreferredPort, 8000, 8001, 8002, 8003, 8080, 8081, 9000, 9001) | Select-Object -Unique
    } else {
        $attempts = 8000, 8001, 8002, 8003, 8080, 8081, 9000, 9001
    }

    foreach ($candidate in $attempts) {
        if (-not (Test-PortAvailable $candidate)) {
            continue
        }

        $proc = Start-EmbeddedServerProcess -Root $Root -ServerPort $candidate
        if (-not $proc) {
            continue
        }

        $ready = Test-HttpReady -Port $candidate

        if ($ready) {
            Log-Info "Using embedded local server on port $candidate"
            return @{ Process = $proc; Port = $candidate; Persistent = $true }
        }

        if (-not $proc.HasExited) {
            Stop-Process -Id $proc.Id -Force -ErrorAction SilentlyContinue
        }
    }

    return $null
}

function Resolve-BrowserPath {
    $pf86 = ${env:ProgramFiles(x86)}
    if (-not $pf86) {
        $pf86 = $env:ProgramFiles
    }

    $candidates = @()
    $candidates += Join-Path $env:ProgramFiles "Google\Chrome\Application\chrome.exe"
    $candidates += Join-Path $env:ProgramFiles "Microsoft\Edge\Application\msedge.exe"
    if ($env:ProgramFiles -ne $pf86) {
        $candidates += Join-Path $pf86 "Google\Chrome\Application\chrome.exe"
        $candidates += Join-Path $pf86 "Microsoft\Edge\Application\msedge.exe"
    }

    foreach ($candidate in $candidates) {
        if (Test-Path $candidate) {
            return $candidate
        }
    }
    return $null
}

function Resolve-WebAppProfileDir {
    $profileDir = Join-Path $env:LOCALAPPDATA "CircuitSimulatorWebAppProfile"
    if (-not (Test-Path $profileDir)) {
        New-Item -ItemType Directory -Path $profileDir -Force | Out-Null
    }
    return $profileDir
}

$browser = Resolve-BrowserPath
$server = $null
$serverPort = $null

if (-not $NoServer) {
    $serverInfo = Start-LocalServer -Root $scriptRoot -PreferredPort $Port
    if ($serverInfo) {
        $server = $serverInfo.Process
        $serverPort = $serverInfo.Port
        $launchName = [System.IO.Path]::GetFileName($launchFile)
        $url = "http://127.0.0.1:$serverPort/$launchName"
        if ($Simple) {
            if ($launchName -eq "offline-home.html") {
                $url = "http://127.0.0.1:$serverPort/circuitjs.html"
            }
            if ($url.Contains('?')) {
                $url += "&hideSidebar=true"
            } else {
                $url += "?hideSidebar=true"
            }
        }
    } else {
        Log-Info "No local web server could be started; launching from the file URL instead."
    }
}

try {
    if ($browser) {
        $profileDir = Resolve-WebAppProfileDir
        $browserArgs = @(
            "--user-data-dir=$profileDir",
            "--no-first-run",
            "--no-default-browser-check",
            "--app=$url"
        )
        if (-not $server) {
            $browserArgs += "--allow-file-access-from-files"
        }

        $browserProcess = Start-Process -FilePath $browser -ArgumentList $browserArgs -PassThru

        if ($server) {
            Log-Info "Local server is running at http://127.0.0.1:$serverPort/"
            Log-Info "Launcher will keep the local server alive for up to 8 hours."

            try {
                $browserProcess.WaitForExit()
            } catch {
            }
            Start-Sleep -Seconds 28800
        }
    } else {
        Start-Process $url
        if ($server) {
            Log-Info "Browser started with default app handler; keeping local server alive for up to 8 hours."
            Start-Sleep -Seconds 28800
        }
    }
} finally {
    if ($server -and -not $serverInfo.Persistent) {
        if (-not $server.HasExited) {
            Stop-Process -Id $server.Id -Force -ErrorAction SilentlyContinue
        }
    }
}
