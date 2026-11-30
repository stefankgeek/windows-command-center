; Installateur Inno Setup 6 pour Windows Command Center.
; Prérequis : compiler d'abord l'EXE avec build.bat, puis :
;   "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe" installer\WindowsCommandCenter.iss
; Résultat : installer\Output\. Reportez ici la version de src\version.py.
;
; Mise à jour automatique et propre :
;   1. si Windows Command Center est ouvert, il est fermé (fermeture normale, puis forcée) ;
;   2. une version installée précédemment est désinstallée silencieusement ;
;   3. une ancienne copie posée à la main dans le dossier (EXE, catalogue) est supprimée ;
;   4. la nouvelle version est installée.
; Les favoris, paramètres et historique (%APPDATA%\WindowsCommandCenter) sont toujours conservés.

#define AppName "Windows Command Center"
#define AppVersion "1.0.3"
#define AppExe "Windows Command Center.exe"

[Setup]
AppId={{6F0B7C52-3C1E-4C3B-9E6A-1D2C3B4A5E60}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher={#AppName}
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
OutputBaseFilename=WindowsCommandCenter-{#AppVersion}-setup
SetupIconFile=..\icons\app.ico
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppName}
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
; La fermeture du programme est gérée par le code ci-dessous (pas de fenêtre du gestionnaire de redémarrage)
CloseApplications=no

[Languages]
Name: "french"; MessagesFile: "compiler:Languages\French.isl"

[Messages]
french.WelcomeLabel2=Cet assistant va installer [name/ver] sur votre ordinateur.%n%nSi Windows Command Center est ouvert, il sera fermé automatiquement et l'ancienne version sera remplacée. Vos favoris et paramètres sont conservés.

[Tasks]
Name: "desktopicon"; Description: "Créer un raccourci sur le Bureau"; GroupDescription: "Raccourcis :"; Flags: unchecked

[InstallDelete]
; Ancienne copie posée à la main (sans désinstalleur) et ancien catalogue : remplacés proprement
Type: files; Name: "{app}\{#AppExe}"
Type: filesandordirs; Name: "{app}\data"
Type: files; Name: "{app}\README.md"

[Files]
Source: "..\dist\{#AppExe}"; DestDir: "{app}"; Flags: ignoreversion
; Catalogue modifiable placé à côté de l'EXE (prioritaire sur le catalogue intégré)
Source: "..\data\*.json"; DestDir: "{app}\data"; Flags: ignoreversion
Source: "..\README.md"; DestDir: "{app}"; Flags: ignoreversion isreadme

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{group}\Désinstaller {#AppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "Lancer {#AppName}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; Journaux créés par le programme dans son dossier ; le dossier est retiré s'il est vide
Type: filesandordirs; Name: "{app}\logs"
Type: dirifempty; Name: "{app}"

[Code]
const
  AppExeName = '{#AppExe}';
  UninstallKey = 'Software\Microsoft\Windows\CurrentVersion\Uninstall\{6F0B7C52-3C1E-4C3B-9E6A-1D2C3B4A5E60}_is1';

{ Vrai si au moins un processus « Windows Command Center.exe » tourne (tous utilisateurs).
  Format CSV obligatoire : en tableau, tasklist tronque les noms à 25 caractères
  (« Windows Command Center.ex »). }
function IsAppRunning(): Boolean;
var
  ResultCode: Integer;
begin
  Result := Exec(ExpandConstant('{cmd}'),
    '/C tasklist /FI "IMAGENAME eq ' + AppExeName + '" /FO CSV /NH | find /I "' + AppExeName + '" >nul',
    '', SW_HIDE, ewWaitUntilTerminated, ResultCode) and (ResultCode = 0);
end;

{ Ferme le programme : demande de fermeture normale, puis arrêt forcé de tous les processus restants. }
procedure CloseRunningApp();
var
  ResultCode, I: Integer;
begin
  if not IsAppRunning() then
  begin
    Log('Windows Command Center n''est pas ouvert.');
    Exit;
  end;
  Log('Windows Command Center est ouvert : demande de fermeture normale.');
  Exec(ExpandConstant('{sys}\taskkill.exe'), '/IM "' + AppExeName + '"', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
  for I := 1 to 10 do
  begin
    if not IsAppRunning() then
      Break;
    Sleep(500);
  end;
  if IsAppRunning() then
  begin
    Log('Toujours ouvert : arrêt forcé de tous les processus.');
    Exec(ExpandConstant('{sys}\taskkill.exe'), '/F /T /IM "' + AppExeName + '"', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
    Sleep(1000);
  end;
  if IsAppRunning() then
    Log('ATTENTION : le programme est encore ouvert (droits insuffisants ?).')
  else
    Log('Programme fermé.');
end;

{ Désinstalle silencieusement une version installée (portée machine ou utilisateur). }
procedure UninstallFrom(RootKey: Integer; ScopeName: String);
var
  Cmd: String;
  ResultCode, I: Integer;
begin
  if not RegQueryStringValue(RootKey, UninstallKey, 'UninstallString', Cmd) then
  begin
    Log('Aucune version précédente installée (' + ScopeName + ').');
    Exit;
  end;
  Cmd := RemoveQuotes(Cmd);
  if not FileExists(Cmd) then
    Exit;
  Log('Désinstallation de la version précédente (' + ScopeName + ') : ' + Cmd);
  if Exec(Cmd, '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART', '', SW_HIDE, ewWaitUntilTerminated, ResultCode) then
  begin
    { Le désinstalleur Inno se relance depuis %TEMP% : on attend la disparition de unins000.exe. }
    for I := 1 to 60 do
    begin
      if not FileExists(Cmd) then
        Break;
      Sleep(500);
    end;
    Log('Version précédente désinstallée (code ' + IntToStr(ResultCode) + ').');
  end
  else
    Log('Impossible de lancer le désinstalleur précédent : installation par-dessus.');
end;

{ Appelé après le clic sur « Installer », avant la copie des fichiers. }
function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  Result := '';
  CloseRunningApp();
  UninstallFrom(HKLM, 'tous les utilisateurs');
  UninstallFrom(HKCU, 'utilisateur courant');
  if IsAppRunning() then
    Result := 'Windows Command Center est encore ouvert et n''a pas pu être fermé automatiquement. ' +
              'Fermez-le puis relancez l''installation.';
end;

{ Désinstallation : fermer le programme avant de supprimer ses fichiers. }
function InitializeUninstall(): Boolean;
begin
  CloseRunningApp();
  Result := True;
end;
