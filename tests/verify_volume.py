"""Verify the packaged island against the real default Windows playback device."""

import ctypes
import json
import os
import subprocess
import tempfile
import time
from ctypes import wintypes
from pathlib import Path

import psutil
from pycaw.pycaw import AudioUtilities
from verify_executable import find_window


def wait_for(check, timeout=5):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        result = check()
        if result:
            return result
        time.sleep(0.04)
    raise AssertionError(f"Timed out waiting for {check}")


def verify():
    user = ctypes.windll.user32
    user.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    device = AudioUtilities.GetSpeakers()
    endpoint = device.EndpointVolume
    level = endpoint.GetMasterVolumeLevelScalar()
    muted = endpoint.GetMute()
    exe = Path(__file__).resolve().parents[1] / "dist" / "DynamicIslandPython.exe"
    with tempfile.TemporaryDirectory() as tmp:
        profile = Path(tmp) / "DynamicIslandPython"
        profile.mkdir()
        (profile / "preferences.json").write_text(
            json.dumps({"weather": False, "fullscreen": False, "lyrics": False,
                        "save_text": False, "dnd": False})
        )
        (profile / "shelf.json").write_text(
            json.dumps({"version": 1, "mtime_ns": time.time_ns(), "items": []})
        )
        with subprocess.Popen([exe], env=dict(os.environ, LOCALAPPDATA=tmp)) as app:
            parent = psutil.Process(app.pid)
            hwnd = None
            try:
                hwnd = wintypes.HWND(wait_for(lambda: find_window(parent), 30))
                scale = user.GetDpiForWindow(hwnd) / 96
                time.sleep(1.5)
                bounds = wintypes.RECT()
                user.GetClientRect(hwnd, ctypes.byref(bounds))
                point = wintypes.POINT(bounds.right * 3 // 4, bounds.bottom // 2)
                user.ClientToScreen(hwnd, ctypes.byref(point))
                delta = 120 if level < 0.04 else -120
                user.SendMessageW(hwnd, 0x20A, -delta << 16, point.x | (point.y << 16))
                target = level + delta / 6000
                # Core Audio publishes level and mute through separate COM calls.
                wait_for(lambda: abs(endpoint.GetMasterVolumeLevelScalar() - target) < 0.01
                         and not endpoint.GetMute())

                def click_speaker():
                    time.sleep(0.45)
                    pos = round(23 * scale) | (round(17 * scale) << 16)
                    user.SendMessageW(hwnd, 0x201, 1, pos)
                    user.SendMessageW(hwnd, 0x202, 0, pos)

                click_speaker()
                wait_for(endpoint.GetMute)
                click_speaker()
                wait_for(lambda: not endpoint.GetMute())
                assert abs(endpoint.GetMasterVolumeLevelScalar() - target) < 0.01
                user.SendMessageW(hwnd, 0x0100, 0x25 if delta < 0 else 0x27, 1)
                user.SendMessageW(hwnd, 0x0101, 0x25 if delta < 0 else 0x27, 1)
                wait_for(lambda: abs(endpoint.GetMasterVolumeLevelScalar() - (target + delta / 6000)) < 0.01)
                time.sleep(2.5)
                endpoint.SetMute(1, None)
                rect = wintypes.RECT()

                def volume_visible():
                    user.GetClientRect(hwnd, ctypes.byref(rect))
                    return abs(rect.right / scale - 250) < 5

                wait_for(volume_visible)
                print("Wheel, mute, unmute and external mute feedback passed.")
            finally:
                endpoint.SetMasterVolumeLevelScalar(level, None)
                endpoint.SetMute(muted, None)
                if hwnd:
                    user.PostMessageW(hwnd, 16, 0, 0)
                elif app.poll() is None:
                    app.terminate()
                app.wait(timeout=20)


if __name__ == "__main__":
    verify()
