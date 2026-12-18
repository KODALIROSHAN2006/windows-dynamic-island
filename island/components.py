from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetricsF,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)

from . import art
from . import theme as t
from .strings import LABELS as S

if TYPE_CHECKING:
    from .window import Island


@dataclass(frozen=True)
class Target:
    key: str
    rect: QRectF
    slider: bool = False


class Surface:
    def __init__(self, u: Island, p: QPainter, w: int, h: int) -> None:
        self.u, self.p, self.w, self.h = u, p, w, h
        self.hits: list[Target] = []

    def box(
        self, x: float, y: float, w: float, h: float, color: str = "", r: float = 12
    ) -> None:
        if w <= 0 or h <= 0:
            return
        self.p.setBrush(QColor(color or t.FILL))
        self.p.setPen(Qt.PenStyle.NoPen)
        self.p.drawRoundedRect(QRectF(x, y, w, h), r, r)

    def image(self, x: float, y: float, w: float, h: float, pic: QPixmap) -> None:
        if pic.isNull():
            return
        rect = QRectF(x, y, w, h)
        path = QPainterPath()
        path.addRoundedRect(rect, 12, 12)
        self.p.save()
        self.p.setClipPath(path)
        side = min(pic.width(), pic.height())
        self.p.drawPixmap(
            rect,
            pic,
            QRectF((pic.width() - side) / 2, (pic.height() - side) / 2, side, side),
        )
        self.p.restore()

    def glyph(
        self,
        name: str,
        x: float,
        y: float,
        size: float = 20,
        color: str = "",
        weather: bool = False,
    ) -> None:
        art.icon(name, color or t.WHITE, weather).render(
            self.p, QRectF(x - size / 2, y - size / 2, size, size)
        )

    def font(self, size: int, bold: bool = True) -> QFont:
        f = QFont()
        f.setFamilies(t.FONTS)
        f.setPixelSize(size)
        f.setWeight(QFont.Weight.DemiBold if bold else QFont.Weight.Normal)
        if size > 25:
            f.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, -0.7)
        return f

    def text(
        self,
        label: str,
        x: float,
        y: float,
        w: float,
        h: float,
        size: int = 14,
        color: str = "",
        align: str = "center",
        bold: bool = True,
        fit: bool = False,
    ) -> None:
        font = self.font(size, bold)
        while fit and size > 10 and QFontMetricsF(font).horizontalAdvance(label) > w:
            size -= 1
            font = self.font(size, bold)
        ink = QFontMetricsF(font).elidedText(label, Qt.TextElideMode.ElideRight, w)
        self.p.setFont(font)
        self.p.setPen(QColor(color or t.WHITE))
        pos = {
            "left": Qt.AlignmentFlag.AlignLeft,
            "center": Qt.AlignmentFlag.AlignHCenter,
            "right": Qt.AlignmentFlag.AlignRight,
        }
        self.p.drawText(
            QRectF(x, y, w, h), pos[align] | Qt.AlignmentFlag.AlignVCenter, ink
        )

    def hit(
        self, key: str, x: float, y: float, w: float, h: float, slider: bool = False
    ) -> bool:
        rect = QRectF(x, y, w, h)
        active = rect.contains(self.u.pointer) or self.u.focus == len(self.hits)
        self.hits.append(Target(key, rect, slider))
        return active

    def finish(self) -> None:
        self.u.hits = self.hits
        if 0 <= self.u.focus < len(self.hits):
            rect = self.hits[self.u.focus].rect.adjusted(-3, -3, 3, 3)
            self.p.setPen(QPen(QColor(t.BLUE), 2))
            self.p.setBrush(Qt.BrushStyle.NoBrush)
            self.p.drawRoundedRect(rect, 12, 12)

    def button(
        self,
        key: str,
        x: float,
        y: float,
        w: float,
        h: float,
        label: str = "",
        icon: str = "",
        color: str = t.BLUE,
    ) -> None:
        active = self.hit(key, x, y, w, h)
        self.box(
            x,
            y,
            w,
            h,
            t.PRESS if active or self.u.pressed == key else t.FILL,
            min(12, h / 2),
        )
        if icon:
            self.glyph(icon, x + w / 2, y + h / 2, min(20, h - 4), color=color)
        else:
            self.text(label or S[key], x + 4, y, w - 8, h, 13, color, fit=True)

    def heading(self, label: str) -> None:
        BackButton(self)
        self.text(label, 52, 8, self.w - 104, 32, 16)


class BackButton:
    def __init__(self, c: Surface) -> None:
        active = c.hit("Back", 10, 8, 32, 32)
        c.box(10, 8, 32, 32, t.PRESS if active else t.FILL, 16)
        c.glyph("chevron-left", 26, 24)


class Toggle:
    def __init__(self, c: Surface, x: int, y: int, on: bool) -> None:
        c.box(x, y, 51, 31, t.ON if on else t.PRESS, 16)
        offset = c.u.toggle_value
        c.box(x + 2 + 20 * offset, y + 3, 27, 27, t.SHADE, 14)
        c.box(x + 2 + 20 * offset, y + 2, 27, 27, t.KNOB, 14)


class MenuRow:
    def __init__(
        self,
        c: Surface,
        key: str,
        index: int,
        label: str,
        glyph: str = "",
        value: str = "",
        chosen: bool = False,
    ) -> None:
        y = 46 + index * 46
        active = c.hit(key, t.INSET, y, c.w - 2 * t.INSET, 44)
        if active or chosen:
            c.box(8, y, c.w - 16, 44, t.PRESS if c.u.pressed == key else t.FILL)
        danger = key == "Quit"
        ink = t.DANGER if danger else t.WHITE
        if glyph:
            c.box(20, y + 6, 32, 32, t.PRESS if active else t.FILL, 10)
            c.glyph(glyph, 36, y + 22, color=ink if active or danger else t.SECOND)
        start = 64 if glyph else 20
        offset = (
            0
            if not value
            else min(c.w / 2, QFontMetricsF(c.font(13)).horizontalAdvance(value) + 6)
        )
        c.text(
            label, start, y, c.w - start - offset - 48, 44, 15, ink, "left", fit=True
        )
        if key == "dnd":
            Toggle(c, c.w - 72, y + 6, c.u.cfg.dnd)
        elif chosen:
            c.glyph("check", c.w - 30, y + 22, color=t.BLUE)
        elif not danger and not key.startswith("choose:"):
            if key == "Shelf" and value:
                c.text(value, c.w - 43, y, 26, 44, 14, t.SECOND)
            else:
                if value:
                    c.text(
                        value, c.w - 44 - offset, y, offset, 44, 13, t.SECOND, "right"
                    )
                c.glyph("chevron-right", c.w - 30, y + 22, 16, t.TERTIARY)


class Slider:
    def __init__(
        self, c: Surface, key: str, x: float, y: float, w: float, fraction: float
    ) -> None:
        active = c.hit(key, x, y - 13, w, 26, True)
        c.box(x, y - 2, w, 4, t.TERTIARY, 2)
        length = w * min(1, max(0, fraction))
        c.box(x, y - 2, length, 4, t.BLUE, 2)
        r = 8 if active else 7
        c.box(x + length - r, y - r + 1, r * 2, r * 2, t.SHADE, r)
        c.box(x + length - r, y - r, r * 2, r * 2, t.KNOB, r)


class Picker:
    def __init__(
        self, c: Surface, title: str, values: tuple[str, ...], selected: str
    ) -> None:
        c.heading(title)
        for i, name in enumerate(values):
            MenuRow(c, f"choose:{i}", i, name, chosen=selected == name)
