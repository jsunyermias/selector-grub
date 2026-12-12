#requires -Version 5.1

$ErrorActionPreference = 'Stop'
$profileFolder = Join-Path $env:LOCALAPPDATA 'SelectorGRUB'
$programs = [Environment]::GetFolderPath([Environment+SpecialFolder]::Programs)
$destination = Join-Path $profileFolder 'WPF'
New-Item -ItemType Directory -Path $destination -Force | Out-Null
foreach ($name in 'selector.ps1', 'editor.ps1', 'modelo.ps1', 'ventana.xaml', 'iconos') {
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot $name) -Destination $destination -Recurse -Force
}
$target = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
$scriptPath = Join-Path $destination 'selector.ps1'
$parameters = '-NoLogo -NoProfile -STA -WindowStyle Hidden -ExecutionPolicy RemoteSigned -File "' + $scriptPath + '"'
$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut((Join-Path $programs 'Elegir opción de arranque.lnk'))
$shortcut.TargetPath = $target
$shortcut.WorkingDirectory = $destination
$shortcut.Arguments = $parameters
$shortcut.Save()
Write-Host 'Instalado en el menú Inicio como «Elegir opción de arranque».'
