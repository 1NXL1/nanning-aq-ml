; ============================================================
;  NSIS 3 安装脚本（备选方式，中文向导）
;  用法：makensis installer.nsi
;  前置条件：已执行 build_windows.bat，生成 dist\NanningAQ\NanningAQ.exe
;  产物：installer_out\NanningAQ_Setup_1.0.0.exe
; ============================================================

Unicode true
SetCompressor /SOLID lzma
SetCompressorDictSize 64

!include "MUI2.nsh"

!define APP_NAME "南宁市空气质量次日预测与高值日识别系统"
!define APP_SHORT "NanningAQ"
!define APP_VERSION "1.0.0"
!define APP_EXE "NanningAQ.exe"

Name "${APP_NAME}"
OutFile "installer_out\NanningAQ_Setup_${APP_VERSION}.exe"
InstallDir "$PROGRAMFILES64\${APP_SHORT}"
InstallDirRegKey HKLM "Software\${APP_SHORT}" "InstallDir"
RequestExecutionLevel admin
ShowInstDetails show

!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_COMPONENTS
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH

!insertmacro MUI_LANGUAGE "SimpChinese"

LangString DESC_Main ${LANG_SIMPCHINESE} "主程序与运行环境（必需）"
LangString DESC_Desktop ${LANG_SIMPCHINESE} "在桌面创建程序快捷方式（可选）"

Section "主程序（必需）" SEC_MAIN
  SectionIn RO
  SetOutPath "$INSTDIR"
  SetOverwrite on
  File /r "dist\NanningAQ\*"
  ; 样例输入文件（也可随主程序 assets 一起安装）
  SetOutPath "$INSTDIR\assets"
  File "assets\样例_批量输入.csv"

  WriteRegStr HKLM "Software\${APP_SHORT}" "InstallDir" "$INSTDIR"
  WriteRegStr HKLM "Software\${APP_SHORT}" "Version" "${APP_VERSION}"
  WriteRegStr HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_SHORT}" "DisplayName" "${APP_NAME}"
  WriteRegStr HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_SHORT}" "DisplayVersion" "${APP_VERSION}"
  WriteRegStr HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_SHORT}" "DisplayIcon" "$INSTDIR\${APP_EXE}"
  WriteRegStr HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_SHORT}" "UninstallString" "$INSTDIR\uninstall.exe"

  CreateDirectory "$SMPROGRAMS\${APP_NAME}"
  CreateShortcut "$SMPROGRAMS\${APP_NAME}\${APP_NAME}.lnk" "$INSTDIR\${APP_EXE}"
  WriteUninstaller "$INSTDIR\uninstall.exe"
SectionEnd

Section /o "创建桌面快捷方式" SEC_DESKTOP
  CreateShortcut "$DESKTOP\${APP_NAME}.lnk" "$INSTDIR\${APP_EXE}"
SectionEnd

!insertmacro MUI_FUNCTION_DESCRIPTION_BEGIN
  !insertmacro MUI_DESCRIPTION_TEXT ${SEC_MAIN} $(DESC_Main)
  !insertmacro MUI_DESCRIPTION_TEXT ${SEC_DESKTOP} $(DESC_Desktop)
!insertmacro MUI_FUNCTION_DESCRIPTION_END

Section "Uninstall"
  Delete "$DESKTOP\${APP_NAME}.lnk"
  Delete "$SMPROGRAMS\${APP_NAME}\${APP_NAME}.lnk"
  RMDir "$SMPROGRAMS\${APP_NAME}"
  Delete "$INSTDIR\uninstall.exe"
  RMDir /r "$INSTDIR"
  DeleteRegKey HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_SHORT}"
  DeleteRegKey HKLM "Software\${APP_SHORT}"
SectionEnd
