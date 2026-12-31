; ACR Daily's installer (Inno Setup 6): the app as a folder (build_folder.bat: dist\ACR-Daily\, PyInstaller one-dir,
; no UPX, its version info) put in the player's own programs folder, with a Start menu entry, a desktop shortcut if they
; want one, and an uninstaller in Windows' Apps list. No administrator rights: nothing outside the player's own folders.
; Why (the user, 24 Nov 2026: "Work on the app being, not clearly seen as virus for browsers and windows ... the end
; product should be a zip ... an installer (which installs things, and ask to make a desktop copy etc)"): a one-file exe
; that unpacks itself into a temp folder at every start is what antivirus heuristics flag most; an installed folder,
; a known installer and an uninstall entry are what ordinary programs look like. (Code signing: later, docs/installer.md.)
;
; Built by .github/workflows/release.yml:  iscc /DMyAppVersion=0.2.1 installer.iss  -> dist\ACR-Daily-Setup.exe
; The app's UPDATE (client/acr_daily/updater.py) runs it with /VERYSILENT /SUPPRESSMSGBOXES /UPDATE=1: the new
; version in place, the app started again. The version there is put aside first and only deleted once the new one is in: it
; was deleted first, and one file in use (an antivirus looking at it) ended the update with nothing left to open and not a
; word (issue #204, 27 Dec 2026; tried by tools/updatetest).

#ifndef MyAppVersion
  #define MyAppVersion "0.0.0"
#endif

[Setup]
AppId={{6C9F2E3A-8D41-4B7A-9E0C-ACDA11F00D02}
AppName=ACR Daily
AppVersion={#MyAppVersion}
AppVerName=ACR Daily {#MyAppVersion}
AppPublisher=ACR Daily (open source, MIT)
AppPublisherURL=https://acrdaily.com
AppSupportURL=https://acrdaily.com/report
AppUpdatesURL=https://acrdaily.com
VersionInfoVersion={#MyAppVersion}
VersionInfoDescription=ACR Daily installer
VersionInfoProductName=ACR Daily
DefaultDirName={localappdata}\Programs\ACR Daily
DefaultGroupName=ACR Daily
DisableProgramGroupPage=yes
DisableDirPage=auto
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
OutputDir=dist
OutputBaseFilename=ACR-Daily-Setup
SetupIconFile=acr_daily\icon.ico
UninstallDisplayIcon={app}\ACR-Daily.exe
UninstallDisplayName=ACR Daily
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
RestartApplications=no
SetupLogging=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible

[Tasks]
Name: "desktopicon"; Description: "Put a shortcut on the desktop"; GroupDescription: "Shortcuts:"

[Files]
Source: "dist\ACR-Daily\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{autoprograms}\ACR Daily"; Filename: "{app}\ACR-Daily.exe"
; (not by an update: it put the one its owner had thrown away back each time. One that is there stays)
Name: "{autodesktop}\ACR Daily"; Filename: "{app}\ACR-Daily.exe"; Tasks: desktopicon; Check: not IsUpdate

[Run]
Filename: "{app}\ACR-Daily.exe"; Description: "Start ACR Daily"; Flags: nowait postinstall skipifsilent
; (an update from the app itself: started again, as the one-file app's update does)
Filename: "{app}\ACR-Daily.exe"; Parameters: "--updated"; Flags: nowait; Check: IsUpdate

[UninstallDelete]
Type: filesandordirs; Name: "{app}\_internal"
Type: filesandordirs; Name: "{app}\_internal.old*"
Type: files; Name: "{app}\ACR-Daily.exe.old"

[Code]
var
  AppDir, OldDir: String;       // (where the old version was, and where it was put aside)
  Aside, Done: Boolean;

function IsUpdate: Boolean;
begin
  Result := ExpandConstant('{param:UPDATE|0}') = '1';
end;

// Every file of a folder moved into another, one by one. A DLL that a running program has loaded can be moved, though its folder
// can't: the game, started by a Steam that ACR Daily had started, had our VCRUNTIME140.dll (issue #224). False: one couldn't.
function MoveAll(FromDir, ToDir: String): Boolean;
var
  F: TFindRec;
begin
  Result := ForceDirectories(ToDir);
  if not Result then exit;
  if FindFirst(FromDir + '\*', F) then
    try
      repeat
        if (F.Name <> '.') and (F.Name <> '..') then begin
          if F.Attributes and FILE_ATTRIBUTE_DIRECTORY <> 0 then
            Result := MoveAll(FromDir + '\' + F.Name, ToDir + '\' + F.Name)
          else
            Result := RenameFile(FromDir + '\' + F.Name, ToDir + '\' + F.Name);
        end;
      until not Result or not FindNext(F);
    finally
      FindClose(F);
    end;
end;

// Whether MoveAll can move them all, each tried where it is: a move given up half way leaves an app that doesn't open, if the PC or
// this installer is ended just then (seen in tools/updatetest, 30 Dec 2026).
function CanMoveAll(Dir: String): Boolean;
var
  F: TFindRec;
  P: String;
  I: Integer;
begin
  Result := True;
  if FindFirst(Dir + '\*', F) then
    try
      repeat
        if (F.Name <> '.') and (F.Name <> '..') then begin
          P := Dir + '\' + F.Name;
          if F.Attributes and FILE_ATTRIBUTE_DIRECTORY <> 0 then
            Result := CanMoveAll(P)
          else begin
            Result := RenameFile(P, P + '.moving');
            if Result then
              for I := 1 to 20 do begin
                if RenameFile(P + '.moving', P) then break;
                Sleep(250);
              end;
          end;
        end;
      until not Result or not FindNext(F);
    finally
      FindClose(F);
    end;
end;

// The version there out of the way, whole: a file it had and the new one doesn't must not linger. Windows renames a folder
// only when nothing in it is open, so nothing has changed when this says no. OneByOne: its files then, and back if one can't.
function PutAside(OneByOne: Boolean): Boolean;
var
  N, I: Integer;
begin
  AppDir := ExpandConstant('{app}');
  Result := True;
  if not DirExists(AppDir + '\_internal') then exit;
  // (an older one still there: a file of it is in use since the last update)
  OldDir := AppDir + '\_internal.old';
  N := 1;
  while DirExists(OldDir) and not DelTree(OldDir, True, True, True) and (N < 20) do begin
    N := N + 1;
    OldDir := AppDir + '\_internal.old' + IntToStr(N);
  end;
  Result := RenameFile(AppDir + '\_internal', OldDir);
  if not Result and OneByOne and CanMoveAll(AppDir + '\_internal') then begin
    Result := MoveAll(AppDir + '\_internal', OldDir);
    if Result then
      DelTree(AppDir + '\_internal', True, True, True)
    else
      // (all of them back before anything else: only then the folder they were in goes)
      for I := 1 to 20 do begin
        if MoveAll(OldDir, AppDir + '\_internal') then begin
          DelTree(OldDir, True, True, True);
          break;
        end;
        Sleep(500);
      end;
  end;
  if Result then begin
    Aside := True;
    FileCopy(AppDir + '\ACR-Daily.exe', AppDir + '\ACR-Daily.exe.old', False);
  end;
end;

// The app's own update: up to 30 s for the old app to close and for whatever looks at its files; a text ends it here.
function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  I, Code: Integer;
begin
  Result := '';
  if not IsUpdate then exit;
  for I := 1 to 60 do begin
    // (one by one only once the old app has had its time to close, or was ended; and three times, not each time: 1,451 files there
    // and back at every try kept the player without the app for 53 s instead of 30, on a slow PC far longer, 30 Dec 2026)
    if PutAside((I = 23) or (I = 40) or (I = 60)) then exit;
    // (an old app that doesn't close: it asked for this and only had to quit)
    if I = 20 then Exec(ExpandConstant('{sys}\taskkill.exe'), '/F /IM ACR-Daily.exe', '', SW_HIDE, ewWaitUntilTerminated, Code);
    Sleep(500);
  end;
  Result := 'A file of ACR Daily is in use.';
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  I: Integer;
begin
  // (by hand: once Setup has closed the app. Not put aside: written over, Setup asks about a file in use)
  if (CurStep = ssInstall) and not IsUpdate then
    for I := 1 to 10 do begin
      if PutAside(I > 7) then break;
      Sleep(300);
    end;
  if CurStep = ssPostInstall then begin
    Done := True;
    if Aside then begin
      DelTree(OldDir, True, True, True);        // (one in use stays: the app takes it out later, updater.cleanup_old)
      DeleteFile(AppDir + '\ACR-Daily.exe.old');
    end;
  end;
end;

// Ended before the new version was in: the old one back as it was, and after the app's own update open again.
procedure DeinitializeSetup;
var
  I, Code: Integer;
  Logs: String;
begin
  if Done then exit;
  if Aside then begin
    DelTree(AppDir + '\_internal', True, True, True);
    if not RenameFile(OldDir, AppDir + '\_internal') then MoveAll(OldDir, AppDir + '\_internal');
    // (in use still: the one that was never replaced)
    for I := 1 to 20 do begin
      if not FileExists(AppDir + '\ACR-Daily.exe.old') then break;
      if FileCopy(AppDir + '\ACR-Daily.exe.old', AppDir + '\ACR-Daily.exe', False) then begin
        DeleteFile(AppDir + '\ACR-Daily.exe.old');
        break;
      end;
      Sleep(500);
    end;
  end;
  if not IsUpdate or (AppDir = '') then exit;
  Logs := ExpandConstant('{userappdata}\ACR Daily\logs');
  ForceDirectories(Logs);
  FileCopy(ExpandConstant('{log}'), Logs + '\update.log', False);
  Exec(AppDir + '\ACR-Daily.exe', '', AppDir, SW_SHOW, ewNoWait, Code);
  MsgBox('ACR Daily could not be updated: one of its files is in use, maybe by an antivirus.' + #13#10#13#10 +
    'Your version is still here. Restart the PC and update again, or get the new one from https://acrdaily.com', mbError, MB_OK);
end;
