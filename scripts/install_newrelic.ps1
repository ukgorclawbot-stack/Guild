param(
    [string]$EnvFile = (Join-Path (Split-Path -Parent $PSCommandPath) "..\.env"),
    [string[]]$AllowedKeys = @("NEW_RELIC_API_KEY", "NEW_RELIC_ACCOUNT_ID")
)

$envPath = Resolve-Path -Path $EnvFile -ErrorAction SilentlyContinue
if (-not $envPath) {
    Write-Error "Env file not found: $EnvFile"
    exit 1
}

Get-Content $envPath | ForEach-Object {
    $line = $_.Trim()
    if ($line -eq "" -or $line.StartsWith("#")) { return }

    if ($line -match '^\s*([^=:\s]+)\s*[:=]\s*(.*)\s*$') {
        $key = $matches[1]
        $val = $matches[2].Trim()
        $val = $val.Trim("'").Trim('"')
        if ($AllowedKeys -contains $key) {
            [Environment]::SetEnvironmentVariable($key, $val, "Process")
        }
    }
}

if (-not $env:NEW_RELIC_API_KEY -or -not $env:NEW_RELIC_ACCOUNT_ID) {
    Write-Error "Missing NEW_RELIC_API_KEY or NEW_RELIC_ACCOUNT_ID in env"
    exit 1
}

[Net.ServicePointManager]::SecurityProtocol = `
    [Net.SecurityProtocolType]::Tls12 -bor [Net.SecurityProtocolType]::Tls

$installPath = Join-Path $env:TEMP "install_newrelic.ps1"
Invoke-WebRequest -Uri "https://download.newrelic.com/install/newrelic-cli/scripts/install.ps1" `
    -OutFile $installPath

& PowerShell.exe -ExecutionPolicy Bypass -File $installPath

$nrCli = "C:\Program Files\New Relic\New Relic CLI\newrelic.exe"
if (-not (Test-Path $nrCli)) {
    $resolved = cmd.exe /c where newrelic 2>$null
    if ($resolved) {
        $nrCli = $resolved.Split([Environment]::NewLine)[0].Trim()
    }
}
if (-not (Test-Path $nrCli)) {
    Write-Error "New Relic CLI not found. Rerun in an elevated PowerShell window."
    exit 1
}

& $nrCli install -y
