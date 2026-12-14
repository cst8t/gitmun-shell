Var GitmunShell
Var GitmunShellCheckbox
Page custom GitmunShellPage GitmunShellLeave

Function GitmunShellPage
  ${If} $PassiveMode = 1
  ${OrIf} $UpdateMode = 1
    Abort
  ${EndIf}
  !insertmacro MUI_HEADER_TEXT "File Explorer" "Choose how to open Gitmun from folders."
  nsDialogs::Create 1018
  Pop $0
  ${NSD_CreateCheckbox} 0 12u 100% 24u "Add Gitmun to the File Explorer context menu (recommended)"
  Pop $GitmunShellCheckbox
  ${NSD_SetState} $GitmunShellCheckbox $GitmunShell
  nsDialogs::Show
FunctionEnd

Function GitmunShellLeave
  ${NSD_GetState} $GitmunShellCheckbox $GitmunShell
FunctionEnd
