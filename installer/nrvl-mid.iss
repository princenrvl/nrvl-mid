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
InfoBeforeFile=..\PRIVACY.md
SetupIconFile=..\build\icon.ico
UninstallDisplayIcon={app}\NRVL MID.exe
OutputDir=..\dist
OutputBaseFilename=NRVL-MID-{#AppVersion}-windows-x64-setup
WizardStyle=modern
CloseApplications=yes

[Tasks]
Name: desktopicon; Description: "Create a desktop shortcut"; Flags: unchecked
Name: updatecheck; Description: "Check github.com for a newer version at launch"

[Files]
Source: "..\dist\NRVL MID\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{autoprograms}\NRVL MID"; Filename: "{app}\NRVL MID.exe"
Name: "{autodesktop}\NRVL MID"; Filename: "{app}\NRVL MID.exe"; Tasks: desktopicon
; "Send to" passes every selected file to one copy of the app.
Name: "{usersendto}\Convert to Markdown (NRVL MID)"; Filename: "{app}\NRVL MID.exe"

[Run]
Filename: "{app}\NRVL MID.exe"; Description: "Start NRVL MID"; Flags: nowait postinstall skipifsilent
; Restarts the app after a silent update.
Filename: "{app}\NRVL MID.exe"; Flags: nowait; Check: WizardSilent

[Code]
// Same file as nrvl_mid/update.py. An existing choice and silent updates are left alone.
procedure CurStepChanged(CurStep: TSetupStep);
var
  Path: String;
begin
  Path := ExpandConstant('{userappdata}\NRVL MID\settings.json');
  if (CurStep = ssPostInstall) and not WizardSilent and not WizardIsTaskSelected('updatecheck') then
  begin
    ForceDirectories(ExtractFileDir(Path));
    SaveStringToFile(Path, '{"auto_check": false}', False);
  end;
end;
