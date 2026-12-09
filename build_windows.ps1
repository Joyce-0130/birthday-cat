$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
if (-not (Test-Path -LiteralPath '.venv/Scripts/python.exe')) {
    python -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw 'Please install Python 3.12 first.' }
}
$catPython = Join-Path $PSScriptRoot '.venv/Scripts/python.exe'
& $catPython -m pip install -r requirements.txt pyinstaller
if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed.' }
$catAssets = (Join-Path $PSScriptRoot 'assets') + ';assets'
& $catPython -m PyInstaller --noconfirm --clean --windowed --onedir --name BirthdayCat --add-data $catAssets --distpath Windows --workpath build --specpath build main.py
if ($LASTEXITCODE -ne 0) { throw 'Build failed.' }
Write-Host 'Ready: Windows/BirthdayCat/BirthdayCat.exe'
