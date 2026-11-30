; Ébauche d'installateur Inno Setup 6 pour Windows Command Center.
; Prérequis : compiler d'abord l'EXE avec build.bat, puis ouvrir ce fichier dans Inno Setup
; (https://jrsoftware.org/isinfo.php) et cliquer sur « Compile ». Résultat : installer\Output\.
; Pensez à reporter ici la version de src\version.py.

#define AppName "Windows Command Center"
#define AppVersion "1.0.3"
#define AppExe "Windows Command Center.exe"

[Setup]
AppId={{6F0B7C52-3C1E-4C3B-9E6A-1D2C3B4A5E60}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher={#AppName}
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
OutputBaseFilename=WindowsCommandCenter-{#AppVersion}-setup
SetupIconFile=..\icons\app.ico
UninstallDisplayIcon={app}\{#AppExe}
Compression=lzma2
SolidCompression=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
; Installation pour l'utilisateur courant possible (pas de droits administrateur obligatoires)
PrivilegesRequiredOverridesAllowed=dialog
WizardStyle=modern
; Journal d'installation dans %TEMP% (« Setup Log AAAA-MM-JJ #nnn.txt ») pour diagnostiquer une erreur
SetupLogging=yes
; Ferme Windows Command Center s'il est ouvert pendant l'installation ou la mise à jour
CloseApplications=force
AppMutex=WindowsCommandCenterRunning

[Languages]
Name: "french"; MessagesFile: "compiler:Languages\French.isl"

[Tasks]
Name: "desktopicon"; Description: "Créer un raccourci sur le Bureau"; GroupDescription: "Raccourcis :"; Flags: unchecked

[Files]
Source: "..\dist\{#AppExe}"; DestDir: "{app}"; Flags: ignoreversion
; Catalogue modifiable placé à côté de l'EXE (prioritaire sur le catalogue intégré)
Source: "..\data\*.json"; DestDir: "{app}\data"; Flags: ignoreversion
Source: "..\README.md"; DestDir: "{app}"; Flags: ignoreversion isreadme

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{group}\{#AppName} (administrateur)"; Filename: "{app}\{#AppExe}"; Comment: "Clic droit > Exécuter en tant qu'administrateur"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "Lancer {#AppName}"; Flags: nowait postinstall skipifsilent

; Les journaux et exports vont dans %LOCALAPPDATA%\WindowsCommandCenter quand {app} n'est pas accessible
; en écriture (Program Files) ; les favoris et paramètres dans %APPDATA%\WindowsCommandCenter.
