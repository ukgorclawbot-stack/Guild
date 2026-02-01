@echo off
setlocal EnableExtensions

set "ROOT=%~dp0.."
pushd "%ROOT%" >nul

echo This script no longer starts tunnels automatically.
echo Use start_local_agent.cmd to start the agent, then start_local_agent_tunnel.cmd on-demand.

call "%ROOT%\scripts\start_local_agent.cmd" %*

popd
endlocal
