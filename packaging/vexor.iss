; VEXOR installer (Inno Setup). Built by .github/workflows/windows-app.yml.
; Installs for the current user only (no admin), adds Start menu and desktop shortcuts,
; and can install Ollama, VEXOR's free AI brain, with winget at the end.
#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif

[Setup]
AppId={{8C6F7E62-3E0B-4C1E-9F7B-5D2A9E0C7A11}
AppName=VEXOR
AppVersion={#AppVersion}
AppPublisher=ZYLEN
AppPublisherURL=https://github.com/gchekri04-droid/VEXOR
DefaultDirName={localappdata}\Programs\VEXOR
DefaultGroupName=VEXOR
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\dist
OutputBaseFilename=VEXOR-Setup-{#AppVersion}
SetupIconFile=..\assets\vexor.ico
UninstallDisplayIcon={app}\VEXOR.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64compatible

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Shortcuts:"
Name: "ollama"; Description: "Install Ollama, VEXOR's free AI brain (needed once; uses winget)"; GroupDescription: "AI brain:"; Check: not OllamaInstalled

[Files]
Source: "..\dist\VEXOR\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\VEXOR"; Filename: "{app}\VEXOR.exe"
Name: "{group}\Uninstall VEXOR"; Filename: "{uninstallexe}"
Name: "{autodesktop}\VEXOR"; Filename: "{app}\VEXOR.exe"; Tasks: desktopicon

[Run]
Filename: "winget"; Parameters: "install --id Ollama.Ollama -e --accept-package-agreements --accept-source-agreements"; StatusMsg: "Installing Ollama (VEXOR's AI brain)..."; Flags: waituntilterminated; Tasks: ollama
Filename: "{app}\VEXOR.exe"; Description: "Open VEXOR now"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; Your notes, reminders and settings in %LOCALAPPDATA%\VEXOR are kept, so a reinstall remembers you.
Type: files; Name: "{userstartup}\VEXOR.vbs"

[Code]
function OllamaInstalled: Boolean;
begin
  Result := FileExists(ExpandConstant('{localappdata}\Programs\Ollama\ollama.exe'));
end;
