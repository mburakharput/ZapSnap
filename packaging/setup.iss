#ifndef AppVersion
#define AppVersion "0.5.5"
#endif
[Setup]
AppId=Kanal-i-zasyon.Desktop
AppName=Kanal-i-zasyon
AppVersion={#AppVersion}
AppPublisher=mburakharput
DefaultDirName={autopf}\Kanal-i-zasyon
PrivilegesRequired=admin
UsePreviousAppDir=no
DisableDirPage=no
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
DisableProgramGroupPage=yes
OutputDir=..\release
OutputBaseFilename=Kanal-i-zasyon-{#AppVersion}-Setup-x64
SetupIconFile=..\assets\kanal-i-zasyon.ico
UninstallDisplayIcon={app}\Kanal-i-zasyon.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=no
RestartApplications=no
[Files]
Source: "..\dist\Kanal-i-zasyon\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
[Icons]
Name: "{autoprograms}\Kanal-i-zasyon"; Filename: "{app}\Kanal-i-zasyon.exe"
[Run]
Filename: "{app}\Kanal-i-zasyon.exe"; Description: "{cm:LaunchProgram,Kanal-i-zasyon}"; Flags: nowait postinstall skipifsilent runasoriginaluser
