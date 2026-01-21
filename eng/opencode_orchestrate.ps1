param(
    [Parameter(Mandatory=$true)] [string[]]$Contracts,
    [string]$Adapter = "tools/opencode_adapter/opencode_adapter.py",
    [string]$LogFile = "opencode_orchestrate.log",
    [switch]$DryRun,
    [ValidateSet("console", "email", "discord", "slack")] [string]$Notify = "console",
    [string[]]$Chain
)

$ErrorActionPreference = 'Stop'

Write-Host "[Orchestrate] Processing contracts: $($Contracts -join ', ')" -ForegroundColor Cyan

foreach ($contract in $Contracts) {
    $cmd = "python $Adapter `"$contract`" --log $LogFile --notify $Notify"
    if ($DryRun) { $cmd += " --dry-run" }
    if ($Chain) { $cmd += " --chain $($Chain -join ' ')" }
    Write-Host "[Orchestrate] Running: $cmd" -ForegroundColor Yellow
    try {
        Invoke-Expression $cmd
    } catch {
        Write-Host "[Orchestrate] ERROR: $($_.Exception.Message)" -ForegroundColor Red
        Add-Content -Path $LogFile -Value "[ERROR] $($contract): $($_.Exception.Message)"
    }
}

Write-Host "[Orchestrate] All contracts processed. Log: $LogFile" -ForegroundColor Green
