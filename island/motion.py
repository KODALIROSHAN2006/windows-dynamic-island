"""Text motion shared by compact lyrics and player lines."""

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFontMetricsF

from . import theme


def line(canvas, x, y, width, value, size, progress, current=True):
    u, p = canvas.ui, canvas.p
    font = theme.font(size, current)
    p.setFont(font)
    fm = QFontMetricsF(font)
    value = fm.elidedText(value, Qt.ElideRight, width)
    length = fm.horizontalAdvance(value)
    age = max(0, u.now - u.line_changed)
    baseline = y + (24 - fm.height()) / 2 + fm.ascent()
    p.save()
    p.setClipRect(QRectF(x - 4, y - 4, width + 8, 32), Qt.IntersectClip)
    word = 0
    position = x
    for i, ch in enumerate(value):
        advance = fm.horizontalAdvance(ch)
        if ch.isspace():
            word += 1
        dy = 0.0
        if u.menu_motion and u.pref.transition == "Wave":
            t = max(0, age - min(i, 32) * 0.008)
            dy = 8 * math.exp(-11 * t) * math.cos(t * 9)
        elif u.menu_motion and u.pref.transition == "Drum":
            t = max(0, age - min(word, 10) * 0.025)
            dy = 15 * math.exp(-13 * t) * math.cos(t * 10)
        alpha = min(1, 0.18 + age * 4) if u.pref.transition == "Smooth" else 1
        base = QColor(theme.DIM)
        base.setAlphaF(base.alphaF() * alpha)
        p.setPen(base)
        point = QPointF(position, baseline + dy)
        p.drawText(point, ch)
        fill = x + length * progress - position
        if current and fill > 0:
            p.save()
            p.setClipRect(
                QRectF(position - 1, y - 3, min(advance + 2, fill + 1), 31),
                Qt.IntersectClip,
            )
            p.setPen(theme.alpha(theme.WHITE, alpha))
            p.drawText(point, ch)
            p.restore()
        position += advance
    p.restore()
