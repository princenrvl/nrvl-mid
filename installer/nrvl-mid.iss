; Built by scripts/build_windows.ps1, which passes /DAppVersion.
[Setup]
AppId={{7B1F4C0E-2D5A-4E8B-9C3F-6A1D8E5B2F47}
AppName=NRVL MID
AppVersion={#AppVersion}
AppPublisher=NRVL Apps
AppPublisherURL=https://github.com/princenrvl/nrvl-mid
DefaultDirName={autopf}\NRVL MID
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
LicenseFile=..\LICENSE
SetupIconFile=..\build\icon.ico
UninstallDisplayIcon={app}\NRVL MID.exe
OutputDir=..\dist
OutputBaseFilename=NRVL-MID-{#AppVersion}-windows-x64-setup
WizardStyle=modern
CloseApplications=yes

[Tasks]
Name: desktopicon; Description: "Create a desktop shortcut"; Flags: unchecked

[Files]
Source: "..\dist\NRVL MID\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{autoprograms}\NRVL MID"; Filename: "{app}\NRVL MID.exe"
Name: "{autodesktop}\NRVL MID"; Filename: "{app}\NRVL MID.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\NRVL MID.exe"; Description: "Start NRVL MID"; Flags: nowait postinstall skipifsilent
; Restarts the app after a silent update.
Filename: "{app}\NRVL MID.exe"; Flags: nowait; Check: WizardSilent
