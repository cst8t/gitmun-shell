$ErrorActionPreference = 'Stop'
foreach ($location in 'Directory', 'Directory\Background', '*') {
    $root = "HKCU:\Software\Classes\$location\shell\Gitmun"
    if ((Test-Path -LiteralPath $root) -and (Get-Item -LiteralPath $root).GetValue('GitmunOwner') -eq 'Manual') {
        Remove-Item -LiteralPath $root -Recurse -Force
    }
}
$class = 'HKCU:\Software\Classes\CLSID\{47055FE4-2703-4523-ACB6-E12425571B22}'
if ((Test-Path -LiteralPath $class) -and (Get-Item -LiteralPath $class).GetValue('GitmunOwner') -eq 'Manual') {
    Remove-Item -LiteralPath $class -Recurse -Force
}
