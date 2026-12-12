param([string]$Compiler = "ISCC.exe")
$ErrorActionPreference = "Stop"
Push-Location $PSScriptRoot
try {
    $python = ".\.venv\Scripts\python.exe"
    $version = & $python -c "from island import __version__; print(__version__)"
    if ($LASTEXITCODE) { throw "Version lookup failed" }
    & $python build.py
    if ($LASTEXITCODE) { throw "PyInstaller failed" }
    & $Compiler "/DAppVersion=$version" installer.iss
    if ($LASTEXITCODE) { throw "Installer compilation failed" }
    $portable = "dist\DynamicIslandPython-$version-windows-x64-portable.zip"
    Compress-Archive -LiteralPath dist\DynamicIslandPython.exe,LICENSE,COPYING-GPL-3.0.txt,CREDITS.md,README.md,PARITY.md,CHANGELOG.md,CONTRIBUTING.md,player-preview.png,docs -DestinationPath $portable -Force
    Get-FileHash -LiteralPath dist\DynamicIslandPython.exe,"dist\DynamicIslandPython-$version-windows-x64-setup.exe",$portable |
        ForEach-Object { $_.Hash.ToLowerInvariant() + "  " + [IO.Path]::GetFileName($_.Path) } |
        Set-Content -Encoding ascii dist\SHA256SUMS.txt
} finally { Pop-Location }
