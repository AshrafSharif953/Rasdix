; Inno Setup script for the KEMTI Windows installer.
; Build: ISCC.exe /DAppVersion=0.58.5 installer\kemti.iss   (run after pyinstaller, from the repo root)
#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif

[Setup]
AppId={{6C1D6B3E-5A55-4E0B-9B52-0A5D1C000001}
AppName=KEMTI
AppVerName=KEMTI {#AppVersion}
AppVersion={#AppVersion}
AppPublisher=KEMTI
DefaultDirName={localappdata}\Programs\KEMTI
DefaultGroupName=KEMTI
PrivilegesRequired=lowest
OutputDir=..\dist
OutputBaseFilename=KEMTI-Setup-{#AppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
DisableProgramGroupPage=yes
UninstallDisplayName=KEMTI {#AppVersion}
; the app writes only to {localappdata}\KEMTI, never to {app}, so uninstalling removes the program
; and leaves the saved projects, accounts and sources where they are. Nothing here deletes that folder.
UninstallDisplayIcon={app}\KEMTI.exe
LicenseFile=..\LICENSE
#ifexist "..\assets\kemti.ico"
SetupIconFile=..\assets\kemti.ico
#endif

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Shortcuts:"

[Files]
Source: "..\dist\KEMTI\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{autoprograms}\KEMTI"; Filename: "{app}\KEMTI.exe"
Name: "{autodesktop}\KEMTI"; Filename: "{app}\KEMTI.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\KEMTI.exe"; Description: "Open KEMTI"; Flags: nowait postinstall skipifsilent
