; Inno Setup script for the Masrin Windows installer.
; Build: ISCC.exe /DAppVersion=0.58.5 installer\masrin.iss   (run after pyinstaller, from the repo root)
#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif

[Setup]
AppId={{6C1D6B3E-5A55-4E0B-9B52-0A5D1C000001}
AppName=Masrin
AppVerName=Masrin {#AppVersion}
AppVersion={#AppVersion}
AppPublisher=Masrin
DefaultDirName={localappdata}\Programs\Masrin
DefaultGroupName=Masrin
PrivilegesRequired=lowest
OutputDir=..\dist
OutputBaseFilename=Masrin-Setup-{#AppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
DisableProgramGroupPage=yes
UninstallDisplayName=Masrin {#AppVersion}
; the app writes only to {localappdata}\Masrin, never to {app}, so uninstalling removes the program
; and leaves the saved projects, accounts and sources where they are. Nothing here deletes that folder.
UninstallDisplayIcon={app}\Masrin.exe
LicenseFile=..\LICENSE
#ifexist "..\assets\masrin.ico"
SetupIconFile=..\assets\masrin.ico
#endif

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Shortcuts:"

[Files]
Source: "..\dist\Masrin\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{autoprograms}\Masrin"; Filename: "{app}\Masrin.exe"
Name: "{autodesktop}\Masrin"; Filename: "{app}\Masrin.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\Masrin.exe"; Description: "Open Masrin"; Flags: nowait postinstall skipifsilent
