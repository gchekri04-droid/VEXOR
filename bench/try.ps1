$new = "$HOME\VEXOR-new"
$old = @("$HOME\Workspace\Apps\VEXOR") + (Get-ChildItem "$HOME\Documents","$HOME\Desktop","$HOME\Downloads","$HOME\Workspace" -Recurse -Depth 4 -Filter "Start-VEXOR.bat" -ErrorAction SilentlyContinue).DirectoryName | Where-Object { $_ -and (Test-Path "$_\.venv\Scripts\pythonw.exe") } | Select-Object -First 1
if (-not $old) { "I couldn't find your current VEXOR folder. Tell Claude: not found" } else {
  Get-Process pythonw -ErrorAction SilentlyContinue | Where-Object MainWindowTitle -eq "VEXOR" | ForEach-Object { [void]$_.CloseMainWindow() }
  Invoke-WebRequest "https://github.com/gchekri04-droid/VEXOR/archive/refs/heads/claude/new-screen.zip" -OutFile "$env:TEMP\vexor-new.zip" -UseBasicParsing
  Expand-Archive "$env:TEMP\vexor-new.zip" "$env:TEMP\vexor-new" -Force
  New-Item $new -ItemType Directory -Force | Out-Null
  "config.json","memory.json","reminders.json" | ForEach-Object { if ((Test-Path "$old\$_") -and -not (Test-Path "$new\$_")) { Copy-Item "$old\$_" $new } }
  Get-ChildItem "$env:TEMP\vexor-new\VEXOR-claude-new-screen" | Where-Object { $_.Name -ne "config.json" } | Copy-Item -Destination $new -Recurse -Force
  $s = (New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath("Desktop") + "\VEXOR Orbit.lnk")
  $s.TargetPath = "$old\.venv\Scripts\pythonw.exe"; $s.Arguments = "vexor.py"; $s.WorkingDirectory = $new; $s.IconLocation = "$new\assets\vexor.ico"; $s.Save()
  Start-Process $s.FullName
  "VEXOR Orbit is opening. Next time, use the VEXOR Orbit icon on your desktop."
}
