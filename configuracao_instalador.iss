; Script para o Inno Setup do Upload e tratamentos de arquivos para a IA

[Setup]
; Informações básicas do Aplicativo
AppId={{D8C2B3A1-F9E2-4C7D-8A90-DC9AF966FEF2}}
AppName=Upload e tratamentos de arquivos para a IA
AppVersion=1.0
AppPublisher=Schiavo
AppPublisherURL=https://www.schiavo.com.br
AppSupportURL=https://www.schiavo.com.br
AppUpdatesURL=https://www.schiavo.com.br
DefaultDirName=C:\ControleIA
DisableProgramGroupPage=yes
; Onde o instalador final será salvo
OutputDir=C:\Antigravity\Output
OutputBaseFilename=Instalador_Controle_IA
Compression=lzma
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "brazilianportuguese"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
; O executável principal e a pasta internal (que o PyInstaller gerou)
Source: "C:\Antigravity\dist\main\main.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "C:\Antigravity\dist\main\_internal\*"; DestDir: "{app}\_internal"; Flags: ignoreversion recursesubdirs createallsubdirs
; Arquivos de configuração e visual (Obrigatórios para o app rodar)
Source: "C:\Antigravity\static\*"; DestDir: "{app}\static"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "C:\Antigravity\.env"; DestDir: "{app}"; Flags: ignoreversion
Source: "C:\Antigravity\prompt_ia.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "C:\Antigravity\glossary.json"; DestDir: "{app}"; Flags: ignoreversion
Source: "C:\Antigravity\parar_servidor.bat"; DestDir: "{app}"; Flags: ignoreversion
Source: "C:\Antigravity\iniciar_invisivel.vbs"; DestDir: "{app}"; Flags: ignoreversion
Source: "C:\Antigravity\INICIAR_SERVIDOR.bat"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\INICIAR SERVIDOR - Upload IA"; Filename: "{app}\INICIAR_SERVIDOR.bat"
Name: "{autoprograms}\PARAR SERVIDOR - Upload IA"; Filename: "{app}\parar_servidor.bat"
Name: "{autodesktop}\INICIAR SERVIDOR - Upload IA"; Filename: "{app}\INICIAR_SERVIDOR.bat"; Tasks: desktopicon
