[Setup]
AppName=Articpure Cleaning Manager
AppVersion=1.0.0
AppPublisher=Articpure
DefaultDirName={autopf}\Articpure Cleaning Manager
DefaultGroupName=Articpure Cleaning Manager
OutputDir=installer_output
OutputBaseFilename=ArticpureCleaningManagerSetup
Compression=lzma
SolidCompression=yes
WizardStyle=modern
SetupIconFile=assets\app.ico
UninstallDisplayIcon={app}\ArticpureCleaningManager.exe

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional icons:"

[Files]
Source: "dist\ArticpureCleaningManager\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Articpure Cleaning Manager"; Filename: "{app}\ArticpureCleaningManager.exe"
Name: "{group}\Uninstall Articpure Cleaning Manager"; Filename: "{uninstallexe}"
Name: "{autodesktop}\Articpure Cleaning Manager"; Filename: "{app}\ArticpureCleaningManager.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\ArticpureCleaningManager.exe"; Description: "Launch Articpure Cleaning Manager"; Flags: nowait postinstall skipifsilent