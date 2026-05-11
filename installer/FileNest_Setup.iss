#define MyAppName "FileNest"
#define MyAppVersion "3.0.0"
#define MyAppPublisher "Palugula Tharun Kumar"
#define MyAppExeName "FileNest.exe"

[Setup]
AppId={{E7C63F26-8B4D-4B8E-9B7C-FILENEST3000}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL=
AppSupportURL=
AppUpdatesURL=
DefaultDirName={localappdata}\Programs\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
OutputDir=Installer
OutputBaseFilename=FileNest_Setup_v3.0
SetupIconFile=filenest.ico
Compression=lzma
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest
UninstallDisplayIcon={app}\{#MyAppExeName}
VersionInfoVersion=3.0.0.0
VersionInfoCompany={#MyAppPublisher}
VersionInfoDescription=FileNest Setup
VersionInfoCopyright=Copyright © 2026 Palugula Tharun Kumar. All rights reserved.

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional shortcuts:"; Flags: unchecked

[Files]
Source: "FileNest.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "FileNest_README.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "Release_Notes.txt"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\FileNest"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\README"; Filename: "{app}\FileNest_README.txt"
Name: "{group}\Release Notes"; Filename: "{app}\Release_Notes.txt"
Name: "{commondesktop}\FileNest"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Launch FileNest"; Flags: nowait postinstall skipifsilent