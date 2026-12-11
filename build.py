"""Build the standalone Windows executable using the checked-in PyInstaller spec."""

from pathlib import Path
import subprocess
import sys
import tempfile


if __name__ == "__main__":
    root = Path(__file__).resolve().parent
    with tempfile.TemporaryDirectory(prefix="dynamic-island-build-") as work:
        subprocess.run(
            [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean",
             "--workpath", work, "DynamicIslandPython.spec"],
            cwd=root, check=True,
        )
