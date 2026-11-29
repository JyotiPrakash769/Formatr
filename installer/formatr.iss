; FORMATR installer (Inno Setup 6)
;   iscc /DAppVersion=2.1.0 installer\formatr.iss
; Expects the PyInstaller output in dist\FORMATR and the icon in dist\formatr.ico
; (both made by `python build_app.py`). Installs per user: no admin rights needed.

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif
#define AppName "FORMATR"
#define AppExe "FORMATR.exe"

[Setup]
AppId={{6C1E3A2F-8B7D-4B9E-9C2A-5F4D2E7A1B30}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=JyotiPrakash769
AppPublisherURL=https://github.com/JyotiPrakash769/Formatr
AppSupportURL=https://github.com/JyotiPrakash769/Formatr/issues
AppUpdatesURL=https://github.com/JyotiPrakash769/Formatr/releases
DefaultDirName={localappdata}\Programs\{#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\dist
OutputBaseFilename=FORMATR_Setup_{#AppVersion}
SetupIconFile=..\dist\formatr.ico
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppName}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.17763
CloseApplications=yes
ChangesAssociations=yes
LicenseFile=..\dist\FORMATR\THIRD_PARTY_NOTICES.txt

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "contextmenu"; Description: "Add a FORMATR menu (convert, compress, extract audio...) when right-clicking files in File Explorer"; GroupDescription: "Integration:"
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "..\dist\FORMATR\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[InstallDelete]
; Remove files from an older version that the new one no longer ships (e.g. the Qt runtime of 2.0)
Type: filesandordirs; Name: "{app}\_internal"

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExe}"; AppUserModelID: "JyotiPrakash769.FORMATR"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Registry]
; Explorer right-click submenu "FORMATR" for every file type (on Windows 11 it is under "Show more options").
; Kept in sync with backend/desktop.py MENU_ITEMS (Settings can also turn it on/off).
Root: HKCU; Subkey: "Software\Classes\*\shell\FORMATR"; ValueType: string; ValueName: "MUIVerb"; ValueData: "FORMATR"; Flags: uninsdeletekey; Tasks: contextmenu
Root: HKCU; Subkey: "Software\Classes\*\shell\FORMATR"; ValueType: string; ValueName: "Icon"; ValueData: """{app}\{#AppExe}"",0"; Tasks: contextmenu
Root: HKCU; Subkey: "Software\Classes\*\shell\FORMATR"; ValueType: string; ValueName: "SubCommands"; ValueData: ""; Tasks: contextmenu
Root: HKCU; Subkey: "Software\Classes\*\shell\FORMATR\shell\01open"; ValueType: string; ValueName: "MUIVerb"; ValueData: "Open in FORMATR"; Tasks: contextmenu
Root: HKCU; Subkey: "Software\Classes\*\shell\FORMATR\shell\01open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" ""%1"""; Tasks: contextmenu
Root: HKCU; Subkey: "Software\Classes\*\shell\FORMATR\shell\02jpg"; ValueType: string; ValueName: "MUIVerb"; ValueData: "Convert to JPG"; Tasks: contextmenu
Root: HKCU; Subkey: "Software\Classes\*\shell\FORMATR\shell\02jpg"; ValueType: string; ValueName: "AppliesTo"; ValueData: "System.Kind:=picture"; Tasks: contextmenu
Root: HKCU; Subkey: "Software\Classes\*\shell\FORMATR\shell\02jpg\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" convert --to jpg --notify ""%1"""; Tasks: contextmenu
Root: HKCU; Subkey: "Software\Classes\*\shell\FORMATR\shell\03png"; ValueType: string; ValueName: "MUIVerb"; ValueData: "Convert to PNG"; Tasks: contextmenu
Root: HKCU; Subkey: "Software\Classes\*\shell\FORMATR\shell\03png"; ValueType: string; ValueName: "AppliesTo"; ValueData: "System.Kind:=picture"; Tasks: contextmenu
Root: HKCU; Subkey: "Software\Classes\*\shell\FORMATR\shell\03png\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" convert --to png --notify ""%1"""; Tasks: contextmenu
Root: HKCU; Subkey: "Software\Classes\*\shell\FORMATR\shell\04pdf"; ValueType: string; ValueName: "MUIVerb"; ValueData: "Convert to PDF"; Tasks: contextmenu
Root: HKCU; Subkey: "Software\Classes\*\shell\FORMATR\shell\04pdf\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" convert --to pdf --notify ""%1"""; Tasks: contextmenu
Root: HKCU; Subkey: "Software\Classes\*\shell\FORMATR\shell\05email"; ValueType: string; ValueName: "MUIVerb"; ValueData: "Compress for email"; Tasks: contextmenu
Root: HKCU; Subkey: "Software\Classes\*\shell\FORMATR\shell\05email"; ValueType: string; ValueName: "AppliesTo"; ValueData: "System.Kind:=picture"; Tasks: contextmenu
Root: HKCU; Subkey: "Software\Classes\*\shell\FORMATR\shell\05email\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" preset email-photo --notify ""%1"""; Tasks: contextmenu
Root: HKCU; Subkey: "Software\Classes\*\shell\FORMATR\shell\06clean"; ValueType: string; ValueName: "MUIVerb"; ValueData: "Remove location data"; Tasks: contextmenu
Root: HKCU; Subkey: "Software\Classes\*\shell\FORMATR\shell\06clean"; ValueType: string; ValueName: "AppliesTo"; ValueData: "System.Kind:=picture"; Tasks: contextmenu
Root: HKCU; Subkey: "Software\Classes\*\shell\FORMATR\shell\06clean\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" preset clean-photo --notify ""%1"""; Tasks: contextmenu
Root: HKCU; Subkey: "Software\Classes\*\shell\FORMATR\shell\07whatsapp"; ValueType: string; ValueName: "MUIVerb"; ValueData: "Compress for WhatsApp (16 MB)"; Tasks: contextmenu
Root: HKCU; Subkey: "Software\Classes\*\shell\FORMATR\shell\07whatsapp"; ValueType: string; ValueName: "AppliesTo"; ValueData: "System.Kind:=video"; Tasks: contextmenu
Root: HKCU; Subkey: "Software\Classes\*\shell\FORMATR\shell\07whatsapp\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" preset whatsapp-video --notify ""%1"""; Tasks: contextmenu
Root: HKCU; Subkey: "Software\Classes\*\shell\FORMATR\shell\08mp3"; ValueType: string; ValueName: "MUIVerb"; ValueData: "Extract audio as MP3"; Tasks: contextmenu
Root: HKCU; Subkey: "Software\Classes\*\shell\FORMATR\shell\08mp3"; ValueType: string; ValueName: "AppliesTo"; ValueData: "System.Kind:=video"; Tasks: contextmenu
Root: HKCU; Subkey: "Software\Classes\*\shell\FORMATR\shell\08mp3\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" preset mp3 --notify ""%1"""; Tasks: contextmenu
Root: HKCU; Subkey: "Software\Classes\*\shell\FORMATR\shell\09smallpdf"; ValueType: string; ValueName: "MUIVerb"; ValueData: "Make PDF smaller"; Tasks: contextmenu
Root: HKCU; Subkey: "Software\Classes\*\shell\FORMATR\shell\09smallpdf"; ValueType: string; ValueName: "AppliesTo"; ValueData: "System.FileExtension:="".pdf"""; Tasks: contextmenu
Root: HKCU; Subkey: "Software\Classes\*\shell\FORMATR\shell\09smallpdf\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" preset small-pdf --notify ""%1"""; Tasks: contextmenu

; Notification identity (name and icon shown on Windows toasts)
Root: HKCU; Subkey: "Software\Classes\AppUserModelId\JyotiPrakash769.FORMATR"; ValueType: string; ValueName: "DisplayName"; ValueData: "FORMATR"; Flags: uninsdeletekey
Root: HKCU; Subkey: "Software\Classes\AppUserModelId\JyotiPrakash769.FORMATR"; ValueType: string; ValueName: "IconUri"; ValueData: "{app}\_internal\frontend\logo.png"

[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; Settings and window data live in %APPDATA%\FORMATR; converted files are never touched
Type: filesandordirs; Name: "{userappdata}\FORMATR\webview"
