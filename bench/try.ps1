$new = "$HOME\VEXOR-new"
$zip = "$env:TEMP\vexor-new.zip"
Invoke-WebRequest "https://github.com/gchekri04-droid/VEXOR/archive/refs/heads/claude/new-screen.zip" -OutFile $zip -UseBasicParsing
Expand-Archive $zip "$env:TEMP\vexor-new" -Force
New-Item $new -ItemType Directory -Force | Out-Null
Copy-Item "$env:TEMP\vexor-new\VEXOR-claude-new-screen\*" $new -Recurse -Force
$places = "Documents","Desktop","Downloads" | ForEach-Object { "$HOME\$_"; "$HOME\OneDrive\$_" } | Where-Object { Test-Path $_ }
$old = Get-ChildItem $places -Recurse -Depth 4 -Filter "Start-VEXOR.bat" -ErrorAction SilentlyContinue | ForEach-Object { $_.DirectoryName } | Where-Object { Test-Path "$_\.venv\Scripts\pythonw.exe" } | Select-Object -First 1
if ($old) {
  "config.json","memory.json","reminders.json" | ForEach-Object { if (Test-Path "$old\$_") { Copy-Item "$old\$_" $new -Force } }
  Start-Process "$old\.venv\Scripts\pythonw.exe" "vexor.py" -WorkingDirectory $new
  "New VEXOR is opening. Your old one is untouched in $old"
} else { "I couldn't find your current VEXOR folder. Tell Claude: not found" }
