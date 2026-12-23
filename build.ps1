# Builds dist\MultiClicker.exe. Requires: python -m pip install pyinstaller
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$exclude = 'ssl','_ssl','hashlib','_hashlib','lzma','_lzma','bz2','_bz2','decimal','_decimal','unicodedata','_socket','socket','email','xml','pyexpat','_zstd','multiprocessing','asyncio' | ForEach-Object { '--exclude-module'; $_ }
python -m PyInstaller --noconfirm --clean --onefile --noconsole --name MultiClicker @exclude --icon "$PSScriptRoot\icon.ico" --version-file "$PSScriptRoot\version_info.txt" --add-data "$PSScriptRoot\icon.ico;." --distpath dist --workpath build --specpath build MultiClicker.pyw
if ($LASTEXITCODE -ne 0) { throw 'Build failed' }
Get-FileHash dist\MultiClicker.exe -Algorithm SHA256 | Format-List Hash
