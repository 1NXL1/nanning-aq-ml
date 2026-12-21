; ============================================================
;  Inno Setup 6 安装脚本（推荐方式）
;  用法：在 Inno Setup 中打开本文件按 F9 编译，或命令行：
;        "C:\Program Files (x86)\Inno Setup 6\ISCC.exe" installer.iss
;  前置条件：已执行 build_windows.bat，生成 dist\NanningAQ\NanningAQ.exe
;  产物：installer_out\NanningAQ_Setup_1.0.0.exe（含安装向导）
; ============================================================

#define MyAppName "南宁市空气质量次日预测与高值日识别系统"
#define MyAppShortName "NanningAQ"
#define MyAppVersion "1.0.0"
#define MyAppPublisher "农雪莲（南宁师范大学计算机科学与技术）"

[Setup]
AppId={{8E2C7B31-6E4A-4C1B-9F2D-3A5E7C9B1D40}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\{#MyAppShortName}
DefaultGroupName={#MyAppName}
DisableDirPage=no
DisableProgramGroupPage=yes
OutputDir=installer_out
OutputBaseFilename=NanningAQ_Setup_{#MyAppVersion}
SetupIconFile=assets\app.ico
UninstallDisplayIcon={app}\NanningAQ.exe
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
PrivilegesRequired=admin
ShowLanguageDialog=no

[Languages]
; 使用 Inno Setup 自带语言文件；若本地缺失中文语言包，安装向导以英文显示，功能不受影响
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "创建桌面快捷方式（可取消勾选）"; GroupDescription: "附加任务："; Flags: unchecked

[Files]
Source: "dist\NanningAQ\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
; 样例输入文件随程序一起安装，位于 {app}\assets\样例_批量输入.csv
Source: "assets\样例_批量输入.csv"; DestDir: "{app}\assets"; Flags: ignoreversion

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\NanningAQ.exe"; IconFilename: "{app}\NanningAQ.exe"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\NanningAQ.exe"; IconFilename: "{app}\NanningAQ.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\NanningAQ.exe"; Description: "安装完成后立即启动程序"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{app}"
