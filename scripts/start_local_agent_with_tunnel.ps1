param(
  [string]$PythonExe = "python",
  [Parameter(ValueFromRemainingArguments = $true)]
  [string[]]$Ignored
)

Write-Host "This script no longer starts tunnels automatically."
Write-Host "Use start_local_agent.ps1 to start the agent, then start_local_agent_tunnel.ps1 on-demand."

& (Join-Path $PSScriptRoot "start_local_agent.ps1") -PythonExe $PythonExe
