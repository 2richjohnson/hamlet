; HAMLET for Windows - Inno Setup script. Built by .github/workflows/windows.yml.
; Installs per-user (no administrator needed) to %LOCALAPPDATA%\Programs\HAMLET.
; Settings and messages live in %LOCALAPPDATA%\HAMLET and are kept on uninstall/upgrade.

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif

[Setup]
AppId={{6F1D3C1E-5A2B-4E4B-9C55-48414D4C4554}
AppName=HAMLET
AppVersion={#AppVersion}
AppVerName=HAMLET {#AppVersion}
AppPublisher=W4ERJ
AppPublisherURL=https://w4erj.com
AppSupportURL=https://github.com/2richjohnson/hamlet/issues
DefaultDirName={localappdata}\Programs\HAMLET
DefaultGroupName=HAMLET
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\..\dist
OutputBaseFilename=HAMLET-{#AppVersion}-windows-setup
SetupIconFile=hamlet.ico
UninstallDisplayIcon={app}\HAMLET.exe
Compression=lzma2
SolidCompression=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=yes
WizardStyle=modern
LicenseFile=..\..\LICENSE
InfoBeforeFile=before-install.txt

[Tasks]
Name: "startup"; Description: "Start HAMLET when I sign in to Windows (runs in the background)"; Flags: unchecked
Name: "desktopicon"; Description: "Desktop shortcut"

[Files]
Source: "..\..\dist\HAMLET\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\..\build\programs\direwolf\*"; DestDir: "{app}\programs\direwolf"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\..\build\programs\hamlib\*"; DestDir: "{app}\programs\hamlib"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "THIRD-PARTY.txt"; DestDir: "{app}"

[Icons]
Name: "{group}\HAMLET"; Filename: "{app}\HAMLET.exe"; Comment: "Start HAMLET and open its console"
Name: "{group}\Stop HAMLET"; Filename: "{app}\HAMLET.exe"; Parameters: "stop"
Name: "{group}\HAMLET settings and logs"; Filename: "{localappdata}\HAMLET"
Name: "{autodesktop}\HAMLET"; Filename: "{app}\HAMLET.exe"; Tasks: desktopicon
Name: "{userstartup}\HAMLET"; Filename: "{app}\HAMLET.exe"; Parameters: "run"; Tasks: startup

[Run]
Filename: "{app}\HAMLET.exe"; Description: "Start HAMLET now"; Flags: postinstall nowait skipifsilent

[UninstallRun]
Filename: "{app}\HAMLET.exe"; Parameters: "stop"; Flags: runhidden; RunOnceId: "StopHamlet"
