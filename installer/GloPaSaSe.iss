; Inno Setup script for GloPaSaSe IPTV-Player. Built by build_exe.py, which passes
; AppVersion, BuildDir (holds dist\GloPaSaSe from PyInstaller) and DefaultData.
;
; Installs for the current user only (no admin rights) in %LOCALAPPDATA%\Programs\GloPaSaSe,
; with desktop and Start-menu shortcuts. The data folder (playlists, settings, Provider.conf,
; Recordings) is chosen on its own page and stored in {app}\GloPaSaSe.ini, which GloPaSaSe.exe
; reads at start, and in HKCU\Software\GloPaSaSe\DataFolder (also the default on reinstall). Uninstalling leaves the data folder alone.

#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif
#ifndef BuildDir
  #define BuildDir "..\build"
#endif
#ifndef DefaultData
  #define DefaultData ""
#endif

#define AppName "GloPaSaSe IPTV-Player"
#define AppExe "GloPaSaSe.exe"
#define AppUserModelID "GloPaSaSe.IPTVPlayer"

[Setup]
AppId={{6F0B7C1E-5B7E-4C55-9A0E-2F3C9D3B8A41}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=GloPaSaSe
DefaultDirName={localappdata}\Programs\GloPaSaSe
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir={#BuildDir}
OutputBaseFilename=GloPaSaSe-Setup-{#AppVersion}
SetupIconFile=..\assets\glopasase.ico
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppName}
WizardStyle=modern
Compression=lzma2/max
SolidCompression=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=yes

[Languages]
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "nl"; MessagesFile: "compiler:Languages\Dutch.isl"
Name: "de"; MessagesFile: "compiler:Languages\German.isl"
Name: "es"; MessagesFile: "compiler:Languages\Spanish.isl"

[CustomMessages]
en.DataTitle=Data folder
en.DataSubtitle=Where should GloPaSaSe keep its playlists, settings and recordings?
en.DataText=Playlists, settings, favourites, schedules, Provider.conf and the Recordings folder are kept in this folder. Choose your existing folder to keep using your current setup.
en.NoVlc=VLC media player (64-bit) was not found in Program Files.%n%nGloPaSaSe uses VLC to play and record. Install it from videolan.org before starting GloPaSaSe.%n%nContinue anyway?
nl.DataTitle=Gegevensmap
nl.DataSubtitle=Waar moet GloPaSaSe zijn afspeellijsten, instellingen en opnames bewaren?
nl.DataText=Afspeellijsten, instellingen, favorieten, planningen, Provider.conf en de map Recordings staan in deze map. Kies je bestaande map om je huidige instellingen te blijven gebruiken.
nl.NoVlc=VLC media player (64-bit) is niet gevonden in Program Files.%n%nGloPaSaSe gebruikt VLC om af te spelen en op te nemen. Installeer het via videolan.org voor je GloPaSaSe start.%n%nToch doorgaan?
de.DataTitle=Datenordner
de.DataSubtitle=Wo soll GloPaSaSe Wiedergabelisten, Einstellungen und Aufnahmen speichern?
de.DataText=Wiedergabelisten, Einstellungen, Favoriten, Zeitpläne, Provider.conf und der Ordner Recordings liegen in diesem Ordner. Wähle deinen bestehenden Ordner, um deine Einrichtung weiter zu nutzen.
de.NoVlc=VLC media player (64-Bit) wurde in Program Files nicht gefunden.%n%nGloPaSaSe nutzt VLC zum Abspielen und Aufnehmen. Installiere es von videolan.org, bevor du GloPaSaSe startest.%n%nTrotzdem fortfahren?
es.DataTitle=Carpeta de datos
es.DataSubtitle=¿Dónde debe guardar GloPaSaSe sus listas, ajustes y grabaciones?
es.DataText=Las listas, ajustes, favoritos, programaciones, Provider.conf y la carpeta Recordings se guardan en esta carpeta. Elige tu carpeta actual para seguir usando tu configuración.
es.NoVlc=No se encontró VLC media player (64 bits) en Program Files.%n%nGloPaSaSe usa VLC para reproducir y grabar. Instálalo desde videolan.org antes de iniciar GloPaSaSe.%n%n¿Continuar de todos modos?

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "{#BuildDir}\dist\GloPaSaSe\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExe}"; AppUserModelID: "{#AppUserModelID}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; AppUserModelID: "{#AppUserModelID}"; Tasks: desktopicon

[Registry]
Root: HKCU; Subkey: "Software\GloPaSaSe"; ValueType: string; ValueName: "DataFolder"; ValueData: "{code:GetDataDir}"; Flags: uninsdeletekey
; "Start with Windows" (set from the app's Settings) must not outlive the program
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: none; ValueName: "GloPaSaSe IPTV-Player"; Flags: uninsdeletevalue

[INI]
; read first by GloPaSaSe.exe (data_folder() in IPTV_Player.py)
Filename: "{app}\GloPaSaSe.ini"; Section: "Data"; Key: "Folder"; String: "{code:GetDataDir}"

[Dirs]
Name: "{code:GetDataDir}"; Flags: uninsneveruninstall

[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent

[Code]
var
  DataPage: TInputDirWizardPage;

function VlcInstalled: Boolean;
begin
  Result := FileExists(ExpandConstant('{commonpf64}\VideoLAN\VLC\libvlc.dll'));
end;

function InitializeSetup: Boolean;
begin
  Result := True;
  if not VlcInstalled then
    Result := MsgBox(CustomMessage('NoVlc'), mbConfirmation, MB_YESNO) = IDYES;
end;

function DefaultDataDir: String;
begin
  if RegQueryStringValue(HKCU, 'Software\GloPaSaSe', 'DataFolder', Result) and (Result <> '') then
    exit;
  Result := '{#DefaultData}';
  if (Result <> '') and DirExists(Result) then
    exit;
  Result := ExpandConstant('{userdocs}\GloPaSaSe');
end;

procedure InitializeWizard;
begin
  DataPage := CreateInputDirPage(wpSelectDir, CustomMessage('DataTitle'), CustomMessage('DataSubtitle'),
    CustomMessage('DataText'), False, '');
  DataPage.Add('');
  DataPage.Values[0] := DefaultDataDir;
end;

function GetDataDir(Param: String): String;
begin
  Result := DataPage.Values[0];
end;

{ Close a running copy (it may sit in the tray) before files are replaced or removed. }
procedure CloseRunningCopy(Exe: String);
var
  Code: Integer;
begin
  if FileExists(Exe) then
    Exec(Exe, '--exit', '', SW_HIDE, ewWaitUntilTerminated, Code);
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  CloseRunningCopy(ExpandConstant('{app}\{#AppExe}'));
  Result := '';
end;

function InitializeUninstall: Boolean;
begin
  CloseRunningCopy(ExpandConstant('{app}\{#AppExe}'));
  Result := True;
end;
