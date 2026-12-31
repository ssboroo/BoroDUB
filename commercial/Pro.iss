[Setup]
AppId=RainyStudio.RainyDUBPro
AppName=RainyDUB Pro
AppPublisher=Rainy Studio
AppVersion=5.0.1
DefaultDirName={localappdata}\Programs\RainyDUBPro
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\out\Installer
OutputBaseFilename=RainyDUB-Pro-5.0.1-Setup-x64
Compression=lzma2/fast
SolidCompression=yes
WizardStyle=modern
SetupIconFile=shell\icons\icon.ico
UninstallDisplayIcon={app}\RainyDUB.exe
[Files]
Source: "..\out\RainyDUB\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
[Icons]
Name: "{userprograms}\RainyDUB Pro"; Filename: "{app}\RainyDUB.exe"
Name: "{userdesktop}\RainyDUB Pro"; Filename: "{app}\RainyDUB.exe"
[Run]
Filename: "{app}\RainyDUB.exe"; Flags: postinstall nowait skipifsilent
