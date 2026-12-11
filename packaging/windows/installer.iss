; Erciyes PDF - Windows kurulum dosyası (Inno Setup 6)
; Derleme: build_exe.bat ile dist\ErciyesPDF.exe üretildikten sonra bu dosyayı Inno Setup ile derleyin.

#define MyAppName "Erciyes PDF"
#define MyAppVersion "1.0.0"
#define MyAppExe "ErciyesPDF.exe"

[Setup]
AppId={{EC060EA5-498B-4CC3-94E3-1E2F080C8CFA}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher=Erciyes
DefaultDirName={autopf}\Erciyes PDF
DefaultGroupName=Erciyes PDF
OutputDir=..\..\dist
OutputBaseFilename=ErciyesPDF-Kurulum-{#MyAppVersion}
SetupIconFile=..\..\app\assets\erciyes-pdf.ico
UninstallDisplayIcon={app}\{#MyAppExe}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=admin
ArchitecturesInstallIn64BitMode=x64compatible
UsePreviousAppDir=yes

[Languages]
Name: "turkish"; MessagesFile: "compiler:Languages\Turkish.isl"

[Tasks]
Name: "desktopicon"; Description: "Masaüstüne kısayol oluştur"; GroupDescription: "Ek görevler:"

[Files]
Source: "..\..\dist\{#MyAppExe}"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExe}"
Name: "{group}\{#MyAppName} Kaldır"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExe}"; Tasks: desktopicon

[Registry]
; Uygulama kaydı (Windows "Birlikte aç" listesinde görünmesi için)
Root: HKA; Subkey: "Software\Classes\ErciyesPDF.Document"; ValueType: string; ValueName: ""; ValueData: "PDF Belgesi (Erciyes PDF)"; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\ErciyesPDF.Document\DefaultIcon"; ValueType: string; ValueName: ""; ValueData: "{app}\{#MyAppExe},0"
Root: HKA; Subkey: "Software\Classes\ErciyesPDF.Document\shell\open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#MyAppExe}"" ""%1"""
Root: HKA; Subkey: "Software\Classes\Applications\{#MyAppExe}\shell\open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#MyAppExe}"" ""%1"""; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\Applications\{#MyAppExe}\SupportedTypes"; ValueType: string; ValueName: ".pdf"; ValueData: ""
Root: HKA; Subkey: "Software\Classes\.pdf\OpenWithProgids"; ValueType: none; ValueName: "ErciyesPDF.Document"; Flags: uninsdeletevalue

[Run]
Filename: "{app}\{#MyAppExe}"; Description: "Erciyes PDF'i şimdi başlat"; Flags: nowait postinstall skipifsilent
