$o = "$HOME\Workspace\Apps\VEXOR"; New-Item $o -ItemType Directory -Force | Out-Null; Copy-Item old\* $o -Recurse
python -m venv "$o\.venv"; '{"your_name":"Sam","speak_replies":false,"shift":"day"}' | Set-Content "$o\config.json"
Get-Content bench\try.ps1 -Raw | powershell -NoProfile -Command -
Start-Sleep 20
"config kept: " + (Get-Content "$HOME\VEXOR-new\config.json"); "running: " + (Test-Path "$HOME\VEXOR-new\running.json")
Get-Process msedge,pythonw | Select-Object Name,MainWindowTitle | Where-Object MainWindowTitle | Out-String
Get-Content "$HOME\VEXOR-new\vexor.log"
"END"
