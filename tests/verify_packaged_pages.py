"""Drive the actual Windows executable with a disposable profile and QR card."""

import ctypes
from ctypes import wintypes
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time

import numpy as np
import psutil
import zxingcpp
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel

from verify_executable import find_window


def main():
    app = QApplication([])
    user = ctypes.windll.user32
    cursor = wintypes.POINT()
    user.GetCursorPos(ctypes.byref(cursor))
    clipboard = app.clipboard()
    payload = "https://example.org/dynamic-island-qr-check"
    code = zxingcpp.create_barcode(payload, zxingcpp.BarcodeFormat.QRCode)
    pixels = np.ascontiguousarray(zxingcpp.write_barcode_to_image(code, scale=6))
    h, w = pixels.shape
    image = QImage(pixels.data, w, h, pixels.strides[0], QImage.Format_Grayscale8)
    card = QLabel(None, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
    card.setPixmap(QPixmap.fromImage(image))
    card.show()
    card.move(app.primaryScreen().availableGeometry().center())
    # Retain the existing native data object, including non-text clipboard formats.
    ole = ctypes.windll.ole32
    original = ctypes.c_void_p()
    if ole.OleGetClipboard(ctypes.byref(original)) < 0:
        raise RuntimeError("Cannot preserve the current clipboard")
    root = Path(__file__).resolve().parents[1]
    with tempfile.TemporaryDirectory() as tmp:
        prefs = Path(tmp) / "DynamicIslandPython" / "preferences.json"
        prefs.parent.mkdir()
        prefs.write_text(
            json.dumps(
                {"weather": True, "fullscreen": False, "scale": 100, "lyrics": False}
            )
        )
        with subprocess.Popen(
            [root / "dist/DynamicIslandPython.exe"],
            env=dict(os.environ, LOCALAPPDATA=tmp),
        ) as proc:
            parent = psutil.Process(proc.pid)
            hwnd = None
            try:
                for _ in range(300):
                    hwnd = find_window(parent)
                    if hwnd:
                        break
                    if proc.poll() is not None:
                        raise RuntimeError("Close the existing island before this test")
                    QTest.qWait(100)
                assert hwnd, "Packaged island did not appear"
                handle = wintypes.HWND(hwnd)
                ratio = user.GetDpiForWindow(handle) / 96

                def click(x, y, right=False):
                    xy = round(x * ratio) | (round(y * ratio) << 16)
                    point = wintypes.POINT(round(x * ratio), round(y * ratio))
                    user.ClientToScreen(handle, ctypes.byref(point))
                    user.SetCursorPos(point.x, point.y)
                    QTest.qWait(80)
                    down, up, button = (0x204, 0x205, 2) if right else (0x201, 0x202, 1)
                    user.SendMessageW(handle, down, button, xy)
                    user.SendMessageW(handle, up, 0, xy)
                    # When switching to a shorter page, follow it before its
                    # normal pointer-leave timeout closes the panel.
                    inside = wintypes.POINT(round(65 * ratio), round(16 * ratio))
                    user.ClientToScreen(handle, ctypes.byref(inside))
                    user.SetCursorPos(inside.x, inside.y)
                    QTest.qWait(850)

                def height(expected):
                    rect = wintypes.RECT()
                    user.GetClientRect(handle, ctypes.byref(rect))
                    actual = rect.bottom / ratio
                    assert abs(actual - expected) <= 4, (actual, expected)

                QTest.qWait(1200)
                click(45, 15, right=True)
                height(340)
                click(100, 224)
                height(374)
                click(90, 50)
                assert json.loads(prefs.read_text())["lyrics"]
                click(33, 16)
                height(340)
                click(100, 264)
                height(382)
                click(278, 358)
                assert json.loads(prefs.read_text())["accent"] == "Violet"
                click(33, 16)
                click(100, 184)
                height(104)
                card.raise_()
                QTest.qWait(150)
                click(100, 48)
                deadline = time.monotonic() + 10
                while clipboard.text() != payload and time.monotonic() < deadline:
                    QTest.qWait(100)
                assert clipboard.text() == payload, (
                    "Packaged QR scan did not copy the card"
                )
                print(
                    f"Menu, Settings, Appearance, QR capture and decode passed at {ratio:.0%} DPI."
                )
            finally:
                user.SetCursorPos(cursor.x, cursor.y)
                if hwnd:
                    user.PostMessageW(wintypes.HWND(hwnd), 16, 0, 0)
                if clipboard.text() == payload:
                    ole.OleSetClipboard(original)
                    ole.OleFlushClipboard()
                if not hwnd and proc.poll() is None:
                    proc.terminate()
                proc.wait(timeout=20)
                card.close()


if __name__ == "__main__":
    main()
