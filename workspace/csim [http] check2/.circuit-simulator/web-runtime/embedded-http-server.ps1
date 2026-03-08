param(
    [string]$RootPath,
    [int]$Port
)

$ErrorActionPreference = "Stop"
$rootFull = [System.IO.Path]::GetFullPath($RootPath)

function Decode-RelativePath {
    param([string]$RawPath)

    $decoded = $RawPath
    try {
        $decoded = [System.Uri]::UnescapeDataString($RawPath.Replace('+', '%20'))
    } catch {
    }

    if (($null -eq $decoded) -or ($decoded -eq "")) {
        return "circuitjs.html"
    }
    return $decoded
}

function Get-MimeType {
    param([string]$Path)

    $ext = [System.IO.Path]::GetExtension($Path).ToLowerInvariant()
    switch ($ext) {
        '.html' { return 'text/html; charset=utf-8' }
        '.js' { return 'application/javascript; charset=utf-8' }
        '.css' { return 'text/css; charset=utf-8' }
        '.json' { return 'application/json; charset=utf-8' }
        '.txt' { return 'text/plain; charset=utf-8' }
        '.xml' { return 'application/xml; charset=utf-8' }
        '.svg' { return 'image/svg+xml' }
        '.png' { return 'image/png' }
        '.jpg' { return 'image/jpeg' }
        '.jpeg' { return 'image/jpeg' }
        '.gif' { return 'image/gif' }
        '.ico' { return 'image/x-icon' }
        '.woff' { return 'font/woff' }
        '.woff2' { return 'font/woff2' }
        default { return 'application/octet-stream' }
    }
}

$listener = New-Object System.Net.HttpListener
$listener.Prefixes.Add("http://127.0.0.1:$Port/")
$listener.Start()

try {
    while ($listener.IsListening) {
        $context = $listener.GetContext()
        try {
            $relative = Decode-RelativePath -RawPath ($context.Request.Url.AbsolutePath.TrimStart('/'))
            $relative = $relative.Replace('/', '\')
            $candidate = Join-Path $rootFull $relative
            $fullPath = [System.IO.Path]::GetFullPath($candidate)

            if (($fullPath.Length -lt $rootFull.Length) -or ($fullPath.Substring(0, $rootFull.Length).ToLowerInvariant() -ne $rootFull.ToLowerInvariant())) {
                $context.Response.StatusCode = 403
                $context.Response.Close()
                continue
            }

            if (Test-Path -LiteralPath $fullPath -PathType Container) {
                $fullPath = Join-Path $fullPath "index.html"
            }

            if (-not (Test-Path -LiteralPath $fullPath -PathType Leaf)) {
                $context.Response.StatusCode = 404
                $context.Response.Close()
                continue
            }

            $bytes = [System.IO.File]::ReadAllBytes($fullPath)
            $context.Response.StatusCode = 200
            $context.Response.ContentType = Get-MimeType -Path $fullPath
            $context.Response.ContentLength64 = $bytes.Length
            $context.Response.OutputStream.Write($bytes, 0, $bytes.Length)
            $context.Response.OutputStream.Flush()
            $context.Response.Close()
        } catch {
            try {
                $context.Response.StatusCode = 500
                $context.Response.Close()
            } catch {
            }
        }
    }
} finally {
    if ($listener.IsListening) {
        $listener.Stop()
    }
    $listener.Close()
}