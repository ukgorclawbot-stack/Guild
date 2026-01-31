param(
  [string]$RepoRoot = "C:\Dev library\AaroneousAutomationSuite",
  [string]$BaseUrl = "",
  [string]$Platform = "windows-x86_64",
  [string]$Repo = "Aarogaming/AaroneousAutomationSuite",
  [string]$ReleaseTag = "",
  [bool]$UploadToGitHub = $true
)

$ErrorActionPreference = "Stop"

function Require-EnvVar {
  param([string]$Name)
  if (-not $env:$Name -or $env:$Name.Trim().Length -eq 0) {
    throw "Missing environment variable: $Name"
  }
}

function Get-GitHubToken {
  if ($env:GITHUB_TOKEN -and $env:GITHUB_TOKEN.Trim().Length -gt 0) {
    return $env:GITHUB_TOKEN.Trim()
  }
  if ($env:GITHUB_PAT -and $env:GITHUB_PAT.Trim().Length -gt 0) {
    return $env:GITHUB_PAT.Trim()
  }
  if ($env:GITHUB_TOKEN_ALT -and $env:GITHUB_TOKEN_ALT.Trim().Length -gt 0) {
    return $env:GITHUB_TOKEN_ALT.Trim()
  }
  return ""
}

function Invoke-GitHubApi {
  param(
    [string]$Method,
    [string]$Url,
    $Body = $null
  )
  $headers = @{
    Authorization = "token $script:GitHubToken"
    "User-Agent" = "AAS-Release-Script"
    Accept = "application/vnd.github+json"
  }
  if ($Body -ne $null) {
    return Invoke-RestMethod -Method $Method -Uri $Url -Headers $headers -Body ($Body | ConvertTo-Json -Depth 10) -ContentType "application/json"
  }
  return Invoke-RestMethod -Method $Method -Uri $Url -Headers $headers
}

if (-not (Test-Path $RepoRoot)) {
  throw "Repo root not found: $RepoRoot"
}

$configPath = Join-Path $RepoRoot "dashboard\src-tauri\tauri.conf.json"
if (-not (Test-Path $configPath)) {
  throw "tauri.conf.json not found: $configPath"
}

$config = Get-Content $configPath -Raw | ConvertFrom-Json
$version = $config.version
if (-not $version) {
  throw "Failed to read version from $configPath"
}

if (-not $BaseUrl -or $BaseUrl.Trim().Length -eq 0) {
  $BaseUrl = "https://github.com/Aarogaming/AaroneousAutomationSuite/releases/download/v$version"
}

if (-not $ReleaseTag -or $ReleaseTag.Trim().Length -eq 0) {
  $ReleaseTag = "v$version"
}

Require-EnvVar -Name "TAURI_PRIVATE_KEY_PATH"
Require-EnvVar -Name "TAURI_PRIVATE_KEY_PASSWORD"

$dashboardDir = Join-Path $RepoRoot "dashboard"
Push-Location $dashboardDir
try {
  if (-not (Test-Path "node_modules")) {
    npm install
  }
  npm run tauri:build
} finally {
  Pop-Location
}

$bundleDir = Join-Path $RepoRoot "dashboard\src-tauri\target\release\bundle"
if (-not (Test-Path $bundleDir)) {
  throw "Bundle directory not found: $bundleDir"
}

$msi = Get-ChildItem -Path (Join-Path $bundleDir "msi") -Filter *.msi -Recurse | Select-Object -First 1
$nsis = Get-ChildItem -Path (Join-Path $bundleDir "nsis") -Filter *.exe -Recurse | Select-Object -First 1

if (-not $msi) {
  throw "MSI bundle not found under $bundleDir"
}
if (-not $nsis) {
  throw "NSIS bundle not found under $bundleDir"
}

Push-Location $dashboardDir
try {
  npx tauri signer sign $msi.FullName
  npx tauri signer sign $nsis.FullName
} finally {
  Pop-Location
}

$msiSig = Get-Content ($msi.FullName + ".sig") -Raw
$nsisSig = Get-Content ($nsis.FullName + ".sig") -Raw

$latest = [ordered]@{
  version = $version
  notes = "Fresh release with new updater key."
  pub_date = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
  platforms = [ordered]@{
    $Platform = [ordered]@{
      signature = $msiSig.Trim()
      url = "$BaseUrl/$($msi.Name)"
    }
    "$Platform-nsis" = [ordered]@{
      signature = $nsisSig.Trim()
      url = "$BaseUrl/$($nsis.Name)"
    }
  }
}

$latestPath = Join-Path $bundleDir "latest.json"
$latest | ConvertTo-Json -Depth 5 | Out-File -FilePath $latestPath -Encoding utf8

Write-Host "Release artifacts ready:"
Write-Host "MSI:  $($msi.FullName)"
Write-Host "MSI sig: $($msi.FullName).sig"
Write-Host "NSIS: $($nsis.FullName)"
Write-Host "NSIS sig: $($nsis.FullName).sig"
Write-Host "latest.json: $latestPath"

if (-not $UploadToGitHub) {
  exit 0
}

$script:GitHubToken = Get-GitHubToken
if (-not $script:GitHubToken -or $script:GitHubToken.Trim().Length -eq 0) {
  throw "Missing GitHub token. Set GITHUB_TOKEN or GITHUB_PAT in your environment."
}

$apiBase = "https://api.github.com/repos/$Repo"

try {
  $release = Invoke-GitHubApi -Method "GET" -Url "$apiBase/releases/tags/$ReleaseTag"
} catch {
  $release = $null
}

if (-not $release) {
  $releaseBody = @{
    tag_name = $ReleaseTag
    name = $ReleaseTag
    body = "Automated release $ReleaseTag"
    draft = $false
    prerelease = $false
  }
  $release = Invoke-GitHubApi -Method "POST" -Url "$apiBase/releases" -Body $releaseBody
}

$assets = Invoke-GitHubApi -Method "GET" -Url "$apiBase/releases/$($release.id)/assets"
function Remove-AssetIfExists {
  param([string]$Name)
  $existing = $assets | Where-Object { $_.name -eq $Name }
  if ($existing) {
    Invoke-GitHubApi -Method "DELETE" -Url "$apiBase/releases/assets/$($existing.id)" | Out-Null
  }
}

Remove-AssetIfExists -Name $msi.Name
Remove-AssetIfExists -Name ($msi.Name + ".sig")
Remove-AssetIfExists -Name $nsis.Name
Remove-AssetIfExists -Name ($nsis.Name + ".sig")
Remove-AssetIfExists -Name "latest.json"

$uploadBase = "https://uploads.github.com/repos/$Repo/releases/$($release.id)/assets?name="
$headers = @{
  Authorization = "token $script:GitHubToken"
  "User-Agent" = "AAS-Release-Script"
  Accept = "application/vnd.github+json"
}

Invoke-RestMethod -Method "POST" -Uri ($uploadBase + [Uri]::EscapeDataString($msi.Name)) -Headers $headers -InFile $msi.FullName -ContentType "application/octet-stream" | Out-Null
Invoke-RestMethod -Method "POST" -Uri ($uploadBase + [Uri]::EscapeDataString($msi.Name + ".sig")) -Headers $headers -InFile ($msi.FullName + ".sig") -ContentType "application/octet-stream" | Out-Null
Invoke-RestMethod -Method "POST" -Uri ($uploadBase + [Uri]::EscapeDataString($nsis.Name)) -Headers $headers -InFile $nsis.FullName -ContentType "application/octet-stream" | Out-Null
Invoke-RestMethod -Method "POST" -Uri ($uploadBase + [Uri]::EscapeDataString($nsis.Name + ".sig")) -Headers $headers -InFile ($nsis.FullName + ".sig") -ContentType "application/octet-stream" | Out-Null
Invoke-RestMethod -Method "POST" -Uri ($uploadBase + "latest.json") -Headers $headers -InFile $latestPath -ContentType "application/json" | Out-Null

Write-Host "Uploaded assets to release $ReleaseTag"
