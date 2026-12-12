"""Exercise real screen capture with generated QR cards on the attached displays."""

import sys
import tempfile
import time
from pathlib import Path
from unittest.mock import Mock, patch

import numpy as np
import zxingcpp
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from island.overlay import Island


def wait_for(predicate):
    end = time.monotonic() + 8
    while time.monotonic() < end:
        QApplication.processEvents()
        if predicate():
            return
        time.sleep(0.015)
    raise AssertionError("Timed out waiting for the QR capture")


def run():
    app = QApplication([])
    screens = app.screens()
    cards = []
    payload = "https://example.org/island-qr-test"
    code = zxingcpp.create_barcode(payload, zxingcpp.BarcodeFormat.QRCode)
    pixels = np.ascontiguousarray(zxingcpp.write_barcode_to_image(code, scale=6))
    h, w = pixels.shape
    image = QImage(
        pixels.data, w, h, pixels.strides[0], QImage.Format_Grayscale8
    ).copy()
    with tempfile.TemporaryDirectory() as tmp:
        island = Island(Path(tmp) / "settings.json", services=False)
        try:
            for screen in screens:
                card = QLabel(
                    None, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
                )
                card.setGeometry(screen.geometry())
                card.setStyleSheet("background:white")
                card.setAlignment(Qt.AlignCenter)
                card.show()
                cards.append(card)
            clipboard = Mock()
            # Inspect the actual decoded payload at the clipboard boundary without
            # replacing any existing user clipboard formats.
            with patch.object(QApplication, "clipboard", return_value=clipboard):
                for index, card in enumerate(cards):
                    card.setPixmap(QPixmap.fromImage(image))
                    for region in (False, True):
                        clipboard.reset_mock()
                        QTest.qWait(250)
                        island.scan(region)
                        if region:
                            wait_for(lambda: bool(island.areas))
                            area = island.areas[index]
                            center = area.rect().center()
                            offset = QPoint(w // 2 + 18, h // 2 + 18)
                            QTest.mousePress(area, Qt.LeftButton, pos=center - offset)
                            QTest.mouseMove(area, center + offset)
                            QTest.mouseRelease(area, Qt.LeftButton, pos=center + offset)
                        wait_for(lambda: clipboard.setText.called or island.transient == "Notice")
                        assert clipboard.setText.called, (index, region, island.message[:2])
                        clipboard.setText.assert_called_once_with(payload)
                        assert island.message[0] == "QR code copied"
                        assert callable(island.message[2])
                        print(
                            f"Display {index + 1}, scale {screens[index].devicePixelRatio():g}, "
                            f"{'region' if region else 'all screens'} capture passed."
                        )
                    card.clear()
                island.scan(True)
                wait_for(lambda: bool(island.areas))
                QTest.keyClick(island.areas[0], Qt.Key_Escape)
                assert not island.areas and not island.capture
                print("Escape dismissed the native selector.")
        finally:
            for card in cards:
                card.close()
            island.close()


if __name__ == "__main__":
    run()
