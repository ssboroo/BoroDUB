[Setup]
AppId=RainyStudio.RainyDUB
AppName=RainyDUB
AppPublisher=Rainy Studio
AppVersion=4.7.0
DefaultDirName={localappdata}\Programs\RainyDUB
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=out\Installer
OutputBaseFilename=RainyDUB-Setup-x64
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
SetupIconFile=desktop\src-tauri\icons\icon.ico
UninstallDisplayIcon={app}\RainyDUB.exe
[Files]
Source: "out\RainyDUB\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
[Icons]
Name: "{userprograms}\RainyDUB"; Filename: "{app}\RainyDUB.exe"
Name: "{userdesktop}\RainyDUB"; Filename: "{app}\RainyDUB.exe"
[Run]
Filename: "{app}\RainyDUB.exe"; Flags: postinstall nowait skipifsilent
