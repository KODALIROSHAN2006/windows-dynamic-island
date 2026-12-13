from PySide6.QtCore import QRect, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QWidget

from . import theme


def decode(image):
    import numpy as np

    try:
        import zxingcpp
    except (ImportError, OSError) as exc:
        raise ImportError("QR decoder missing") from exc

    if image.isNull():
        raise ValueError("Screen capture returned an empty image")
    for retry in (False, True):
        fmt = image.Format.Format_Grayscale8 if retry else image.Format.Format_RGB888
        im = image.convertToFormat(fmt)
        if retry:
            # Bound memory use on 4K and larger desktops.
            factor = max(1, min(2, 6400 / max(im.width(), im.height())))
            im = im.scaled(round(im.width() * factor), round(im.height() * factor))
        channels = 1 if retry else 3
        rows = np.frombuffer(im.constBits(), dtype=np.uint8).reshape(
            im.height(), im.bytesPerLine()
        )
        pixels = rows[:, : im.width() * channels]
        if not retry:
            pixels = pixels.reshape(im.height(), im.width(), channels)
        hits = zxingcpp.read_barcodes(pixels, formats=zxingcpp.BarcodeFormat.QRCode)
        if hits:
            return hits[0].text
    return ""


class Area(QWidget):
    finished = Signal(object)

    def __init__(self, screen):
        super().__init__(
            None, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
        )
        self.setScreen(screen)
        self.setGeometry(screen.geometry())
        self.pix = screen.grabWindow(0)
        if self.pix.isNull():
            raise RuntimeError("Screen capture failed on " + screen.name())
        self.start = self.end = None
        self.setCursor(Qt.CrossCursor)

    def paintEvent(self, _):
        p = QPainter(self)
        p.drawPixmap(self.rect(), self.pix)
        p.fillRect(self.rect(), theme.alpha(theme.BLACK, .51))
        if self.start is not None:
            r = QRect(self.start, self.end).normalized()
            p.save()
            p.setClipRect(r)
            p.drawPixmap(self.rect(), self.pix)
            p.restore()
            p.setPen(QPen(QColor(theme.WHITE), 2))
            p.drawRect(r)
        p.setPen(QColor(theme.WHITE))
        p.drawText(24, 38, "Drag around a QR code   ·   Esc to cancel")
        p.end()

    def mousePressEvent(self, event):
        if event.button() == Qt.RightButton:
            self.finished.emit(None)
        else:
            self.start = self.end = event.position().toPoint()

    def mouseMoveEvent(self, event):
        if self.start is not None:
            self.end = event.position().toPoint()
            self.update()

    def mouseReleaseEvent(self, event):
        if self.start is not None:
            r = (
                QRect(self.start, event.position().toPoint())
                .normalized()
                .intersected(self.rect())
            )
            d = self.pix.devicePixelRatio()
            src = QRect(
                round(r.x() * d),
                round(r.y() * d),
                round(r.width() * d),
                round(r.height() * d),
            )
            self.finished.emit(
                self.pix.copy(src).toImage()
                if r.width() > 2 and r.height() > 2
                else None
            )

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.finished.emit(None)
