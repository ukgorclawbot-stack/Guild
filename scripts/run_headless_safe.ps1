param(
  [ValidateRange(0, 4)][int]$BootstrapMaxDepth = 1,
  [switch]$ExecuteBootstrap,
  [switch]$RunAutopilot,
  [ValidateRange(1, 15)][int]$AutopilotTimeBudgetMin = 3,
  [ValidateRange(30, 300)][int]$AgentStartupTimeoutSec = 120,
  [string]$PythonExe = "python"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

function Require-Path {
  param([string]$Path, [string]$Description)
  if (-not (Test-Path -LiteralPath $Path)) {
    throw "$Description not found: $Path"
  }
}

function Get-LastExitCodeSafe {
  if (Get-Variable -Name LASTEXITCODE -Scope Global -ErrorAction SilentlyContinue) {
    return [int]$global:LASTEXITCODE
  }
  return 0
}

function Quote-BashLiteral {
  param([string]$Value)
  $replacement = "'" + '"' + "'" + '"' + "'"
  $escaped = $Value.Replace("'", $replacement)
  return "'" + $escaped + "'"
}

function Convert-ToWslPath {
  param([string]$WindowsPath)
  $full = [System.IO.Path]::GetFullPath($WindowsPath)
  $normalized = $full -replace "\\", "/"
  if ($normalized -match "^([A-Za-z]):/(.*)$") {
    $drive = $matches[1].ToLowerInvariant()
    $tail = $matches[2]
    if ([string]::IsNullOrWhiteSpace($tail)) {
      return "/mnt/$drive"
    }
    return "/mnt/$drive/$tail"
  }
  throw "Unable to convert to WSL path: $WindowsPath"
}

function Read-TrimmedText {
  param([string]$Path)
  if (-not (Test-Path -LiteralPath $Path)) {
    return $null
  }
  $first = Get-Content -LiteralPath $Path -ErrorAction SilentlyContinue | Select-Object -First 1
  if ($null -eq $first) {
    return $null
  }
  return $first.Trim()
}

function Limit-Text {
  param(
    [string]$Text,
    [int]$MaxChars = 12000,
    [int]$MaxLines = 200
  )
  if ($null -eq $Text) {
    return ""
  }
  $normalized = $Text -replace "`r`n", "`n"
  $lines = $normalized -split "`n"
  if ($lines.Length -gt $MaxLines) {
    $lines = $lines[0..($MaxLines - 1)] + @("... (truncated)")
  }
  $joined = ($lines -join "`n")
  if ($joined.Length -gt $MaxChars) {
    return $joined.Substring(0, $MaxChars) + "`n... (truncated)"
  }
  return $joined
}

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$maelstromRoot = (Resolve-Path (Join-Path $repoRoot "Maelstrom")).Path

$startScript = Join-Path $repoRoot "scripts\start_local_agent.ps1"
$statusScript = Join-Path $repoRoot "scripts\local_agent_status.ps1"
$stopScript = Join-Path $repoRoot "scripts\stop_local_agent_host.ps1"
$bootstrapScript = Join-Path $maelstromRoot "scripts\bootstrap_bottom_up.sh"
$runnerScript = Join-Path $maelstromRoot "scripts\run_repo_alignment_bottom_up.sh"
$autopilotScript = Join-Path $repoRoot "tools\opencode_autopilot\autopilot.py"

Require-Path -Path $startScript -Description "Start script"
Require-Path -Path $statusScript -Description "Status script"
Require-Path -Path $stopScript -Description "Stop script"
Require-Path -Path $bootstrapScript -Description "Bootstrap script"
Require-Path -Path $runnerScript -Description "Bottom-up runner script"
Require-Path -Path $autopilotScript -Description "Autopilot script"

if (-not (Get-Command wsl.exe -ErrorAction SilentlyContinue)) {
  throw "wsl.exe not found on PATH."
}
$wslExe = Join-Path $env:WINDIR "System32\wsl.exe"
if (-not (Test-Path -LiteralPath $wslExe)) {
  $wslExe = (Get-Command wsl.exe -ErrorAction SilentlyContinue | Select-Object -First 1).Source
}
if (-not $wslExe) {
  throw "Unable to locate wsl.exe."
}

$hostPowerShell = Join-Path $env:WINDIR "System32\WindowsPowerShell\v1.0\powershell.exe"
if (-not (Test-Path -LiteralPath $hostPowerShell)) {
  $hostPowerShell = (Get-Command powershell.exe -ErrorAction SilentlyContinue | Select-Object -First 1).Source
}
if (-not $hostPowerShell) {
  throw "Unable to locate powershell.exe for detached start."
}

$starterPython = Join-Path $repoRoot ".venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $starterPython)) {
  if (Get-Command python.exe -ErrorAction SilentlyContinue) {
    $starterPython = (Get-Command python.exe -ErrorAction SilentlyContinue | Select-Object -First 1).Source
  } elseif (Get-Command py.exe -ErrorAction SilentlyContinue) {
    $starterPython = (Get-Command py.exe -ErrorAction SilentlyContinue | Select-Object -First 1).Source
  } else {
    throw "No usable Windows Python interpreter found for start_local_agent.ps1."
  }
}

$timestamp = Get-Date -Format "yyyyMMddTHHmmss"
$logDir = Join-Path $repoRoot "logs"
New-Item -ItemType Directory -Path $logDir -Force | Out-Null

$runLog = Join-Path $logDir "run_headless_safe_${timestamp}.log"
$stopLog = Join-Path $logDir "run_headless_safe_${timestamp}_stop_local_agent.log"
$starterStdoutLog = Join-Path $logDir "run_headless_safe_${timestamp}_start_local_agent.stdout.log"
$starterStderrLog = Join-Path $logDir "run_headless_safe_${timestamp}_start_local_agent.stderr.log"
$statusLog = Join-Path $logDir "run_headless_safe_${timestamp}_local_agent_status.log"
$healthLog = Join-Path $logDir "run_headless_safe_${timestamp}_health.json"
$systemInfoLog = Join-Path $logDir "run_headless_safe_${timestamp}_system_info.json"
$bootstrapDryOutLog = Join-Path $logDir "run_headless_safe_${timestamp}_bootstrap_dry_run.log"
$bootstrapExecOutLog = Join-Path $logDir "run_headless_safe_${timestamp}_bootstrap_execute.log"
$autopilotLog = Join-Path $logDir "run_headless_safe_${timestamp}_autopilot.log"
$summaryLog = Join-Path $logDir "run_headless_safe_${timestamp}_summary.txt"

function Write-RunLine {
  param([string]$Message)
  $line = "{0} {1}" -f (Get-Date -Format "o"), $Message
  Add-Content -LiteralPath $runLog -Value $line
  Write-Host $line
}

function Invoke-WslBash {
  param(
    [string]$Label,
    [string]$BashCommand,
    [string]$OutputLogPath,
    [switch]$AllowFailure
  )

  Write-RunLine "Starting $Label"
  $tmpStdout = Join-Path $logDir ("run_headless_safe_{0}_{1}.tmp.stdout.log" -f $timestamp, ([guid]::NewGuid().ToString("N")))
  $tmpStderr = Join-Path $logDir ("run_headless_safe_{0}_{1}.tmp.stderr.log" -f $timestamp, ([guid]::NewGuid().ToString("N")))
  $proc = $null
  $escapedBashCommand = $BashCommand.Replace('"', '\"')
  $wslArgs = "bash -lc ""$escapedBashCommand"""
  try {
    $proc = Start-Process `
      -FilePath $wslExe `
      -ArgumentList $wslArgs `
      -WorkingDirectory $repoRoot `
      -WindowStyle Hidden `
      -RedirectStandardOutput $tmpStdout `
      -RedirectStandardError $tmpStderr `
      -Wait `
      -PassThru
  } finally {
    if (-not $proc) {
      Set-Content -LiteralPath $OutputLogPath -Value "Failed to launch wsl.exe process." -Encoding utf8
    }
  }

  $stdout = if (Test-Path -LiteralPath $tmpStdout) { Get-Content -LiteralPath $tmpStdout -Raw } else { "" }
  $stderr = if (Test-Path -LiteralPath $tmpStderr) { Get-Content -LiteralPath $tmpStderr -Raw } else { "" }
  $text = ($stdout + $stderr)
  Set-Content -LiteralPath $OutputLogPath -Value $text -Encoding utf8
  Remove-Item -LiteralPath $tmpStdout -ErrorAction SilentlyContinue
  Remove-Item -LiteralPath $tmpStderr -ErrorAction SilentlyContinue

  if ($text.Trim()) {
    Write-Host $text.TrimEnd()
  }
  $exitCode = if ($proc) { $proc.ExitCode } else { 1 }
  Write-RunLine "Finished $Label (exit=$exitCode, log=$OutputLogPath)"
  if ($exitCode -ne 0 -and -not $AllowFailure.IsPresent) {
    throw "$Label failed (exit=$exitCode). See $OutputLogPath"
  }
  return $exitCode
}

Write-RunLine "Repo root: $repoRoot"
Write-RunLine "Maelstrom root: $maelstromRoot"

# Conservative local-agent guardrails for low-load operation.
$env:AAS_LOCAL_AGENT_ROOTS = "$repoRoot,$maelstromRoot"
$env:AAS_LOCAL_AGENT_MAX_LIST_ENTRIES = "500"
$env:AAS_LOCAL_AGENT_MAX_READ_BYTES = "1500000"
$env:AAS_LOCAL_AGENT_MAX_OUTPUT_CHARS = "80000"
$env:AAS_LOCAL_AGENT_QUEUE_POLL_SEC = "1.5"
$env:AAS_LOCAL_AGENT_TUNNEL_ENABLED = "false"

# Ensure extension-less command resolution remains functional in cmd.exe shells.
$defaultPathExt = ".COM;.EXE;.BAT;.CMD;.VBS;.VBE;.JS;.JSE;.WSF;.WSH;.MSC;.CPL"
$currentPathExt = [Environment]::GetEnvironmentVariable("PATHEXT", "Process")
if (-not $currentPathExt -or $currentPathExt.ToUpperInvariant().IndexOf(".EXE") -lt 0) {
  $env:PATHEXT = $defaultPathExt
}

# Ensure local agent subprocess can execute git commands for local_agent-backed autopilot.
$gitCmdDir = "C:\Program Files\Git\cmd"
if (Test-Path -LiteralPath $gitCmdDir) {
  $currentPath = [Environment]::GetEnvironmentVariable("PATH", "Process")
  if (-not $currentPath) {
    $currentPath = ""
  }
  if ($currentPath -notlike "$gitCmdDir*") {
    $env:PATH = "$gitCmdDir;$currentPath"
  }
}

Write-RunLine "Applied conservative local-agent env defaults."

$stopOutput = & $stopScript 2>&1
$stopText = ($stopOutput | Out-String)
Set-Content -LiteralPath $stopLog -Value $stopText -Encoding utf8
Write-RunLine "Stopped prior local-agent host processes (log=$stopLog)."

$escapedStartScript = $startScript.Replace("'", "''")
$escapedStarterPython = $starterPython.Replace("'", "''")
$starterArgs = @(
  "-NoProfile",
  "-ExecutionPolicy", "Bypass",
  "-Command", "& '$escapedStartScript' -PythonExe '$escapedStarterPython' -Cleanup"
)

$starterProc = $null
try {
  $starterProc = Start-Process `
    -FilePath $hostPowerShell `
    -ArgumentList $starterArgs `
    -WorkingDirectory $repoRoot `
    -WindowStyle Hidden `
    -RedirectStandardOutput $starterStdoutLog `
    -RedirectStandardError $starterStderrLog `
    -PassThru
  Write-RunLine "Triggered detached start_local_agent.ps1 (pid=$($starterProc.Id))."
} catch {
  throw "Failed to launch start_local_agent.ps1: $($_.Exception.Message)"
}

$localAgentDir = Join-Path $repoRoot "artifacts\local_agent"
$lastHostPath = Join-Path $localAgentDir "last_host.txt"
$lastPortPath = Join-Path $localAgentDir "last_port.txt"
$lastTokenPath = Join-Path $localAgentDir "last_token.txt"

$agentHost = "127.0.0.1"
$agentPort = $null
$agentToken = $null
$ready = $false
$deadline = (Get-Date).AddSeconds($AgentStartupTimeoutSec)
$starterExitedAt = $null

while ((Get-Date) -lt $deadline) {
  if ($starterProc -and $starterProc.HasExited -and -not $starterExitedAt) {
    $starterExitedAt = Get-Date
  }

  $lastHost = Read-TrimmedText -Path $lastHostPath
  if ($lastHost) {
    $agentHost = $lastHost
  }
  $agentPort = Read-TrimmedText -Path $lastPortPath
  $agentToken = Read-TrimmedText -Path $lastTokenPath

  if ($agentPort -and $agentToken) {
    try {
      $headers = @{ Authorization = "Bearer $agentToken" }
      $null = Invoke-RestMethod -Uri ("http://{0}:{1}/system/info" -f $agentHost, $agentPort) -Headers $headers -Method Get -TimeoutSec 3
      $ready = $true
      break
    } catch {
      Start-Sleep -Milliseconds 1500
    }
  } else {
    Start-Sleep -Milliseconds 1500
  }

  if ($starterExitedAt -and -not $ready) {
    $elapsedAfterExit = ((Get-Date) - $starterExitedAt).TotalSeconds
    if ($elapsedAfterExit -ge 6) {
      throw "start_local_agent.ps1 exited before local agent became ready. Check logs: $starterStdoutLog ; $starterStderrLog"
    }
  }
}

if (-not $ready) {
  throw "Local agent did not become ready within ${AgentStartupTimeoutSec}s."
}

Write-RunLine ("Local agent ready at http://{0}:{1}" -f $agentHost, $agentPort)

# Prevent start_local_agent.ps1 from lingering at its Read-Host prompt.
if ($starterProc -and -not $starterProc.HasExited) {
  try {
    Stop-Process -Id $starterProc.Id -Force -ErrorAction SilentlyContinue
    Write-RunLine "Stopped starter shell process (pid=$($starterProc.Id))."
  } catch {
    Write-RunLine "Starter shell process still running (pid=$($starterProc.Id))."
  }
}

$env:AAS_LOCAL_AGENT_TOKEN = $agentToken
$statusOutput = & $statusScript -BindHost $agentHost -Port "$agentPort" 2>&1
$statusText = ($statusOutput | Out-String)
Set-Content -LiteralPath $statusLog -Value $statusText -Encoding utf8
Write-RunLine "Wrote local agent status log: $statusLog"

$baseUrl = "http://$agentHost`:$agentPort"
$health = Invoke-RestMethod -Uri "$baseUrl/health" -Method Get -TimeoutSec 5
$systemInfo = Invoke-RestMethod -Uri "$baseUrl/system/info" -Headers @{ Authorization = "Bearer $agentToken" } -Method Get -TimeoutSec 8

$healthJson = $health | ConvertTo-Json -Depth 16
$systemInfoJson = $systemInfo | ConvertTo-Json -Depth 32
Set-Content -LiteralPath $healthLog -Value $healthJson -Encoding utf8
Set-Content -LiteralPath $systemInfoLog -Value $systemInfoJson -Encoding utf8
Write-RunLine "Wrote /health log: $healthLog"
Write-RunLine "Wrote /system/info log: $systemInfoLog"

$aasWsl = Convert-ToWslPath -WindowsPath $repoRoot
$maelstromWsl = Convert-ToWslPath -WindowsPath $maelstromRoot
$bootstrapOutWin = Join-Path $logDir "repo_alignment_${timestamp}"
$bootstrapReposWin = Join-Path $bootstrapOutWin "repos.txt"
$bootstrapExecCsvWin = Join-Path $bootstrapOutWin "bottom-up-execute.csv"

New-Item -ItemType Directory -Path $bootstrapOutWin -Force | Out-Null

$bootstrapOutWsl = Convert-ToWslPath -WindowsPath $bootstrapOutWin
$bootstrapReposWsl = Convert-ToWslPath -WindowsPath $bootstrapReposWin
$bootstrapExecCsvWsl = Convert-ToWslPath -WindowsPath $bootstrapExecCsvWin

$dryCmd = "set -euo pipefail; cd {0}; bash scripts/bootstrap_bottom_up.sh --root {1} --root {2} --max-depth {3} --write-ignore --out-dir {4} --repos-file {5}" -f `
  (Quote-BashLiteral $maelstromWsl), `
  (Quote-BashLiteral $aasWsl), `
  (Quote-BashLiteral $maelstromWsl), `
  $BootstrapMaxDepth, `
  (Quote-BashLiteral $bootstrapOutWsl), `
  (Quote-BashLiteral $bootstrapReposWsl)

$null = Invoke-WslBash -Label "Maelstrom bootstrap dry-run" -BashCommand $dryCmd -OutputLogPath $bootstrapDryOutLog

if ($ExecuteBootstrap.IsPresent) {
  $execCmd = "set -euo pipefail; cd {0}; bash scripts/run_repo_alignment_bottom_up.sh --repos-file {1} --write-ignore --log-file {2}" -f `
    (Quote-BashLiteral $maelstromWsl), `
    (Quote-BashLiteral $bootstrapReposWsl), `
    (Quote-BashLiteral $bootstrapExecCsvWsl)
  $null = Invoke-WslBash -Label "Maelstrom bottom-up execute" -BashCommand $execCmd -OutputLogPath $bootstrapExecOutLog
} else {
  Set-Content -LiteralPath $bootstrapExecOutLog -Value "Execution skipped. Use -ExecuteBootstrap to run write mode." -Encoding utf8
}

$autopilotExitCode = $null
$autopilotReason = ""
if ($RunAutopilot.IsPresent) {
  Write-RunLine "Starting bounded autopilot run (iterations=1, time_budget_min=$AutopilotTimeBudgetMin)."
  $autopilotPython = Join-Path $repoRoot ".venv\Scripts\python.exe"
  if (-not (Test-Path -LiteralPath $autopilotPython)) {
    $resolvedPython = Get-Command $PythonExe -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($resolvedPython) {
      $autopilotPython = $resolvedPython.Source
    } else {
      throw "Autopilot Python interpreter not found: $PythonExe"
    }
  }

  $savedVars = @{}
  $autoEnvNames = @(
    "OPENCODE_AUTOPILOT_EXEC_MODE",
    "OPENCODE_AUTOPILOT_EXEC_BASE_URL",
    "OPENCODE_AUTOPILOT_EXEC_TOKEN",
    "OPENCODE_AUTOPILOT_REVIEW",
    "PATH"
  )
  foreach ($name in $autoEnvNames) {
    $savedVars[$name] = [Environment]::GetEnvironmentVariable($name, "Process")
  }

  $env:OPENCODE_AUTOPILOT_EXEC_MODE = "local_agent"
  $env:OPENCODE_AUTOPILOT_EXEC_BASE_URL = $baseUrl
  $env:OPENCODE_AUTOPILOT_EXEC_TOKEN = $agentToken
  $env:OPENCODE_AUTOPILOT_REVIEW = "0"

  $autoStdout = Join-Path $logDir ("run_headless_safe_{0}_{1}.tmp.autopilot.stdout.log" -f $timestamp, ([guid]::NewGuid().ToString("N")))
  $autoStderr = Join-Path $logDir ("run_headless_safe_{0}_{1}.tmp.autopilot.stderr.log" -f $timestamp, ([guid]::NewGuid().ToString("N")))
  try {
    $gitStatusStdout = Join-Path $logDir ("run_headless_safe_{0}_{1}.tmp.git_status.stdout.log" -f $timestamp, ([guid]::NewGuid().ToString("N")))
    $gitStatusStderr = Join-Path $logDir ("run_headless_safe_{0}_{1}.tmp.git_status.stderr.log" -f $timestamp, ([guid]::NewGuid().ToString("N")))
    $gitStatusProc = Start-Process `
      -FilePath "git" `
      -ArgumentList @("status", "--porcelain=v1", "--ignore-submodules=all") `
      -WorkingDirectory $repoRoot `
      -WindowStyle Hidden `
      -RedirectStandardOutput $gitStatusStdout `
      -RedirectStandardError $gitStatusStderr `
      -Wait `
      -PassThru

    $gitStatusOut = ""
    $gitStatusErr = ""
    if (Test-Path -LiteralPath $gitStatusStdout) {
      $gitStatusOut = Get-Content -LiteralPath $gitStatusStdout -Raw
    }
    if (Test-Path -LiteralPath $gitStatusStderr) {
      $gitStatusErr = Get-Content -LiteralPath $gitStatusStderr -Raw
    }
    Remove-Item -LiteralPath $gitStatusStdout -ErrorAction SilentlyContinue
    Remove-Item -LiteralPath $gitStatusStderr -ErrorAction SilentlyContinue

    if ($gitStatusProc.ExitCode -ne 0) {
      $combinedGitPreflight = "$gitStatusErr`n$gitStatusOut"
      if ($combinedGitPreflight -match "git-lfs") {
        $autopilotExitCode = 2
        $autopilotReason = "skipped: git-lfs unavailable for status preflight"
        $preflightMsg = "Autopilot skipped: git status preflight depends on git-lfs in this worktree.`n`n$(Limit-Text -Text $combinedGitPreflight)"
        Set-Content -LiteralPath $autopilotLog -Value $preflightMsg -Encoding utf8
        Write-RunLine "Autopilot skipped because git-lfs is unavailable for status preflight."
      } else {
        $autopilotExitCode = 1
        $autopilotReason = "git status preflight failed"
        $preflightMsg = "Autopilot preflight failed (`"git status --porcelain=v1 --ignore-submodules=all`").`n`n$(Limit-Text -Text $combinedGitPreflight)"
        Set-Content -LiteralPath $autopilotLog -Value $preflightMsg -Encoding utf8
      }
    } elseif (-not [string]::IsNullOrWhiteSpace($gitStatusOut)) {
      $autopilotExitCode = 2
      $autopilotReason = "skipped: dirty worktree"
      $skipMsg = "Autopilot skipped: worktree is not clean (bounded safety mode).`n`n$(Limit-Text -Text $gitStatusOut)"
      Set-Content -LiteralPath $autopilotLog -Value $skipMsg -Encoding utf8
      Write-RunLine "Autopilot skipped because worktree is dirty."
    } else {
      $autoProc = Start-Process `
        -FilePath $autopilotPython `
        -ArgumentList @("tools/opencode_autopilot/autopilot.py", "--time-budget-min", "$AutopilotTimeBudgetMin", "--iterations", "1") `
        -WorkingDirectory $repoRoot `
        -WindowStyle Hidden `
        -RedirectStandardOutput $autoStdout `
        -RedirectStandardError $autoStderr `
        -Wait `
        -PassThru
      $autopilotExitCode = $autoProc.ExitCode
      if ($autopilotExitCode -eq 0) {
        $autopilotReason = "completed"
      } elseif ($autopilotExitCode -eq 2) {
        $autopilotReason = "paused"
      } else {
        $autopilotReason = "failed"
      }

      $autoText = ""
      if (Test-Path -LiteralPath $autoStdout) {
        $autoText += Get-Content -LiteralPath $autoStdout -Raw
      }
      if (Test-Path -LiteralPath $autoStderr) {
        $autoText += Get-Content -LiteralPath $autoStderr -Raw
      }
      Set-Content -LiteralPath $autopilotLog -Value $autoText -Encoding utf8
    }
  } finally {
    Remove-Item -LiteralPath $autoStdout -ErrorAction SilentlyContinue
    Remove-Item -LiteralPath $autoStderr -ErrorAction SilentlyContinue
    foreach ($name in $autoEnvNames) {
      if ($null -eq $savedVars[$name]) {
        Remove-Item "Env:$name" -ErrorAction SilentlyContinue
      } else {
        Set-Item -Path "Env:$name" -Value $savedVars[$name]
      }
    }
  }
  Write-RunLine "Autopilot finished (exit=$autopilotExitCode, log=$autopilotLog)"
} else {
  $autopilotReason = "skipped: not requested"
  Set-Content -LiteralPath $autopilotLog -Value "Autopilot skipped. Use -RunAutopilot to enable one bounded run." -Encoding utf8
}

$summaryLines = @(
  "run_log=$runLog",
  "stop_log=$stopLog",
  "starter_stdout_log=$starterStdoutLog",
  "starter_stderr_log=$starterStderrLog",
  "status_log=$statusLog",
  "health_log=$healthLog",
  "system_info_log=$systemInfoLog",
  "bootstrap_dry_log=$bootstrapDryOutLog",
  "bootstrap_exec_log=$bootstrapExecOutLog",
  "bootstrap_output_dir=$bootstrapOutWin",
  "bootstrap_repos_file=$bootstrapReposWin",
  "bootstrap_exec_csv=$bootstrapExecCsvWin",
  "autopilot_log=$autopilotLog",
  "local_agent_host=$agentHost",
  "local_agent_port=$agentPort",
  "autopilot_exit_code=$autopilotExitCode",
  "autopilot_reason=$autopilotReason"
)
Set-Content -LiteralPath $summaryLog -Value ($summaryLines -join [Environment]::NewLine) -Encoding utf8

Write-Host "run_log: $runLog"
Write-Host "stop_log: $stopLog"
Write-Host "starter_stdout_log: $starterStdoutLog"
Write-Host "starter_stderr_log: $starterStderrLog"
Write-Host "status_log: $statusLog"
Write-Host "health_log: $healthLog"
Write-Host "system_info_log: $systemInfoLog"
Write-Host "bootstrap_dry_log: $bootstrapDryOutLog"
Write-Host "bootstrap_exec_log: $bootstrapExecOutLog"
Write-Host "bootstrap_output_dir: $bootstrapOutWin"
Write-Host "bootstrap_repos_file: $bootstrapReposWin"
Write-Host "bootstrap_exec_csv: $bootstrapExecCsvWin"
Write-Host "autopilot_log: $autopilotLog"
Write-Host "summary_log: $summaryLog"
