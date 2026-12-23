$ErrorActionPreference = 'Stop'
$src = Join-Path $PSScriptRoot 'dist\MultiClicker.exe'
$dir = Join-Path $env:LOCALAPPDATA 'Programs\MultiClicker'
New-Item -ItemType Directory -Force $dir | Out-Null
Get-Process MultiClicker -ErrorAction SilentlyContinue | Stop-Process -Force -Confirm:$false
Start-Sleep -Milliseconds 800
Copy-Item $src (Join-Path $dir 'MultiClicker.exe') -Force
$exe = Join-Path $dir 'MultiClicker.exe'
$sh = New-Object -ComObject WScript.Shell
foreach ($folder in @([Environment]::GetFolderPath('Desktop'), [Environment]::GetFolderPath('Programs'))) {
    $l = $sh.CreateShortcut((Join-Path $folder 'MultiClicker.lnk'))
    $l.TargetPath = $exe
    $l.WorkingDirectory = $dir
    $l.IconLocation = "$exe,0"
    $l.Save()
    Write-Output ("shortcut: " + $l.FullName)
}
$dl = (New-Object -ComObject Shell.Application).NameSpace('shell:Downloads').Self.Path
Copy-Item $src (Join-Path $dl 'MultiClicker.exe') -Force
Write-Output "installed: $exe"
Write-Output "downloads: $(Join-Path $dl 'MultiClicker.exe')"
Start-Process $exe
Start-Sleep -Seconds 4
Write-Output "running: $((Get-Process MultiClicker -ErrorAction SilentlyContinue | Measure-Object).Count)"
Write-Output "DONE"
