Unicode true
RequestExecutionLevel user
!include "MUI2.nsh"
!include "FileFunc.nsh"
!include "LogicLib.nsh"
!include "x64.nsh"
!define KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\Sonaform"
Name "Sonaform"
OutFile "..\release\Sonaform-${VERSION}-windows-x64-setup.exe"
InstallDir "$LOCALAPPDATA\Programs\Sonaform"
BrandingText "Sonaform  /  Offline transcription"
SetCompressor zlib
VIProductVersion "${VERSION}.0"
VIAddVersionKey "ProductName" "Sonaform"
VIAddVersionKey "ProductVersion" "${VERSION}"
VIAddVersionKey "FileDescription" "Sonaform Setup"
VIAddVersionKey "FileVersion" "${VERSION}"
VIAddVersionKey "LegalCopyright" "Sonaform"
!define MUI_ICON "..\build\icons\Sonaform.ico"
!define MUI_UNICON "..\build\icons\Sonaform.ico"
!define MUI_ABORTWARNING
!define MUI_WELCOMEFINISHPAGE_BITMAP "..\build\icons\setup.bmp"
!define MUI_WELCOMEPAGE_TITLE "Set up Sonaform"
!define MUI_WELCOMEPAGE_TEXT "Turn interviews, lectures and videos into text you can search, edit and share.$\r$\n$\r$\nEverything you need for your first transcript is included. Your recordings stay on this PC, even when you’re online.$\r$\n$\r$\nClose Sonaform before updating."
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_INSTFILES
!define MUI_FINISHPAGE_RUN "$INSTDIR\Sonaform.exe"
!define MUI_FINISHPAGE_RUN_TEXT "Open Sonaform"
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"

Function .onInit
  ${IfNot} ${RunningX64}
    MessageBox MB_OK|MB_ICONSTOP "Sonaform requires 64-bit Windows."
    Abort
  ${EndIf}
FunctionEnd

Section "Sonaform"
  SetShellVarContext current
  SetOutPath "$INSTDIR"
  File /r "..\dist\Sonaform\*"
  ${GetParameters} $0
  ${GetOptions} $0 "/EXTRACTONLY" $1
  ${IfNot} ${Errors}
    Return
  ${EndIf}
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  CreateShortcut "$SMPROGRAMS\Sonaform.lnk" "$INSTDIR\Sonaform.exe"
  WriteRegStr HKCU "${KEY}" "DisplayName" "Sonaform"
  WriteRegStr HKCU "${KEY}" "DisplayVersion" "${VERSION}"
  WriteRegStr HKCU "${KEY}" "DisplayIcon" "$INSTDIR\Sonaform.exe"
  WriteRegStr HKCU "${KEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegDWORD HKCU "${KEY}" "NoModify" 1
  WriteRegDWORD HKCU "${KEY}" "NoRepair" 1
SectionEnd

Section "Uninstall"
  SetShellVarContext current
  !include "..\build\remove-files.nsh"
  Delete "$SMPROGRAMS\Sonaform.lnk"
  DeleteRegKey HKCU "${KEY}"
  Delete "$INSTDIR\Uninstall.exe"
  RMDir "$INSTDIR"
SectionEnd
