#define MyAppName "OpenStrand Studio"
#define MyAppVersion "2.1"
#define MyAppPublisher "Yonatan Setbon"
#define MyAppExeName "OpenStrandStudio.exe"
#define MyAppDate "11_Dec_2026"
; Paths are relative to this .iss file (src\inno setup\), so the installer
; compiles from any clone location.
#define SourcePath ".."
#define ExePath "..\dist"

[Setup]
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppContact=ysetbon@gmail.com
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
OutputDir=..\dist
OutputBaseFilename=OpenStrandStudioSetup_{#MyAppDate}_2_1
Compression=lzma2/ultra64
InternalCompressLevel=max
CompressionThreads=auto
LZMAUseSeparateProcess=yes
LZMANumBlockThreads=4
LZMABlockSize=65536
SolidCompression=yes
DiskSpanning=no
MinVersion=6.1sp1
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
UninstallDisplayIcon={app}\box_stitch.ico
SetupIconFile={#SourcePath}\box_stitch.ico

[Languages]
; Each language's What's New is shown on the Information page before installing
; (whats_new_2_1\<language>.txt, UTF-8 with a BOM): a page that scrolls, where the
; nine features fit. The Welcome page is off by default in Inno Setup 6 and its
; label has room for a few lines only.
Name: "english"; MessagesFile: "compiler:Default.isl"; InfoBeforeFile: "whats_new_2_1\english.txt"
Name: "french"; MessagesFile: "compiler:Languages\French.isl"; InfoBeforeFile: "whats_new_2_1\french.txt"
Name: "german"; MessagesFile: "compiler:Languages\German.isl"; InfoBeforeFile: "whats_new_2_1\german.txt"
Name: "italian"; MessagesFile: "compiler:Languages\Italian.isl"; InfoBeforeFile: "whats_new_2_1\italian.txt"
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"; InfoBeforeFile: "whats_new_2_1\spanish.txt"
Name: "portuguese"; MessagesFile: "compiler:Languages\Portuguese.isl"; InfoBeforeFile: "whats_new_2_1\portuguese.txt"
Name: "hebrew"; MessagesFile: "compiler:Languages\Hebrew.isl"; InfoBeforeFile: "whats_new_2_1\hebrew.txt"
Name: "russian"; MessagesFile: "compiler:Languages\Russian.isl"; InfoBeforeFile: "whats_new_2_1\russian.txt"
Name: "finnish"; MessagesFile: "compiler:Languages\Finnish.isl"; InfoBeforeFile: "whats_new_2_1\finnish.txt"
Name: "swedish"; MessagesFile: "compiler:Languages\Swedish.isl"; InfoBeforeFile: "whats_new_2_1\swedish.txt"
Name: "japanese"; MessagesFile: "compiler:Languages\Japanese.isl"; InfoBeforeFile: "whats_new_2_1\japanese.txt"
Name: "chinese"; MessagesFile: "compiler:Languages\ChineseSimplified.isl"; InfoBeforeFile: "whats_new_2_1\chinese.txt"

[Files]
; OpenStrandStudio.exe is one file with everything inside (flags, icons, pictures,
; tutorial videos, samples, sounds, numpy): the app reads them from the exe itself
; (sys._MEIPASS), never from the install folder. So only the exe and the icon the
; shortcuts and .oss files use are installed; copying the folders again would only
; make the installer about 50 MB bigger.
Source: "{#ExePath}\{#MyAppExeName}"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#SourcePath}\box_stitch.ico"; DestDir: "{app}"; Flags: ignoreversion
; The OpenStrand agent's data (craft library, samples, guides): beside the exe, not inside it,
; so the app does not unpack it at every start. The spec writes it to dist\agent_data.
Source: "{#ExePath}\agent_data\*"; DestDir: "{app}\agent_data"; Flags: ignoreversion recursesubdirs createallsubdirs

[InstallDelete]
; The agent's data from an earlier install, so the folder holds this version's files only.
Type: filesandordirs; Name: "{app}\agent_data"
; Folders an older version (2.0 and before) installed next to the exe; 2.1 no longer uses them.
Type: filesandordirs; Name: "{app}\flags"
Type: filesandordirs; Name: "{app}\layer_panel_icons"
Type: filesandordirs; Name: "{app}\guide_images"
Type: filesandordirs; Name: "{app}\mp4"
Type: filesandordirs; Name: "{app}\samples"
Type: filesandordirs; Name: "{app}\images"
Type: files; Name: "{app}\settings_icon.png"

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\box_stitch.ico"; MinVersion: 0,1
Name: "{userdesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\box_stitch.ico"; Tasks: desktopicon
Name: "{userprograms}\{#MyAppName}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\box_stitch.ico"
Name: "{userprograms}\{#MyAppName}\Uninstall {#MyAppName}"; Filename: "{uninstallexe}"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; Flags: unchecked

[Registry]
Root: HKCU; Subkey: "Software\Classes\.oss"; ValueType: string; ValueData: "OpenStrandStudioFile"; Flags: uninsdeletevalue
Root: HKCU; Subkey: "Software\Classes\OpenStrandStudioFile"; ValueType: string; ValueData: "OpenStrand Studio Project"; Flags: uninsdeletekey
Root: HKCU; Subkey: "Software\Classes\OpenStrandStudioFile\DefaultIcon"; ValueType: string; ValueData: "{app}\box_stitch.ico"
Root: HKCU; Subkey: "Software\Classes\OpenStrandStudioFile\shell\open\command"; ValueType: string; ValueData: """{app}\{#MyAppExeName}"" ""%1"""

[UninstallDelete]
Type: filesandordirs; Name: "{userappdata}\OpenStrandStudio"

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchAfterInstall}"; Flags: nowait postinstall skipifsilent

[CustomMessages]
english.LaunchAfterInstall=Launch {#MyAppName} after installation

french.LaunchAfterInstall=Lancer {#MyAppName} après l'installation

german.LaunchAfterInstall={#MyAppName} nach der Installation starten

italian.LaunchAfterInstall=Avvia {#MyAppName} dopo l'installazione

spanish.LaunchAfterInstall=Iniciar {#MyAppName} después de la instalación

portuguese.LaunchAfterInstall=Iniciar {#MyAppName} após a instalação

hebrew.LaunchAfterInstall=הפעל את {#MyAppName} לאחר ההתקנה

russian.LaunchAfterInstall=Запустить {#MyAppName} после установки

finnish.LaunchAfterInstall=Käynnistä {#MyAppName} asennuksen jälkeen

swedish.LaunchAfterInstall=Starta {#MyAppName} efter installationen

japanese.LaunchAfterInstall=インストール後に {#MyAppName} を起動する

chinese.LaunchAfterInstall=安装后启动 {#MyAppName}
