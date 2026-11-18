#ifndef AppVersion
#define AppVersion "0.5.10"
#endif
[Setup]
AppId=ZapSnap.Desktop
AppName=ZapSnap
AppVersion={#AppVersion}
AppPublisher=mburakharput
DefaultDirName={autopf}\ZapSnap
PrivilegesRequired=admin
UsePreviousAppDir=no
DisableDirPage=no
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
DisableProgramGroupPage=yes
OutputDir=..\release
OutputBaseFilename=ZapSnap-{#AppVersion}-Setup-x64
SetupIconFile=..\assets\zapsnap.ico
UninstallDisplayIcon={app}\ZapSnap.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=no
RestartApplications=no
[Files]
Source: "..\dist\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
[Icons]
Name: "{autoprograms}\ZapSnap"; Filename: "{app}\ZapSnap.exe"
[Run]
Filename: "{app}\ZapSnap.exe"; Description: "{cm:LaunchProgram,ZapSnap}"; Flags: nowait postinstall skipifsilent runasoriginaluser
