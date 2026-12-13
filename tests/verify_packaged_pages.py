"""Drive the actual Windows executable with a disposable profile and QR card."""

import ctypes
import json
import os
import subprocess
import tempfile
import time
from ctypes import wintypes
from pathlib import Path

import numpy as np
import psutil
import zxingcpp
from PySide6.QtCore import QMimeData, Qt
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
    # Materialize data before the QR copy invalidates the old OLE clipboard proxy.
    original = QMimeData()
    source = clipboard.mimeData()
    if source:
        for fmt in source.formats():
            original.setData(fmt, source.data(fmt))
        if source.hasImage():
            original.setImageData(source.imageData())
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

                def click(x, y, right=False, middle=False, hold=False):
                    xy = round(x * ratio) | (round(y * ratio) << 16)
                    point = wintypes.POINT(round(x * ratio), round(y * ratio))
                    user.ClientToScreen(handle, ctypes.byref(point))
                    user.SetCursorPos(point.x, point.y)
                    QTest.qWait(80)
                    down, up, button = (0x204, 0x205, 2) if right else (0x201, 0x202, 1)
                    if middle:
                        down, up, button = 0x207, 0x208, 16
                    user.SendMessageW(handle, down, button, xy)
                    if hold:
                        QTest.qWait(550)
                    user.SendMessageW(handle, up, 0, xy)
                    # The window recenters during expansion. Follow its new
                    # geometry before the 550 ms pointer-leave timer expires.
                    QTest.qWait(280)
                    rect = wintypes.RECT()
                    user.GetClientRect(handle, ctypes.byref(rect))
                    inside = wintypes.POINT(rect.right // 2, round(16 * ratio))
                    user.ClientToScreen(handle, ctypes.byref(inside))
                    user.SetCursorPos(inside.x, inside.y)
                    QTest.qWait(240)

                def height(expected):
                    rect = wintypes.RECT()
                    for _ in range(50):
                        user.GetClientRect(handle, ctypes.byref(rect))
                        actual = rect.bottom / ratio
                        if abs(actual - expected) <= 4:
                            return
                        QTest.qWait(20)
                    raise AssertionError((actual, expected))

                QTest.qWait(1200)
                click(45, 15, middle=True)
                height(132)
                click(45, 15, middle=True)
                click(45, 15, hold=True)
                height(132)
                click(45, 15, right=True)
                height(336)
                click(45, 15, right=True)
                click(45, 15, right=True)
                height(336)
                click(100, 252)
                height(232)
                click(90, 58)
                assert json.loads(prefs.read_text())["dnd"]
                click(100, 104)
                height(282)
                click(100, 134)
                assert json.loads(prefs.read_text())["bars"] == "Dots"
                click(33, 16)
                height(232)
                click(33, 16)
                height(336)
                click(100, 206)
                height(134)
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
                if clipboard.text() == payload:
                    clipboard.setMimeData(original)
                    QTest.qWait(100)
                    ctypes.windll.ole32.OleFlushClipboard()
                if hwnd:
                    user.PostMessageW(wintypes.HWND(hwnd), 16, 0, 0)
                if not hwnd and proc.poll() is None:
                    proc.terminate()
                proc.wait(timeout=20)
                card.close()


if __name__ == "__main__":
    main()
