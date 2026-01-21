schtasks /Create /TN "AAS Tray" /TR ""D:\Dev library\AaroneousAutomationSuite\scripts\launch_tray_wsl.cmd"" /SC ONLOGON /RL LIMITED /F
schtasks /Query /TN "AAS Tray"
