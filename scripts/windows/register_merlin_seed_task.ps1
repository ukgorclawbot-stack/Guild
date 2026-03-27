param(
    [string]$TaskName = "AAS Merlin Seed",
    [string]$RepoPath = "D:\\Dev library\\AaroneousAutomationSuite",
    [string]$Endpoint = "http://100.110.74.113:1234",
    [int]$Target = 50000,
    [int]$Increment = 500,
    [int]$Repeat = 13,
    [int]$CpuMax = 75,
    [int]$MemMax = 80,
    [double]$SleepSeconds = 0.25,
    [double]$DelaySeconds = 5,
    [double]$ResourceWait = 5,
    [int]$EtaWindow = 5,
    [switch]$Notify,
    [switch]$RunNow
)

$logsPath = Join-Path $RepoPath "logs"
if (-not (Test-Path $logsPath)) {
    New-Item -ItemType Directory -Path $logsPath -Force | Out-Null
}

$drive = $RepoPath.Substring(0, 1).ToLower()
$pathRest = $RepoPath.Substring(2).TrimStart("\")
$repoWsl = ("/mnt/$drive/" + ($pathRest -replace "\\", "/"))

$cmd = @"
cd '$repoWsl' && .venv/bin/python scripts/run_merlin_seed_until.py --endpoint $Endpoint --prompt-set scripts/eval/prompts_guild.json --target $Target --increment $Increment --repeat $Repeat --eta-window $EtaWindow --resource-aware --cpu-max $CpuMax --mem-max $MemMax --resource-wait $ResourceWait --sleep $SleepSeconds --delay $DelaySeconds $(if ($Notify) { '--notify-on-complete' } else { '' }) >> logs/merlin_seed_task.log 2>&1
"@

$wslExe = "$env:WINDIR\System32\wsl.exe"
$wslArgs = "-e bash -lc `"$cmd`""

$action = New-ScheduledTaskAction -Execute $wslExe -Argument $wslArgs
$trigger = New-ScheduledTaskTrigger -AtLogOn
$principal = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType Interactive -RunLevel Highest
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -ExecutionTimeLimit ([TimeSpan]::Zero)

Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger -Principal $principal -Settings $settings -Force | Out-Null

Write-Host "Scheduled task created: $TaskName"
Write-Host "Command: $wslExe $wslArgs"

if ($RunNow) {
    Start-ScheduledTask -TaskName $TaskName
    Write-Host "Task started."
}
