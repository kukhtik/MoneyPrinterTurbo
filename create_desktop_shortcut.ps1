# create_desktop_shortcut.ps1
# Creates a Desktop shortcut named "Storybeam" pointing to start_storybeam.bat.
# Run once after cloning: powershell -ExecutionPolicy Bypass -File create_desktop_shortcut.ps1

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$BatFile   = Join-Path $ScriptDir "start_storybeam.bat"
$Desktop   = [System.Environment]::GetFolderPath("Desktop")
$LnkPath   = Join-Path $Desktop "Storybeam.lnk"

$Shell    = New-Object -ComObject WScript.Shell
$Shortcut = $Shell.CreateShortcut($LnkPath)
$Shortcut.TargetPath       = $BatFile
$Shortcut.WorkingDirectory = $ScriptDir
$Shortcut.Description      = "Start Storybeam AI Video Generator"
$Shortcut.Save()

Write-Host "Shortcut created: $LnkPath"
