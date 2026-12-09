$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
if (-not (Test-Path -LiteralPath '.venv/Scripts/python.exe')) {
    python -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw 'Please install Python 3.12 first.' }
}
$catPython = Join-Path $PSScriptRoot '.venv/Scripts/python.exe'
& $catPython -m pip install -r requirements.txt pyinstaller
if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed.' }
$catAtlas = (Join-Path $PSScriptRoot 'assets/atlas.png') + ';assets'
$catExpressions = (Join-Path $PSScriptRoot 'assets/expressions-v3.1.png') + ';assets'
$catIcon = Join-Path $PSScriptRoot 'assets/app.ico'
& $catPython -m PyInstaller --noconfirm --clean --windowed --onedir --name CatCompanion --icon $catIcon --add-data $catAtlas --add-data $catExpressions --distpath Windows --workpath build --specpath build main.py
if ($LASTEXITCODE -ne 0) { throw 'Build failed.' }
Write-Host 'Ready: Windows/CatCompanion/CatCompanion.exe'
