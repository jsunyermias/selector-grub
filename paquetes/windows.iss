; Crea Instalar-SelectorGRUB.exe: iscc /DVersion=1.0.0 paquetes\windows.iss
#ifndef Version
  #define Version "0.0.0"
#endif

[Setup]
AppId={{7C2F1B64-5A0E-4E0B-9C55-3C1D0E6B7A21}
AppName=Selector GRUB
AppVersion={#Version}
AppPublisher=jsunyermias
AppPublisherURL=https://github.com/jsunyermias/selector-grub
DefaultDirName={autopf}\Selector GRUB
DisableDirPage=yes
DisableProgramGroupPage=yes
DisableReadyPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
SetupIconFile=..\winui\Assets\selector.ico
UninstallDisplayIcon={app}\SelectorGRUB.exe
OutputDir=..\salida
OutputBaseFilename=Instalar-SelectorGRUB
Compression=lzma2
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "es"; MessagesFile: "compiler:Languages\Spanish.isl"

[Files]
Source: "..\winui\publish\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{autoprograms}\Elegir opción de arranque"; Filename: "{app}\SelectorGRUB.exe"
Name: "{autodesktop}\Elegir opción de arranque"; Filename: "{app}\SelectorGRUB.exe"

[Run]
Filename: "{app}\SelectorGRUB.exe"; Description: "Abrir el selector"; Flags: nowait postinstall skipifsilent
