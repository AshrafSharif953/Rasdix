; Inno Setup script for the Waznoun Windows installer.
; Build: ISCC.exe /DAppVersion=0.58.5 installer\waznoun.iss   (run after pyinstaller, from the repo root)
#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif

[Setup]
AppId={{6C1D6B3E-5A55-4E0B-9B52-0A5D1C000001}
AppName=Waznoun
AppVerName=Waznoun {#AppVersion}
AppVersion={#AppVersion}
AppPublisher=Waznoun
DefaultDirName={localappdata}\Programs\Waznoun
DefaultGroupName=Waznoun
PrivilegesRequired=lowest
OutputDir=..\dist
OutputBaseFilename=Waznoun-Setup-{#AppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
DisableProgramGroupPage=yes
UninstallDisplayName=Waznoun {#AppVersion}
; the app writes only to {localappdata}\Waznoun, never to {app}, so uninstalling removes the program
; and leaves the saved projects, accounts and sources where they are. Nothing here deletes that folder.
UninstallDisplayIcon={app}\Waznoun.exe
LicenseFile=..\LICENSE
#ifexist "..\assets\waznoun.ico"
SetupIconFile=..\assets\waznoun.ico
#endif

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Shortcuts:"

[Files]
Source: "..\dist\Waznoun\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{autoprograms}\Waznoun"; Filename: "{app}\Waznoun.exe"
Name: "{autodesktop}\Waznoun"; Filename: "{app}\Waznoun.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\Waznoun.exe"; Description: "Open Waznoun"; Flags: nowait postinstall skipifsilent
