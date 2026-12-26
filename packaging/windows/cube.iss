; Inno Setup script for Cube. Installs for the current user only (no admin needed).
[Setup]
AppId={{7B0C2D6E-4C1F-4B8E-9B5A-CUBE00000001}
AppName=Cube
AppVersion={#Version}
AppPublisher=cube-companion
DefaultDirName={autopf}\Cube
DefaultGroupName=Cube
PrivilegesRequired=lowest
DisableProgramGroupPage=yes
OutputDir=..\..\out
OutputBaseFilename=CubeSetup
SetupIconFile=cube.ico
UninstallDisplayIcon={app}\Cube.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern

[Tasks]
Name: "desktopicon"; Description: "Put Cube on the desktop"
Name: "startup"; Description: "Start Cube when I sign in"; Flags: unchecked

[Files]
Source: "..\..\dist\Cube\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion
Source: "..\..\extension\*"; DestDir: "{app}\extension"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\Cube"; Filename: "{app}\Cube.exe"
Name: "{autoprograms}\Ask Cube (Ctrl+Alt+C)"; Filename: "{app}\Cube.exe"; Parameters: "--ask"; HotKey: ctrl+alt+c
Name: "{autodesktop}\Cube"; Filename: "{app}\Cube.exe"; Tasks: desktopicon
Name: "{userstartup}\Cube"; Filename: "{app}\Cube.exe"; Tasks: startup

[Run]
Filename: "{app}\Cube.exe"; Description: "Run Cube now"; Flags: nowait postinstall skipifsilent
