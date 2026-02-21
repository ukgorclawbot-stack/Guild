param(
    [string[]]$TaskNames = @("AAS Orchestrator Startup", "AAS Self Update")
)

$ErrorActionPreference = "Stop"

foreach ($taskName in $TaskNames) {
    try {
        $task = Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue
        if ($null -ne $task) {
            Unregister-ScheduledTask -TaskName $taskName -Confirm:$false -ErrorAction Stop
            Write-Host "Removed scheduled task: $taskName"
        }
        else {
            Write-Host "Scheduled task not found: $taskName"
        }
    }
    catch {
        Write-Warning "Unable to remove scheduled task '$taskName': $($_.Exception.Message)"
    }
}
