"""Verify the update installer and real packaged restart using a local release fixture."""

import ctypes
from contextlib import nullcontext
from ctypes import wintypes
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch

import psutil

from verify_executable import find_window

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from island import releases


def verify(root, stage, live=False):
    binary = Path(__file__).resolve().parents[1] / "dist" / releases.ASSET
    with binary.open("rb") as source:
        digest = hashlib.file_digest(source, "sha256").hexdigest()
    destination = root / releases.ASSET
    destination.write_bytes(b"Test predecessor")
    profile = root / "DynamicIslandPython"
    profile.mkdir()
    (profile / "preferences.json").write_text(
        json.dumps({"weather": False, "lyrics": False, "fullscreen": False})
    )
    asset = {
        "browser_download_url": "https://github.com/example/island/releases/download/v2.0.0/"
        + releases.ASSET,
        "size": binary.stat().st_size,
        "digest": "sha256:" + "0" * 64,
    }
    info = {"asset": asset, "repo": "example/island"}
    if live:
        # Simulate only the installed version. Discovery, download and the
        # replacement binary all use the real public release.
        with patch.object(releases, "__version__", "0.0.0"):
            info = releases.latest()
        asset = info["asset"]
        assert asset["digest"] == "sha256:" + digest
        asset["digest"] = "sha256:" + "0" * 64
    children = []
    original_popen = subprocess.Popen

    def launch(*args, **kwargs):
        child = original_popen(*args, **kwargs)
        children.append(child)
        return child

    progress = []
    with (
        patch.object(sys, "frozen", True, create=True),
        patch.object(sys, "executable", str(destination)),
        nullcontext() if live else patch.object(
            releases, "urlopen", side_effect=lambda *a, **k: binary.open("rb")
        ),
        patch.dict(os.environ, {"LOCALAPPDATA": str(root)}),
        patch.object(subprocess, "Popen", side_effect=launch),
    ):
        try:
            releases.install(info, progress.append)
        except ValueError as error:
            assert "verification" in str(error)
        else:
            raise AssertionError("Accepted a digest mismatch")
        assert not children and destination.read_bytes() == b"Test predecessor"
        asset["digest"] = "sha256:" + digest
        with patch.object(tempfile, "mkdtemp", return_value=str(stage)):
            releases.install(info, progress.append)
    assert progress[-1] == 100 and children[0].wait(timeout=40) == 0
    with destination.open("rb") as updated:
        assert hashlib.file_digest(updated, "sha256").hexdigest() == digest
    deadline = time.monotonic() + 20
    try:
        while time.monotonic() < deadline:
            for proc in psutil.process_iter(["pid", "exe"]):
                if proc.info["exe"] and Path(proc.info["exe"]) == destination:
                    hwnd = find_window(proc)
                    if hwnd:
                        ctypes.windll.user32.PostMessageW(
                            wintypes.HWND(hwnd), 0x0010, 0, 0
                        )
                        proc.wait(timeout=15)
                        print(
                            "Bad digest rejected. Verified executable replaced the test predecessor and reopened its island."
                        )
                        return
            time.sleep(0.15)
        raise AssertionError("Replacement executable did not show its island")
    finally:
        for proc in psutil.process_iter(["exe"]):
            if proc.info["exe"] and Path(proc.info["exe"]) == destination:
                try:
                    proc.terminate()
                    proc.wait(timeout=10)
                except psutil.NoSuchProcess:
                    pass


if __name__ == "__main__":
    with (
        tempfile.TemporaryDirectory(prefix="island-update-test-") as root,
        tempfile.TemporaryDirectory(prefix="DynamicIslandPython-release-") as stage,
    ):
        verify(Path(root), Path(stage), "--live" in sys.argv[1:])
