; Inno Setup Script for JEEVA SHOP (Update-Aware)

[Setup]
AppName=JEEVA SHOP
; IMPORTANT: Increment this version number for each new update (e.g., 7.1, 7.2)
AppVersion=9.4
DefaultDirName={autopf}\JEEVA SHOP
DefaultGroupName=JEEVA SHOP
OutputBaseFilename=JEEVA_SHOP_Setup_v9.4
Compression=lzma
SolidCompression=yes 
WizardStyle=modern
SetupIconFile=SoftwareLogo.ico
Password=Bvocsdsa@932006
AlwaysShowDirOnReadyPage=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
; --- Application Files (These WILL be overwritten on update) ---
Source: "dist\main\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs

; --- User Data Files (These WILL NOT be deleted or overwritten) ---
; 'onlyifdoesntexist' installs the file only on the first installation.
; 'uninsneveruninstall' protects the file from being deleted during an update or uninstall.

Source: "users.db"; DestDir: "{app}"; Flags: onlyifdoesntexist uninsneveruninstall
Source: "config.json"; DestDir: "{app}"; Flags: onlyifdoesntexist uninsneveruninstall
Source: "token.json"; DestDir: "{app}"; Flags: onlyifdoesntexist uninsneveruninstall
Source: "SoftwareLogo.ico"; DestDir: "{app}"; Flags: uninsneveruninstall

; This protects the entire CSV folder and everything inside it.
Source: "CSV\*"; DestDir: "{app}\CSV"; Flags: recursesubdirs createallsubdirs uninsneveruninstall

; --- NEW: PDF and Printing Engines (CRITICAL FOR STANDALONE PRINTING) ---
Source: "wkhtmltopdf\*"; DestDir: "{app}\wkhtmltopdf"; Flags: recursesubdirs createallsubdirs
Source: "SumatraPDF\*"; DestDir: "{app}\SumatraPDF"; Flags: recursesubdirs createallsubdirs

[Icons]
Name: "{group}\JEEVA SHOP"; Filename: "{app}\main.exe"; IconFilename: "{app}\SoftwareLogo.ico"
Name: "{commondesktop}\JEEVA SHOP"; Filename: "{app}\main.exe"; IconFilename: "{app}\SoftwareLogo.ico"; Tasks: desktopicon

[Run]
Filename: "{app}\main.exe"; Description: "{cm:LaunchProgram,JEEVA SHOP}"; Flags: nowait postinstall skipifsilent