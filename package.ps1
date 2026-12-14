param([string]$Compiler = "ISCC.exe", [switch]$UseExistingBuild)
$ErrorActionPreference = "Stop"
Push-Location $PSScriptRoot
try {
    $python = ".\.venv\Scripts\python.exe"
    $version = & $python -c "from island import __version__; print(__version__)"
    if ($LASTEXITCODE) { throw "Version lookup failed" }
    if (-not $UseExistingBuild) {
        & $python build.py
        if ($LASTEXITCODE) { throw "PyInstaller failed" }
    }
    & $python -c "import subprocess; subprocess.run([r'dist\DynamicIslandPython.exe','--smoke-test'],check=True,timeout=120)"
    if ($LASTEXITCODE) { throw "Packaged application smoke test failed" }
    # Stage resources in a fresh directory so a failed compile leaves the previous installer intact.
    $stage = Join-Path $PSScriptRoot ("build\setup-" + [guid]::NewGuid().ToString("N"))
    New-Item -ItemType Directory -Path $stage -Force | Out-Null
    & $Compiler "/O$stage" "/DAppVersion=$version" installer.iss
    if ($LASTEXITCODE) { throw "Installer compilation failed" }
    $setup = "DynamicIslandPython-$version-windows-x64-setup.exe"
    Copy-Item -LiteralPath (Join-Path $stage $setup) -Destination (Join-Path "dist" $setup) -Force
    $portable = "dist\DynamicIslandPython-$version-windows-x64-portable.zip"
    # Include the public guide and previews without the historical source inventory.
    $bundle = Join-Path $stage "portable"
    $guides = Join-Path $bundle "docs"
    New-Item -ItemType Directory -Path $guides -Force | Out-Null
    Copy-Item -LiteralPath dist\DynamicIslandPython.exe,LICENSE,COPYING-GPL-3.0.txt,CREDITS.md,README.md,CHANGELOG.md,CONTRIBUTING.md,LUCIDE-LICENSE.txt,SECURITY.md -Destination $bundle
    Copy-Item -LiteralPath docs\GUIDE.md,docs\VERIFICATION.md,docs\ARCHITECTURE.md -Destination $guides
    Copy-Item -LiteralPath docs\images -Destination $guides -Recurse
    Compress-Archive -Path (Join-Path $bundle "*") -DestinationPath $portable -Force
    $sums = foreach ($file in @("dist\DynamicIslandPython.exe","dist\DynamicIslandPython-$version-windows-x64-setup.exe",$portable)) {
        $sha = [Security.Cryptography.SHA256]::Create()
        $stream = [IO.File]::OpenRead((Resolve-Path -LiteralPath $file).Path)
        try {
            $digest = [BitConverter]::ToString($sha.ComputeHash($stream)).Replace("-", "").ToLowerInvariant()
            "$digest  " + [IO.Path]::GetFileName($file)
        } finally {
            $stream.Dispose()
            $sha.Dispose()
        }
    }
    $sums | Set-Content -Encoding ascii dist\SHA256SUMS.txt
} finally { Pop-Location }
