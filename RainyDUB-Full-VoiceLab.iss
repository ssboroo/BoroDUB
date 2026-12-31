[Setup]
AppId=RainyStudio.RainyDUB.VoiceLab
AppName=RainyDUB Full Voice Lab (Noncommercial)
AppPublisher=Rainy Studio
AppVersion=4.6.9.7
DefaultDirName={localappdata}\Programs\RainyDUBVoiceLab
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=out\Installer
OutputBaseFilename=RainyDUB-Full-VoiceLab-Setup-x64
Compression=lzma2/fast
SolidCompression=yes
WizardStyle=modern
LicenseFile=research/full/NOTICE.txt
SetupIconFile=desktop\src-tauri\icons\icon.ico
UninstallDisplayIcon={app}\RainyDUB.exe
[Files]
Source: "out\RainyDUB\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
[Icons]
Name: "{userprograms}\RainyDUB Editor"; Filename: "{app}\RainyDUB.exe"; WorkingDir: "{app}"
Name: "{userprograms}\RainyDUB Full Voice Lab"; Filename: "{sys}\WindowsPowerShell\v1.0\powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File ""{app}\VoiceLab.ps1"""; IconFilename: "{app}\RainyDUB.exe"; WorkingDir: "{app}"
Name: "{userdesktop}\RainyDUB Full Voice Lab"; Filename: "{sys}\WindowsPowerShell\v1.0\powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File ""{app}\VoiceLab.ps1"""; IconFilename: "{app}\RainyDUB.exe"; WorkingDir: "{app}"
[Run]
Filename: "{sys}\WindowsPowerShell\v1.0\powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File ""{app}\VoiceLab.ps1"""; Description: "Open RainyDUB Full Voice Lab"; Flags: nowait postinstall skipifsilent
