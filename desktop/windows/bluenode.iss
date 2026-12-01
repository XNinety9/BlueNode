; Inno Setup script of the BlueNode desktop app for Windows (x64).
;   iscc /DMyAppVersion=0.5.0 /DSourceDir=..\..\dist\BlueNode desktop\windows\bluenode.iss
; Output: dist\BlueNode-Setup-x64.exe. A per-user install: no administrator rights needed.

#ifndef MyAppVersion
  #define MyAppVersion "0.0.0"
#endif
#ifndef SourceDir
  #define SourceDir "..\..\dist\BlueNode"
#endif

[Setup]
AppId={{6C1E0B4A-3F59-4E8B-9D2A-B1E7C0D5A8F3}
AppName=BlueNode
AppVersion={#MyAppVersion}
AppVerName=BlueNode {#MyAppVersion}
AppPublisher=BlueNode
AppPublisherURL=https://xninety9.github.io/BlueNode/
AppSupportURL=https://github.com/XNinety9/BlueNode/issues
DefaultDirName={localappdata}\Programs\BlueNode
DefaultGroupName=BlueNode
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\..\dist
OutputBaseFilename=BlueNode-Setup-x64
SetupIconFile=bluenode.ico
UninstallDisplayIcon={app}\BlueNode.exe
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
; an upgrade while BlueNode runs: ask to close it (the app holds this mutex), never half-replace the folder
AppMutex=BlueNodeDesktop
CloseApplications=yes
RestartApplications=no
LicenseFile=..\..\LICENSE

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\BlueNode"; Filename: "{app}\BlueNode.exe"
Name: "{group}\Uninstall BlueNode"; Filename: "{uninstallexe}"
Name: "{autodesktop}\BlueNode"; Filename: "{app}\BlueNode.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\BlueNode.exe"; Description: "{cm:LaunchProgram,BlueNode}"; Flags: nowait postinstall skipifsilent

[Code]
const
  WebView2Key = 'SOFTWARE\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}';

function HasWebView2(): Boolean;
var
  Version: String;
begin
  Result :=
    (RegQueryStringValue(HKLM, 'SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}', 'pv', Version)
      and (Version <> '') and (Version <> '0.0.0.0'))
    or (RegQueryStringValue(HKLM, WebView2Key, 'pv', Version) and (Version <> '') and (Version <> '0.0.0.0'))
    or (RegQueryStringValue(HKCU, WebView2Key, 'pv', Version) and (Version <> '') and (Version <> '0.0.0.0'));
end;

function InitializeSetup(): Boolean;
var
  Code: Integer;
begin
  Result := True;
  if not HasWebView2() then
  begin
    if WizardSilent() then
      Log('WebView2 runtime not found: BlueNode needs it to show its window')
    else if MsgBox('BlueNode needs the Microsoft Edge WebView2 Runtime, which this computer does not seem to have.' + #13#10#13#10 +
                   'Open its download page now? You can install BlueNode anyway and add WebView2 afterwards.',
                   mbConfirmation, MB_YESNO) = IDYES then
      ShellExec('open', 'https://go.microsoft.com/fwlink/p/?LinkId=2124703', '', '', SW_SHOWNORMAL, ewNoWait, Code);
  end;
end;
