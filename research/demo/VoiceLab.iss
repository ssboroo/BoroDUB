[Setup]
AppId=RainyDUB-VoiceLab-Demo
AppName=RainyDUB Voice Lab Demo
AppVersion=0.1.0
DefaultDirName={localappdata}\Programs\RainyDUBVoiceLabDemo
DefaultGroupName=RainyDUB Voice Lab Demo
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=../../out/demo
OutputBaseFilename=RainyDUB-VoiceLab-Demo-Setup-x64
SetupIconFile=../../desktop/src-tauri/icons/icon.ico
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
LicenseFile=LICENSE-DEMO.txt
UninstallDisplayIcon={app}\icon.ico
[Files]
Source: "VoiceLab.ps1"; DestDir: "{app}"; Flags: ignoreversion
Source: "PrepareDemo.ps1"; DestDir: "{app}"; Flags: ignoreversion
Source: "LICENSE-DEMO.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "python-3.12.10-amd64.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "../voice_lab/prepare.py"; DestDir: "{app}\voice_lab"; Flags: ignoreversion
Source: "../voice_lab/prepare.ps1"; DestDir: "{app}\voice_lab"; Flags: ignoreversion
Source: "../voice_lab/worker.py"; DestDir: "{app}\voice_lab"; Flags: ignoreversion
Source: "../voice_lab/README.md"; DestDir: "{app}\voice_lab"; Flags: ignoreversion
Source: "../../desktop/src-tauri/icons/icon.ico"; DestDir: "{app}"; Flags: ignoreversion
[Icons]
Name: "{group}\RainyDUB Voice Lab Demo"; Filename: "{sys}\WindowsPowerShell\v1.0\powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File ""{app}\VoiceLab.ps1"""; IconFilename: "{app}\icon.ico"; WorkingDir: "{app}"
[Run]
Filename: "{sys}\WindowsPowerShell\v1.0\powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File ""{app}\VoiceLab.ps1"""; Description: "Open Voice Lab Demo"; Flags: nowait postinstall skipifsilent
