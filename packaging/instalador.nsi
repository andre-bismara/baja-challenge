; BAJA CHALLENGE - EXE installer (NSIS)
Unicode true
!include "MUI2.nsh"
Name "BAJA CHALLENGE"
OutFile "${OUT}/BajaChallenge-1.4.1-Setup.exe"
InstallDir "$PROGRAMFILES64\BAJA CHALLENGE"
RequestExecutionLevel admin
SetCompressor /SOLID lzma
!define MUI_ICON "${STAGE}/icone.ico"
!define UNKEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\BajaChallenge"
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!define MUI_FINISHPAGE_RUN "$INSTDIR\BajaChallenge.exe"
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "PortugueseBR"
Section
  SetRegView 64
  SetShellVarContext all
  SetOutPath "$INSTDIR"
  ; upgrade over an older version: drop its game files first so nothing stale is left behind
  RMDir /r "$INSTDIR\runtime"
  RMDir /r "$INSTDIR\app"
  File /r "${STAGE}/*"
  WriteUninstaller "$INSTDIR\Desinstalar.exe"
  CreateShortcut "$SMPROGRAMS\BAJA CHALLENGE.lnk" "$INSTDIR\BajaChallenge.exe"
  CreateShortcut "$DESKTOP\BAJA CHALLENGE.lnk" "$INSTDIR\BajaChallenge.exe"
  WriteRegStr HKLM "${UNKEY}" "DisplayName" "BAJA CHALLENGE"
  WriteRegStr HKLM "${UNKEY}" "DisplayVersion" "1.4.1"
  WriteRegStr HKLM "${UNKEY}" "DisplayIcon" "$INSTDIR\BajaChallenge.exe"
  WriteRegStr HKLM "${UNKEY}" "UninstallString" '"$INSTDIR\Desinstalar.exe"'
SectionEnd
Section "Uninstall"
  SetRegView 64
  SetShellVarContext all
  ; remove only what the installer created
  RMDir /r "$INSTDIR\runtime"
  RMDir /r "$INSTDIR\app"
  Delete "$INSTDIR\BajaChallenge.exe"
  Delete "$INSTDIR\icone.ico"
  Delete "$INSTDIR\LEIAME.txt"
  Delete "$INSTDIR\LICENSE"
  Delete "$INSTDIR\Desinstalar.exe"
  RMDir "$INSTDIR"
  Delete "$SMPROGRAMS\BAJA CHALLENGE.lnk"
  Delete "$DESKTOP\BAJA CHALLENGE.lnk"
  DeleteRegKey HKLM "${UNKEY}"
SectionEnd
