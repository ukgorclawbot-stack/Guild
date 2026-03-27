param(
  [string]$LogRoot = "$env:USERPROFILE\.local\share\opencode\log",
  [string]$Pattern = "context_length_exceeded|ContextOverflowError|session\.error|APIError",
  [int]$Tail = 200
)

$ErrorActionPreference = "SilentlyContinue"

if (-not (Test-Path $LogRoot)) {
  Write-Host "OpenCode log dir not found: $LogRoot"
  exit 1
}

$files = Get-ChildItem -Path $LogRoot -Recurse -File | Sort-Object LastWriteTime -Descending
if (-not $files) {
  Write-Host "No OpenCode log files found under: $LogRoot"
  exit 1
}

$target = $files[0].FullName
Write-Host "Watching: $target"
Write-Host "Pattern:  $Pattern"

Get-Content -Path $target -Tail $Tail -Wait |
  Select-String -Pattern $Pattern |
  ForEach-Object {
    $line = $_.Line
    $ts = (Get-Date).ToString("s")
    Write-Host "[$ts] $line"
  }
