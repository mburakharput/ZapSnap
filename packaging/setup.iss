#ifndef AppVersion
#define AppVersion "0.5.10"
#endif
[Setup]
ShowLanguageDialog=yes
UsePreviousLanguage=yes
AppId=Kanal-i-zasyon.Desktop
AppName=Kanalizasyon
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
[Languages]
Name: "turkish"; MessagesFile: "compiler:Languages\Turkish.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[CustomMessages]
turkish.DesktopShortcut=Masaüstü kısayolu oluştur
english.DesktopShortcut=Create a desktop shortcut

[Files]
Source: "..\dist\Kanal-i-zasyon\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
[Tasks]
Name: "desktopicon"; Description: "{cm:DesktopShortcut}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Icons]
Name: "{autodesktop}\Kanalizasyon"; Filename: "{app}\Kanal-i-zasyon.exe"; Tasks: desktopicon
Name: "{autoprograms}\Kanalizasyon"; Filename: "{app}\Kanal-i-zasyon.exe"
[Run]
Filename: "{app}\Kanal-i-zasyon.exe"; Description: "{cm:LaunchProgram,Kanalizasyon}"; Flags: nowait postinstall skipifsilent runasoriginaluser
