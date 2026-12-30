[Setup]
AppId=RainyStudio.RainyDUB.VoiceLab
AppName=RainyDUB Voice Lab (Research)
AppPublisher=Rainy Studio
AppVersion=4.6.9
DefaultDirName={localappdata}\Programs\RainyDUBVoiceLab
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=out\Installer
OutputBaseFilename=RainyDUB-Research-Setup-x64
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
SetupIconFile=desktop\src-tauri\icons\icon.ico
UninstallDisplayIcon={app}\RainyDUB.exe
[Files]
Source: "out\RainyDUB\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
[Icons]
Name: "{userprograms}\RainyDUB Voice Lab"; Filename: "{app}\RainyDUB.exe"
Name: "{userdesktop}\RainyDUB Voice Lab"; Filename: "{app}\RainyDUB.exe"

