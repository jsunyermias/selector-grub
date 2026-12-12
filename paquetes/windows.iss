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
LanguageDetectionMethod=none
UsePreviousLanguage=no

[Languages]
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "es"; MessagesFile: "compiler:Languages\Spanish.isl"
Name: "ca"; MessagesFile: "compiler:Languages\Catalan.isl"
Name: "fr"; MessagesFile: "compiler:Languages\French.isl"
Name: "de"; MessagesFile: "compiler:Languages\German.isl"
Name: "it"; MessagesFile: "compiler:Languages\Italian.isl"
Name: "ptbr"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"
Name: "nl"; MessagesFile: "compiler:Languages\Dutch.isl"
Name: "pl"; MessagesFile: "compiler:Languages\Polish.isl"
Name: "ja"; MessagesFile: "compiler:Languages\Japanese.isl"

[CustomMessages]
en.LaunchSelector=Open the selector
es.LaunchSelector=Abrir el selector
ca.LaunchSelector=Obre el selector
fr.LaunchSelector=Ouvrir le sélecteur
de.LaunchSelector=Startauswahl öffnen
it.LaunchSelector=Apri il selettore
ptbr.LaunchSelector=Abrir o seletor
nl.LaunchSelector=Opstartkiezer openen
pl.LaunchSelector=Otwórz wybór systemu
ja.LaunchSelector=セレクターを開く

[Files]
Source: "..\winui\publish\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{autoprograms}\Selector GRUB"; Filename: "{app}\SelectorGRUB.exe"
Name: "{autodesktop}\Selector GRUB"; Filename: "{app}\SelectorGRUB.exe"

[Run]
Filename: "{app}\SelectorGRUB.exe"; Description: "{cm:LaunchSelector}"; Flags: nowait postinstall skipifsilent
