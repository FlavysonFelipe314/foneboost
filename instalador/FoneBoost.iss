; Instalador do FoneBoost. Gerado por instalador/gerar.py.
[Setup]
AppId={{7B0E6F0C-6B0B-4C55-9D1C-2F4B6B0E5A71}
AppName=FoneBoost
AppVersion={#Versao}
AppVerName=FoneBoost {#Versao}
VersionInfoVersion={#Versao}
DefaultDirName={autopf}\FoneBoost
DisableProgramGroupPage=yes
DisableDirPage=auto
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
; A captura de som por programa existe a partir do Windows 10 2004.
MinVersion=10.0.19041
AppMutex=FoneBoost-app
SetupIconFile={#Raiz}\assets\icone.ico
UninstallDisplayIcon={app}\FoneBoost.exe
WizardStyle=modern
Compression=lzma2/max
SolidCompression=yes
OutputDir={#Saida}
OutputBaseFilename=FoneBoost-Instalador

[Languages]
Name: "pt"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"

[InstallDelete]
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "{#Origem}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\FoneBoost"; Filename: "{app}\FoneBoost.exe"
Name: "{autodesktop}\FoneBoost"; Filename: "{app}\FoneBoost.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\FoneBoost.exe"; Description: "{cm:LaunchProgram,FoneBoost}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{localappdata}\FoneBoost"
