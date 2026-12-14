"""Build the standalone Windows executable using the checked-in PyInstaller spec."""

import subprocess
import sys
import tempfile
from pathlib import Path

if __name__ == "__main__":
    root = Path(__file__).resolve().parent
    with tempfile.TemporaryDirectory(prefix="dynamic-island-build-") as work:
        subprocess.run(
            [
                sys.executable,
                "-m",
                "PyInstaller",
                "--noconfirm",
                "--clean",
                "--workpath",
                work,
                "DynamicIslandPython.spec",
            ],
            cwd=root,
            check=True,
        )
