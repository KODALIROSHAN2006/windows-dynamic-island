#ifndef AppVersion
  #error Supply /DAppVersion from island.__version__
#endif
[Setup]
AppId=DynamicIslandPython
AppName=Windows Dynamic Island
AppVersion={#AppVersion}
DefaultDirName={localappdata}\Programs\DynamicIslandPython
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
OutputDir=dist
OutputBaseFilename=DynamicIslandPython-{#AppVersion}-windows-x64-setup
UninstallDisplayIcon={app}\DynamicIslandPython.exe
SetupIconFile=assets\island.ico
WizardStyle=modern
Compression=lzma2
DisableProgramGroupPage=yes

[Files]
Source: "LUCIDE-LICENSE.txt"; DestDir: "{app}"
Source: "dist\DynamicIslandPython.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "CREDITS.md"; DestDir: "{app}"
Source: "LICENSE"; DestDir: "{app}"
Source: "COPYING-GPL-3.0.txt"; DestDir: "{app}"

[Icons]
Name: "{userprograms}\Dynamic Island"; Filename: "{app}\DynamicIslandPython.exe"

[Run]
Filename: "{app}\DynamicIslandPython.exe"; Description: "Launch Windows Dynamic Island"; Flags: nowait postinstall skipifsilent
