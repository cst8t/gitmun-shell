  ReadRegStr $GitmunShell SHCTX "${UNINSTKEY}" "GitmunShell"
  ${If} $GitmunShell == ""
    StrCpy $GitmunShell 1
  ${EndIf}
  ${GetOptions} $CMDLINE "/NoShellIntegration" $0
  ${IfNot} ${Errors}
    StrCpy $GitmunShell 0
  ${EndIf}
  ClearErrors
