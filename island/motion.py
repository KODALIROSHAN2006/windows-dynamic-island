"""Text motion shared by compact lyrics, player lines and the cursor overlay."""

import math
from PySide6.QtCore import Qt, QRectF, QPointF
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainter
from PySide6.QtWidgets import QWidget


def line(canvas, x, y, width, value, size, progress, current=True):
    u, p = canvas.ui, canvas.p
    font = QFont("Segoe UI")
    font.setPixelSize(size)
    font.setWeight(QFont.DemiBold if current else QFont.Normal)
    p.setFont(font)
    fm = QFontMetricsF(font)
    value = fm.elidedText(value, Qt.ElideRight, width)
    length = fm.horizontalAdvance(value)
    age = max(0, u.now - u.line_changed)
    baseline = y + (24 - fm.height()) / 2 + fm.ascent()
    pointer = u.pointer
    p.save()
    p.setClipRect(QRectF(x - 4, y - 4, width + 8, 32), Qt.IntersectClip)
    word = 0
    position = x
    for i, ch in enumerate(value):
        advance = fm.horizontalAdvance(ch)
        if ch.isspace():
            word += 1
        dx = dy = 0.0
        if u.pref.transition == "Wave":
            t = max(0, age - min(i, 32) * 0.008)
            dy = 8 * math.exp(-11 * t) * math.cos(t * 9)
        elif u.pref.transition == "Drum":
            t = max(0, age - min(word, 10) * 0.025)
            dy = 15 * math.exp(-13 * t) * math.cos(t * 10)
        alpha = min(1, 0.18 + age * 4) if u.pref.transition == "Smooth" else 1
        if u.pref.parting:
            offset = position + advance / 2 - pointer.x()
            dy_to_pointer = y + 12 - pointer.y()
            weight = math.exp(-((offset / 32) ** 2 + (dy_to_pointer / 18) ** 2))
            dx = weight * (6 if offset >= 0 else -6)
            dy += weight * (4 if dy_to_pointer >= 0 else -4)
        base = QColor(
            "#a9a9b0"
            if current and u.pref.effects
            else "#f8f8fa"
            if current
            else "#898990"
        )
        base.setAlphaF(alpha)
        p.setPen(base)
        point = QPointF(position + dx, baseline + dy)
        p.drawText(point, ch)
        fill = x + length * progress - position
        if current and u.pref.effects and fill > 0:
            p.save()
            p.setClipRect(
                QRectF(position + dx - 1, y - 3, min(advance + 2, fill + 1), 31),
                Qt.IntersectClip,
            )
            p.setPen(QColor(247, 247, 251, round(255 * alpha)))
            p.drawText(point, ch)
            p.restore()
        position += advance
    p.restore()


class CursorLyric(QWidget):
    def __init__(self):
        super().__init__(
            None,
            Qt.ToolTip
            | Qt.FramelessWindowHint
            | Qt.WindowTransparentForInput
            | Qt.WindowDoesNotAcceptFocus,
        )
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.words = []
        self.fraction = 0.0
        self.side = 1
        self.column = True
        self.original = ""

    def follow(self, text, progress, shape, point, bounds):
        self.original = text
        self.column = shape == "Column"
        self.fraction = progress
        self.words = []
        pending = ""
        for word in text.split():
            if len(word) <= 2 and not pending:
                pending = word + " "
            else:
                self.words.append(pending + word)
                pending = ""
        if pending:
            self.words.append(pending.strip())
        font = QFont("Segoe UI")
        font.setPixelSize(17)
        fm = QFontMetricsF(font)
        width = min(
            bounds.width() - 10,
            round(max((fm.horizontalAdvance(s) for s in self.words), default=0) + 20)
            if self.column
            else round(fm.horizontalAdvance(text) + 30),
        )
        self.resize(max(40, width), 74 if self.column else 42)
        self.side = 1 if point.x() + 24 + width <= bounds.right() else -1
        x = point.x() + 21 if self.side == 1 else point.x() - width - 21
        y = max(
            bounds.top(),
            min(point.y() - self.height() / 2, bounds.bottom() - self.height()),
        )
        blend = 0.30 if self.isVisible() and abs(self.x() - x) < 350 else 1
        self.move(
            round(self.x() + (x - self.x()) * blend),
            round(self.y() + (y - self.y()) * blend),
        )
        self.show()
        self.update()

    def paintEvent(self, _):
        if not self.words:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        idx = min(len(self.words) - 1, int(self.fraction * len(self.words)))
        if self.column:
            phase = self.fraction * len(self.words) - idx
            for n in range(max(0, idx - 1), min(len(self.words), idx + 3)):
                offset = n - idx
                font = QFont("Segoe UI")
                font.setPixelSize(17 if n == idx else 12)
                font.setBold(n == idx)
                p.setFont(font)
                r = QRectF(
                    3, 23 + offset * 20 - min(1, phase**4) * 12, self.width() - 6, 24
                )
                p.setPen(QColor(0, 0, 0, 190))
                p.drawText(r.translated(1, 1), Qt.AlignCenter, self.words[n])
                p.setPen(QColor(255, 255, 255, 255 if n == idx else 155))
                p.drawText(r, Qt.AlignCenter, self.words[n])
        else:
            x = 5.0
            for i, ch in enumerate(self.original):
                distance = i / max(1, len(self.original) - 1)
                near = 1 - distance if self.side == 1 else distance
                font = QFont("Segoe UI")
                font.setPixelSize(round(12 + 5 * near))
                p.setFont(font)
                y = 26 + math.sin(i * 0.20 + self.fraction * 7) * 2
                p.setPen(QColor(0, 0, 0, 190))
                p.drawText(QPointF(x + 1, y + 1), ch)
                p.setPen(QColor(255, 255, 255, 190 + round(65 * near)))
                p.drawText(QPointF(x, y), ch)
                x += QFontMetricsF(font).horizontalAdvance(ch)
        p.end()
