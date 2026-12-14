from importlib.metadata import distributions
from pathlib import Path

import geonamescache
from PyInstaller.utils.hooks import collect_all, collect_dynamic_libs, collect_submodules

root = Path(SPECPATH)
city_data = Path(geonamescache.__file__).parent / "data"
datas = [(str(city_data / name), "geonamescache/data") for name in ("cities15000.json", "countries.json")]
datas += [(str(root / name), ".") for name in ("CREDITS.md", "LICENSE", "COPYING-GPL-3.0.txt")]
datas += [(str(root / 'island/icons.json'),'island'),(str(root / 'assets/island.ico'),'assets'),(str(root/'LUCIDE-LICENSE.txt'),'.')]
datas.append((str(root / 'assets/Earbuds.png'), 'assets'))
pins = (root / 'constraints-win64.txt').read_text().splitlines()
packages = {line.split('==')[0].lower().replace('_', '-') for line in pins}
for dist in distributions():
    if dist.metadata['Name'].lower().replace('_', '-') not in packages:
        continue
    for entry in dist.files or ():
        if ".dist-info/" in str(entry) and (
            "/licenses/" in str(entry) or entry.name.upper().startswith(("LICENSE", "COPYING", "NOTICE"))
        ):
            path = dist.locate_file(entry)
            if path.is_file():
                datas.append((str(path), f"notices/{entry.parent}"))

binaries = []
hiddenimports = ['zxingcpp']
binaries += collect_dynamic_libs('winrt')
hiddenimports += collect_submodules('winrt')
hiddenimports += collect_submodules('comtypes')
tmp_ret = collect_all('pyaudiowpatch')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]


a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['timer_dev','PySide6.QtNetwork', 'PySide6.QtQml'],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='DynamicIslandPython',
    icon=str(root / 'assets/island.ico'),
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
