"""Build a single Windows executable using this interpreter's installed packages."""

from pathlib import Path
from importlib.metadata import distributions
import subprocess
import sys
import tempfile

import geonamescache

root = Path(__file__).resolve().parent
data = Path(geonamescache.__file__).resolve().parent / "data"
args = [
    sys.executable,
    "-m",
    "PyInstaller",
    "--noconfirm",
    "--clean",
    "--onefile",
    "--windowed",
    "--name",
    "DynamicIslandPython",
    "--collect-submodules",
    "winrt",
    "--collect-binaries",
    "winrt",
    "--collect-all",
    "pyaudiowpatch",
    "--collect-submodules",
    "comtypes",
    "--hidden-import",
    "zxingcpp",
    "--exclude-module",
    "PySide6.QtNetwork",
    "--exclude-module",
    "PySide6.QtQml",
    "--add-data",
    f"{data / 'cities15000.json'};geonamescache/data",
    "--add-data",
    f"{data / 'countries.json'};geonamescache/data",
    "--add-data",
    f"{root / 'CREDITS.md'};.",
    "--add-data",
    f"{root / 'LICENSE'};.",
    "--add-data",
    f"{root / 'COPYING-GPL-3.0.txt'};.",
    "main.py",
]
if __name__ == "__main__":
    for dist in distributions():
        for entry in dist.files or ():
            if ".dist-info/" in str(entry) and (
                "/licenses/" in str(entry)
                or entry.name.upper().startswith(("LICENSE", "COPYING", "NOTICE"))
            ):
                path = dist.locate_file(entry)
                if path.is_file():
                    args[-1:-1] = ["--add-data", f"{path};notices/{entry.parent}"]
    with tempfile.TemporaryDirectory(prefix="dynamic-island-build-") as work:
        args[-1:-1] = ["--workpath", work]
        sys.exit(subprocess.call(args, cwd=root))
