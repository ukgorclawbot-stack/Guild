$WshShell = New-Object -comObject WScript.Shell
$DesktopPath = [Environment]::GetFolderPath("Desktop")
$Shortcut = $WshShell.CreateShortcut("$DesktopPath\AAS Mission Control.lnk")
$Shortcut.TargetPath = "$pwd\launch_aas.bat"
$Shortcut.WorkingDirectory = "$pwd"
$Shortcut.IconLocation = "$pwd\dashboard\src-tauri\icons\icon.ico"
$Shortcut.Description = "Launch Aaroneous Automation Suite Mission Control"
$Shortcut.Save()
Write-Host "Shortcut created successfully at $DesktopPath\AAS Mission Control.lnk"
