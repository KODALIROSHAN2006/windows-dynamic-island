"""A click-through shadow outside the island's input and drop rectangle."""

from PIL import Image, ImageFilter
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath
from PySide6.QtWidgets import QWidget

from . import theme, windows

MARGIN = 48  # Three blur sigmas plus the 8px vertical offset.


def render_shadow(path: QPainterPath, width: int, height: int, ratio: float) -> QImage:
    size = round(width * ratio), round(height * ratio)
    mask = QImage(*size, QImage.Format.Format_Alpha8)
    mask.fill(0)
    mask.setDevicePixelRatio(ratio)
    with QPainter(mask) as painter:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.translate(MARGIN, MARGIN + 8)
        painter.fillPath(path, theme.alpha(theme.BLACK, .45))
    alpha = Image.frombytes("L", size, bytes(mask.constBits()), "raw", "L", mask.bytesPerLine())
    # A CSS blur radius of 24px corresponds to a Gaussian sigma of 12px.
    pixels = alpha.filter(ImageFilter.GaussianBlur(12 * ratio)).tobytes()
    result = QImage(*size, QImage.Format.Format_ARGB32_Premultiplied)
    result.fill(QColor(theme.BLACK))
    result.setAlphaChannel(QImage(pixels, *size, size[0], QImage.Format.Format_Alpha8))
    result.setDevicePixelRatio(ratio)
    # Owned tool windows are above their owner. Keep all content unobscured.
    with QPainter(result) as painter:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationOut)
        painter.translate(MARGIN, MARGIN)
        painter.fillPath(path, QColor(theme.BLACK))
    return result


class Shadow(QWidget):
    def __init__(self, owner: QWidget):
        super().__init__(owner, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowTransparentForInput
                         | Qt.WindowType.WindowDoesNotAcceptFocus | Qt.WindowType.NoDropShadowWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.path = QPainterPath()
        self.image = QImage()

    def sync(self, owner: QWidget, path: QPainterPath) -> None:
        rect = owner.geometry().adjusted(-MARGIN, -MARGIN, MARGIN, MARGIN)
        if self.geometry() != rect:
            self.setGeometry(rect)
        if self.path != path:
            self.path = path
            self.image = QImage()
            self.update()

    def showEvent(self, event):
        windows.disable_frame(int(self.winId()))
        super().showEvent(event)

    def paintEvent(self, event):
        with QPainter(self) as painter:
            ratio = painter.deviceTransform().m11()
            if self.image.isNull() or self.image.devicePixelRatio() != ratio:
                self.image = render_shadow(self.path, self.width(), self.height(), ratio)
            painter.drawImage(0, 0, self.image)
