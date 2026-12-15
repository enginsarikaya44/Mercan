; Mercan kurulum betigi (Inno Setup 6)
; Once PyInstaller ciktisi olmali: dist\Mercan\Mercan.exe
; Derleme: installer_yap.bat  ya da  ISCC installer\mercan.iss

#define AppName "Mercan"

; --- Eski exe'yi paketlememek icin guvenlik kontrolu -------------------------
; installer_yap.bat ve GitHub Actions surumu /DAppVersion=... ile verir ve exe'yi
; her seferinde yeniden derler. Bu betik Inno Setup'ta elle derlenirse surum
; dist\Mercan\VERSION.txt'den okunur; o dosya yoksa exe eski demektir ve
; kurulum dosyasi olusturulmaz.
#ifndef AppVersion
  #define VerPath AddBackslash(SourcePath) + "..\dist\Mercan\VERSION.txt"
  #if !FileExists(VerPath)
    #error "Mercan.exe guncel degil (dist\Mercan\VERSION.txt yok). Kurulum dosyasini installer_yap.bat ile olustur."
  #endif
  #define VerHandle FileOpen(VerPath)
  #define AppVersion Trim(FileRead(VerHandle))
  #expr FileClose(VerHandle)
#endif
#define AppExe "Mercan.exe"

[Setup]
AppId={{6C1E2F4A-9B3D-4E57-A8C2-5D0F7E1B3A92}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=Mercan
DefaultDirName={localappdata}\Programs\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
; Yonetici izni istemez, kullanici klasorune kurar
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
OutputDir=..\dist
OutputBaseFilename=Mercan-Setup-{#AppVersion}
SetupIconFile=..\assets\mercan.ico
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppName}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.22000
CloseApplications=force
RestartApplications=no

[Languages]
Name: "turkish"; MessagesFile: "compiler:Languages\Turkish.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[CustomMessages]
turkish.AutoStart=Windows açılınca Mercan'ı başlat
english.AutoStart=Start Mercan with Windows
turkish.Launch=Mercan'ı şimdi başlat
english.Launch=Launch Mercan now

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked
Name: "autostart"; Description: "{cm:AutoStart}"

[Files]
Source: "..\dist\Mercan\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "{#AppName}"; ValueData: """{app}\{#AppExe}"""; Tasks: autostart; Flags: uninsdeletevalue
; Kaldirirken, uygulamanin kendi ekledigi baslangic kaydini da sil
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueName: "{#AppName}"; Flags: dontcreatekey uninsdeletevalue

[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:Launch}"; Flags: nowait postinstall skipifsilent
; Otomatik guncelleme sessiz kurulum yapar; bitince Mercan'i yeniden ac
Filename: "{app}\{#AppExe}"; Flags: nowait; Check: WizardSilent

[UninstallRun]
Filename: "{sys}\taskkill.exe"; Parameters: "/IM {#AppExe} /F"; Flags: runhidden; RunOnceId: "KillMercan"

[Code]
function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  Code: Integer;
begin
  { Calisan eski surumu kapat, dosyalar kilitli kalmasin }
  Exec(ExpandConstant('{sys}\taskkill.exe'), '/IM {#AppExe} /F', '', SW_HIDE, ewWaitUntilTerminated, Code);
  Result := '';
end;
