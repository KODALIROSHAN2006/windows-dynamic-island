"""Launch the actual EXE with a temporary profile and close its own window."""

import ctypes
from ctypes import wintypes
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time

import psutil


def find_window(parent):
    owned = {parent.pid, *(child.pid for child in parent.children(recursive=True))}
    windows = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def visit(hwnd, _):
        pid = wintypes.DWORD()
        ctypes.windll.user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value in owned:
            title = ctypes.create_unicode_buffer(80)
            ctypes.windll.user32.GetWindowTextW(hwnd, title, len(title))
            if title.value == "Dynamic Island" and ctypes.windll.user32.IsWindowVisible(
                hwnd
            ):
                windows.append(hwnd)
        return True

    ctypes.windll.user32.EnumWindows(visit, 0)
    return windows[0] if windows else None


if __name__ == "__main__":
    exe = Path(__file__).resolve().parents[1] / "dist" / "DynamicIslandPython.exe"
    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp) / "DynamicIslandPython"
        folder.mkdir()
        (folder / "preferences.json").write_text(
            json.dumps({"weather": False, "lyrics": False, "fullscreen": False})
        )
        env = dict(os.environ, LOCALAPPDATA=temp)
        with subprocess.Popen([str(exe), "--timer", "90"], env=env) as proc:
            parent = psutil.Process(proc.pid)
            hwnd = None
            try:
                for _ in range(300):
                    if proc.poll() is not None:
                        raise RuntimeError(
                            "Test instance exited before showing an island. Check for an existing normal instance."
                        )
                    hwnd = find_window(parent)
                    if hwnd:
                        break
                    time.sleep(0.1)
                if not hwnd:
                    raise TimeoutError("No visible island window")
                time.sleep(1.5)
                rect = wintypes.RECT()
                ctypes.windll.user32.GetWindowRect(
                    wintypes.HWND(hwnd), ctypes.byref(rect)
                )
                print(
                    "Visible packaged island, physical pixels:",
                    rect.right - rect.left,
                    rect.bottom - rect.top,
                )
                ctypes.windll.user32.PostMessageW(wintypes.HWND(hwnd), 0x0010, 0, 0)
                if proc.wait(timeout=20) != 0:
                    raise RuntimeError("Packaged app failed during exit")
                print("Normal application launch and window close passed.")
            finally:
                if proc.poll() is None:
                    for child in parent.children(recursive=True):
                        child.terminate()
                    proc.terminate()
