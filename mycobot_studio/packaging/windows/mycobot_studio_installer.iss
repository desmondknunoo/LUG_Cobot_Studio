; Inno Setup 6 script for the myCobot Studio Windows installer.
; Built by packaging/windows/build_windows.ps1 (it passes /DAppVersion and /DSourceDir):
;   ISCC.exe /DAppVersion=2.0.0 /DSourceDir=..\..\dist\myCobotStudio mycobot_studio_installer.iss
; Installs per user by default (no admin prompt); "Install for all users" is offered in the dialog.
; Uninstalling keeps the user's settings and programs in %APPDATA%\myCobot Studio.

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif
#ifndef SourceDir
  #define SourceDir "..\..\dist\myCobotStudio"
#endif

[Setup]
AppId={{6C1E9B9E-6E43-4C3B-9D59-3F1B2A7C2E10}
AppName=myCobot Studio
AppVersion={#AppVersion}
AppVerName=myCobot Studio {#AppVersion}
AppPublisher=Desmond Kwame Nunoo, Lancaster University Ghana
DefaultDirName={autopf}\myCobot Studio
DefaultGroupName=myCobot Studio
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
OutputDir=..\..\dist
OutputBaseFilename=myCobotStudio-{#AppVersion}-windows-x64-setup
SetupIconFile=..\icons\mycobot_studio.ico
UninstallDisplayIcon={app}\myCobotStudio.exe
Compression=lzma2/max
SolidCompression=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
WizardStyle=modern
CloseApplications=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\myCobot Studio"; Filename: "{app}\myCobotStudio.exe"; IconFilename: "{app}\myCobotStudio.exe"; Comment: "Block programming and AiKit vision for Elephant Robotics arms"
Name: "{group}\myCobot Studio (simulated arm self-test)"; Filename: "{app}\myCobotStudio.exe"; Parameters: "--self-test"
Name: "{group}\{cm:UninstallProgram,myCobot Studio}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\myCobot Studio"; Filename: "{app}\myCobotStudio.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\myCobotStudio.exe"; Description: "{cm:LaunchProgram,myCobot Studio}"; Flags: nowait postinstall skipifsilent
