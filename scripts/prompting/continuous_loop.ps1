# Gemini Phase X: Continuous Build Ignition Switch
# Run this from your PowerShell terminal to enable hands-free development.

Write-Host "--- AAS CONTINUOUS BUILD ENGINE STARTING ---" -ForegroundColor Cyan

while ($true) {
    # 1. Update queue, archive done items, and refill from Omni-Map/Backlog
    Write-Host "`n[$(Get-Date -Format 'HH:mm:ss')] Watchdog: Synchronizing state..." -ForegroundColor Gray
    python scripts/prompting/watchdog_loop.py --min-pending 50 --max-cycles 1

    # 2. Trigger the Gemini Agent to process the next highly-scoped work packet
    Write-Host "[$(Get-Date -Format 'HH:mm:ss')] Gemini: Executing next work packet..." -ForegroundColor Yellow
    if (Test-Path ".\docs\planning\prompting\GEMINI_NEXT_ORDER_AUTO.md") {
        Get-Content ".\docs\planning\prompting\GEMINI_NEXT_ORDER_AUTO.md" -Raw | python scripts/prompting/lmstudio_agent.py
    } else {
        Write-Host "Queue empty. Waiting for tasks..." -ForegroundColor DarkGray
    }

    # 3. Prevent API hammering with a short cooldown
    Write-Host "[$(Get-Date -Format 'HH:mm:ss')] Cycle complete. Resting for 15s..." -ForegroundColor DarkGray
    Start-Sleep -Seconds 15
}
