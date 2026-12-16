[Setup]
AppName=Voice Agent
AppVersion=1.0.0
AppPublisher=Kalyan
DefaultDirName={autopf}\VoiceAgent
DefaultGroupName=Voice Agent
PrivilegesRequired=lowest
OutputDir=installer_output
OutputBaseFilename=VoiceAgent-Setup
Compression=lzma
SolidCompression=yes
UninstallDisplayName=Voice Agent

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"
Name: "autostart"; Description: "Start Voice Agent when I sign in to Windows"; Flags: unchecked

[Files]
Source: "dist\VoiceAgent\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{group}\Voice Agent"; Filename: "{app}\VoiceAgent.exe"
Name: "{autodesktop}\Voice Agent"; Filename: "{app}\VoiceAgent.exe"; Tasks: desktopicon
Name: "{userstartup}\Voice Agent"; Filename: "{app}\VoiceAgent.exe"; Tasks: autostart

[Run]
Filename: "{app}\VoiceAgent.exe"; Description: "Launch Voice Agent now"; Flags: nowait postinstall skipifsilent
