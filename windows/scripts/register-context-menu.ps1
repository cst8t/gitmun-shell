param([string]$GitmunExe = $env:GITMUN_EXE)
$ErrorActionPreference = 'Stop'
if (!$GitmunExe) { $GitmunExe = (Get-Command gitmun.exe -CommandType Application).Source }
$exe = Get-Item -LiteralPath $GitmunExe
if ($exe.PSIsContainer -or $exe.Extension -ne '.exe') { throw 'Expected a Gitmun executable.' }
$dll = Join-Path $exe.DirectoryName 'gitmun_explorer.dll'
if (!(Test-Path -LiteralPath $dll -PathType Leaf)) { throw 'Expected gitmun_explorer.dll beside the Gitmun executable.' }
$classId = '{47055FE4-2703-4523-ACB6-E12425571B22}'
$class = "HKCU:\Software\Classes\CLSID\$classId"
$locations = 'Directory', 'Directory\Background', '*'
foreach ($location in $locations) {
    $root = "HKCU:\Software\Classes\$location\shell\Gitmun"
    if ((Test-Path -LiteralPath $root) -and (Get-Item -LiteralPath $root).GetValue('GitmunOwner') -ne 'Manual') {
        throw "Another installation owns $root."
    }
}
if ((Test-Path -LiteralPath $class) -and (Get-Item -LiteralPath $class).GetValue('GitmunOwner') -ne 'Manual') {
    throw "Another installation owns $class."
}
foreach ($location in $locations) {
    $root = "HKCU:\Software\Classes\$location\shell\Gitmun"
    $key = [Microsoft.Win32.Registry]::CurrentUser.CreateSubKey("Software\Classes\$location\shell\Gitmun")
    $key.Dispose()
    Set-ItemProperty -LiteralPath $root -Name GitmunOwner -Value Manual
    Set-ItemProperty -LiteralPath $root -Name MUIVerb -Value Gitmun
    Set-ItemProperty -LiteralPath $root -Name Icon -Value ('"{0}",0' -f $exe.FullName)
    Set-ItemProperty -LiteralPath $root -Name ExplorerCommandHandler -Value $classId
}
$key = [Microsoft.Win32.Registry]::CurrentUser.CreateSubKey("Software\Classes\CLSID\$classId\InprocServer32")
$key.Dispose()
Set-ItemProperty -LiteralPath $class -Name GitmunOwner -Value Manual
Set-Item -LiteralPath "$class\InprocServer32" -Value $dll
Set-ItemProperty -LiteralPath "$class\InprocServer32" -Name ThreadingModel -Value Apartment
