param(
    [string]$ContractExample = "contracts/examples/command-batch.v1.sample.json",
    [string]$LogFile = "opencode_orchestrate.log"
)

$ErrorActionPreference = 'Stop'

Write-Host "[IntegrationTest] Running orchestration on $ContractExample" -ForegroundColor Cyan

# Run orchestration
.\eng\opencode_orchestrate.ps1 -Contracts @($ContractExample) -LogFile $LogFile

# Check log for success/error
if (Test-Path $LogFile) {
    $logContent = Get-Content -Path $LogFile -Raw
    if ($logContent -match "ERROR") {
        Write-Host "[IntegrationTest] Errors found in log:" -ForegroundColor Red
        $logContent | Select-String "ERROR" | ForEach-Object { Write-Host $_.Line -ForegroundColor Red }
        exit 1
    } elseif ($logContent -match "success" -or $logContent -match "processed") {
        Write-Host "[IntegrationTest] Orchestration succeeded." -ForegroundColor Green
    } else {
        Write-Host "[IntegrationTest] No success or error markers found in log." -ForegroundColor Yellow
    }
} else {
    Write-Host "[IntegrationTest] Log file not found: $LogFile" -ForegroundColor Red
    exit 1
}

# Check for archived or deadlettered contract
$archiveDir = "artifacts/ipc/commands/archive"
$deadletterDir = "artifacts/ipc/commands/deadletter"
$contractName = [IO.Path]::GetFileName($ContractExample)
$archived = Test-Path (Join-Path $archiveDir $contractName)
$deadlettered = Test-Path (Join-Path $deadletterDir $contractName)

if ($archived) {
    Write-Host "[IntegrationTest] Contract archived: $contractName" -ForegroundColor Green
} elseif ($deadlettered) {
    Write-Host "[IntegrationTest] Contract deadlettered: $contractName" -ForegroundColor Yellow
} else {
    Write-Host "[IntegrationTest] Contract not found in archive or deadletter." -ForegroundColor Red
    exit 1
}
