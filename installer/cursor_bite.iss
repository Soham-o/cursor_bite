; Cursor Bite - Windows installer (Inno Setup 6)
; ============================================================
; Wraps the PyInstaller folder build (dist\CursorBite\) in a normal
; Windows installer: Start menu entry, optional desktop shortcut,
; optional "start with Windows", and an entry in Settings > Apps with
; a working uninstaller.
;
; Per-user install into %LOCALAPPDATA%\Programs\CursorBite - no
; administrator prompt, and the install folder stays writable, which
; matters because Cursor Bite saves its settings to config.json next to
; the executable.
;
; Build: run installer\build_installer.cmd from the project root (it
; builds the EXE first), or, with dist\CursorBite\ already built:
;   "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" installer\cursor_bite.iss
;
; Output: installer\Output\CursorBite-Setup-<version>.exe

#define AppName "Cursor Bite"
#define AppVersion "0.3.0"
#define AppExe "CursorBite.exe"

[Setup]
; Never change AppId: Windows uses it to recognise upgrades of this app.
AppId={{6E3C2F1A-4B7D-4E58-9C1A-2B8F0D7C5A31}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=Soham Panda
DefaultDirName={localappdata}\Programs\CursorBite
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
OutputDir=Output
OutputBaseFilename=CursorBite-Setup-{#AppVersion}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
LicenseFile=..\LICENSE
UninstallDisplayName={#AppName}
UninstallDisplayIcon={app}\{#AppExe}
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a &desktop shortcut"; GroupDescription: "Shortcuts:"; Flags: unchecked
Name: "startup"; Description: "Start Cursor Bite when I sign in to Windows"; GroupDescription: "Startup:"

[Files]
Source: "..\dist\CursorBite\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
; Default settings on first install only - an upgrade keeps the user's own.
Source: "..\config.json"; DestDir: "{app}"; Flags: onlyifdoesntexist uninsneveruninstall
Source: "..\LICENSE"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\README.md"; DestDir: "{app}"; Flags: ignoreversion isreadme
Source: "..\HOW_TO_USE.md"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{group}\How to use {#AppName}"; Filename: "{app}\HOW_TO_USE.md"
Name: "{group}\Uninstall {#AppName}"; Filename: "{uninstallexe}"
Name: "{userdesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Registry]
; Same value the app's own "Start with Windows" setting writes
; (infrastructure/os/startup.py), so the two stay in agreement.
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "CursorBite"; ValueData: """{app}\{#AppExe}"""; Tasks: startup; Flags: uninsdeletevalue
; Removed on uninstall even when the user turned it on later from Settings.
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueName: "CursorBite"; Flags: dontcreatekey uninsdeletevalue

[Run]
Filename: "{app}\{#AppExe}"; Description: "Start {#AppName} now"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{sys}\taskkill.exe"; Parameters: "/F /IM {#AppExe}"; Flags: runhidden; RunOnceId: "StopCursorBite"
