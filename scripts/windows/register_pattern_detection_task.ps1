param(
    [string]$TaskName = "AAS_PatternDetection",
    [string]$PythonExe = "python",
    [string]$RepoRoot = "c:\Dev library\AaroneousAutomationSuite",
    [int]$WindowMinutes = 60,
    [double]$CriticalThreshold = 0.8
)

$scriptPath = Join-Path $RepoRoot "scripts\pattern_detection_job.py"
$outputDir = Join-Path $RepoRoot "pattern_detection_output"

$arguments = @(
    $scriptPath,
    "--window-minutes", $WindowMinutes,
    "--output-dir", $outputDir,
    "--critical-threshold", $CriticalThreshold
)

$action = New-ScheduledTaskAction -Execute $PythonExe -Argument ($arguments -join " ") -WorkingDirectory $RepoRoot
$trigger = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Hours 1)

Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger -Description "AAS Lane C pattern detection (hourly)" -Force | Out-Null

Write-Host "Registered scheduled task '$TaskName'"
Write-Host "Script: $scriptPath"
Write-Host "Output: $outputDir"
