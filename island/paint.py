"""Logical-pixel drawing primitives shared by all island views."""

import math
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainterPath, QPen

WHITE = "#f6f6f8"
DIM = "#b8b8c0"
AMBER = "#ffab21"
RED = "#ff554f"
GREEN = "#39cf71"
BLUE = "#64baff"


class Canvas:
    def __init__(self, ui, painter):
        self.ui = ui
        self.p = painter
        self.w, self.h = ui.content_size()

    def box(self, x, y, w, h, color, radius=0):
        self.p.setPen(Qt.NoPen)
        self.p.setBrush(QColor(color))
        self.p.drawRoundedRect(QRectF(x, y, w, h), radius, radius)

    def text(self, x, y, w, h, value, size=14, color=WHITE, bold=False, align="left"):
        font = QFont("Segoe UI Variable" if not bold else "Segoe UI Variable Display")
        font.setPixelSize(size)
        font.setWeight(QFont.DemiBold if bold else QFont.Normal)
        self.p.setFont(font)
        self.p.setPen(QColor(color))
        fm = QFontMetricsF(font)
        value = fm.elidedText(str(value), Qt.ElideRight, max(0, w))
        alignment = {
            "left": Qt.AlignLeft,
            "right": Qt.AlignRight,
            "center": Qt.AlignHCenter,
        }[align]
        self.p.drawText(
            QRectF(x, y, w, h), alignment | Qt.AlignVCenter | Qt.TextSingleLine, value
        )

    def hit(self, x, y, w, h, label, action):
        r = QRectF(x, y - self.ui.page_scroll, w, h)
        self.ui.hits.append((r, label, action))
        return r.contains(self.ui.pointer)

    def button(
        self,
        x,
        y,
        w,
        h,
        label,
        action,
        *,
        tip=None,
        color="#222225",
        ink=WHITE,
        size=14,
    ):
        hover = self.hit(x, y, w, h, tip or label, action)
        self.box(
            x, y, w, h, QColor(color).lighter(135) if hover else color, min(13, h / 2)
        )
        self.text(x + 3, y, w - 6, h, label, size, ink, True, "center")

    def header(self, label, back="Menu"):
        if back is None:
            self.text(24, 8, self.w - 48, 32, label, 18, WHITE, True)
            self.box(24, 41, self.w - 48, 1, "#232326")
            return
        if back:
            self.button(
                17, 3, 34, 27, "‹", lambda: self.ui.go(back), tip="Back", size=20
            )
        self.text(
            58 if back else 21,
            3,
            self.w - 78,
            27,
            label,
            15,
            WHITE,
            True,
        )

    def transport(self, x, action, label):
        u = self.ui
        y = self.h - 42
        over = self.hit(x, y, 48, 31, label, lambda: u.media_action(action))
        p = self.p
        p.save()
        p.translate(x + 24, y + 15.5)
        if over:
            dx = max(-5, min(5, (u.pointer.x() - x - 24) * 0.2))
            if u.pref.hover == "Magnet":
                p.translate(dx, 0)
            stretch = abs(dx) if u.pref.hover == "Flow" else 0
            self.box(-15 - stretch, -15, 30 + 2 * stretch, 30, "#28282b", 15)
            if u.held is not None:
                p.scale(0.9, 0.9)
        if action == "toggle" and u.media.get("playing"):
            self.box(-7, -8, 5, 16, WHITE, 1.4)
            self.box(2, -8, 5, 16, WHITE, 1.4)
        else:
            direction = -1 if action == "previous" else 1
            p.scale(direction, 1)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(WHITE))
            width = 12 if action == "toggle" else 9
            count = 1 if action == "toggle" else 2
            age = u.now - u.skip_at
            shifting = count == 2 and direction == u.skip_direction and 0 <= age < 0.24
            shift = width * (1 - (1 - age / 0.24) ** 3) if shifting else 0
            p.setClipRect(
                QRectF(-width * count / 2, -8, width * count, 16), Qt.IntersectClip
            )
            for index in range(-int(shifting), count):
                left = (index - count / 2) * width + shift
                triangle = QPainterPath(QPointF(left, -7.5))
                triangle.lineTo(left + width, 0)
                triangle.lineTo(left, 7.5)
                triangle.closeSubpath()
                p.drawPath(triangle)
        p.restore()

    def speaker(self, x, y, level, muted):
        p = self.p
        p.save()
        p.translate(x, y)
        body = QPainterPath()
        body.moveTo(0, -3)
        for a, b in [(4, -3), (9, -7), (9, 7), (4, 3), (0, 3)]:
            body.lineTo(a, b)
        body.closeSubpath()
        p.fillPath(body, QColor(WHITE))
        pen = QPen(QColor(WHITE), 1.6)
        pen.setCapStyle(Qt.RoundCap)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        if muted or not level:
            p.drawLine(2, -9, 16, 9)
        else:
            for n, limit in enumerate((0, 34, 67)):
                if level >= limit:
                    radius = 5 + n * 3
                    p.drawArc(
                        QRectF(7 - radius, -radius, radius * 2, radius * 2),
                        -45 * 16,
                        90 * 16,
                    )
        p.restore()

    def row(self, y, label, action, value="›", icon="", height=36, ink=WHITE):
        hover = self.hit(14, y, self.w - 28, height, label, action)
        if hover:
            self.box(
                14,
                y,
                self.w - 28,
                height,
                "#252529",
                height / 2 if self.ui.pref.hover == "Flow" else 12,
            )
        left = 54 if icon else 22
        if icon:
            self.row_icon(icon, y + height / 2)
        vw = (
            45
            if isinstance(value, bool)
            else max(24, min(160, len(str(value)) * 8 + 12))
        )
        self.text(left, y, self.w - left - vw - 18, height, label, 14, ink, True)
        if isinstance(value, bool):
            self.box(
                self.w - 52,
                y + (height - 18) / 2,
                33,
                18,
                GREEN if value else "#39393c",
                9,
            )
            self.box(
                self.w - (36 if value else 50), y + (height - 14) / 2, 14, 14, WHITE, 7
            )
        else:
            if value.endswith("›"):
                self.p.save()
                self.p.translate(self.w - 27, y + height / 2)
                self.p.setPen(QPen(QColor(DIM), 1.7, Qt.SolidLine, Qt.RoundCap))
                self.p.drawLine(-2, -4, 2, 0)
                self.p.drawLine(2, 0, -2, 4)
                self.p.restore()
                value = value[:-1].rstrip()
                self.text(
                    self.w - vw - 40, y, vw, height, value, 14, DIM, False, "right"
                )
            else:
                self.text(
                    self.w - vw - 23, y, vw, height, value, 14, DIM, False, "right"
                )

    def timer_icon(self, x, y, color, scale=1):
        p = self.p
        p.save()
        p.translate(x, y)
        p.scale(scale, scale)
        p.setPen(QPen(QColor(color), 1.7, Qt.SolidLine, Qt.RoundCap))
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(QRectF(-6.5, -5.5, 13, 13))
        p.drawLine(-2, -8, 2, -8)
        p.drawLine(0, -8, 0, -6)
        p.drawLine(5, -4, 6, -5)
        p.drawLine(0, 1, 3, -2)
        p.restore()

    def row_icon(self, icon, middle):
        if icon == "▱":
            p = self.p
            p.save()
            p.setPen(QPen(QColor(DIM), 1.5, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.setBrush(Qt.NoBrush)
            p.translate(31, middle)
            folder = QPainterPath(QPointF(-8, -6))
            for x, y in [(-2, -6), (0, -4), (8, -4), (8, 6), (-8, 6)]:
                folder.lineTo(x, y)
            folder.closeSubpath()
            p.drawPath(folder)
            p.drawLine(-8, -1, 8, -1)
            p.restore()
            return
        if icon == "⊞":
            for dx in (-7, 1):
                for dy in (-7, 1):
                    self.box(31 + dx, middle + dy, 6, 6, DIM)
            return
        if icon == "timer":
            self.timer_icon(31, middle, DIM)
            return
        # The Windows system icon font keeps navigation glyphs on a common baseline.
        glyph = {
            "☁": 0xE753,
            "⚙": 0xE713,
            "◐": 0xE790,
            "⏻": 0xE7E8,
            "♫": 0xE8D6,
            "◌": 0xEA3A,
            "◖": 0xE767,
            "⌁": 0xE701,
            "⛶": 0xE740,
            "↓": 0xE896,
            "▣": 0xE7F4,
        }.get(icon)
        if glyph:
            font = QFont("Segoe MDL2 Assets")
            font.setPixelSize(16)
            self.p.setFont(font)
            self.p.setPen(QColor(DIM))
            self.p.drawText(QRectF(21, middle - 10, 20, 20), Qt.AlignCenter, chr(glyph))
        else:
            for x, y in ((23, middle - 8), (32, middle - 8), (23, middle + 1)):
                self.p.setPen(QPen(QColor(DIM), 1.5))
                self.p.setBrush(Qt.NoBrush)
                self.p.drawRect(QRectF(x, y, 6, 6))
                self.box(x + 2, y + 2, 2, 2, DIM)
            for dx, dy in ((0, 0), (4, 0), (2, 2), (4, 4), (0, 5)):
                self.box(32 + dx, middle + 1 + dy, 2, 2, DIM)

    def ring(self, x, y, size, progress, color, thick=3):
        r = QRectF(x + thick / 2, y + thick / 2, size - thick, size - thick)
        self.p.setBrush(Qt.NoBrush)
        self.p.setPen(QPen(QColor("#392e20"), thick))
        self.p.drawEllipse(r)
        pen = QPen(QColor(color), thick)
        pen.setCapStyle(Qt.RoundCap)
        self.p.setPen(pen)
        self.p.drawArc(r, 90 * 16, -round(360 * 16 * max(0, min(1, progress))))

    def spectrum(self, x, y, w, h):
        bands = self.ui.bands
        for n, level in enumerate(bands):
            high = max(2, min(h, h * level * 2))
            xx = x + n * w / len(bands)
            if self.ui.pref.bars == "Dots":
                for i in range(max(1, round(high / 4))):
                    self.box(
                        xx, y + h / 2 - high / 2 + i * 4, w / 8, 2, self.ui.accent(), 1
                    )
            else:
                self.box(xx, y + (h - high) / 2, w / 8, high, self.ui.accent(), w / 16)

    def cover(self, x, y, size):
        path = QPainterPath()
        r = QRectF(x, y, size, size)
        path.addRoundedRect(r, size * 0.19, size * 0.19)
        self.p.save()
        self.p.setClipPath(path)
        if self.ui.art.isNull():
            self.box(x, y, size, size, "#323239")
            self.text(
                x, y, size, size, "♫", max(12, int(size * 0.46)), WHITE, False, "center"
            )
        else:
            t = min(1, max(0, (self.ui.now - self.ui.art_changed) / 0.32))
            slide = (1 - t) ** 3 * size * self.ui.skip_direction
            if t < 1 and not self.ui.previous_art.isNull():
                old = r.translated(slide - size * self.ui.skip_direction, 0)
                self.p.drawPixmap(
                    old, self.ui.previous_art, QRectF(self.ui.previous_art.rect())
                )
            self.p.drawPixmap(
                r.translated(slide, 0), self.ui.art, QRectF(self.ui.art.rect())
            )
        self.p.restore()

    def backdrop(self):
        from PySide6.QtGui import QRadialGradient

        style = self.ui.pref.background
        t = self.ui.now
        if style == "Glow":
            g = QRadialGradient(QPointF(self.w * 0.3, self.h * 0.15), self.w * 0.75)
            color = QColor(self.ui.accent())
            color.setAlpha(44 + min(40, round(sum(self.ui.bands) * 15)))
            g.setColorAt(0, color)
            g.setColorAt(1, Qt.transparent)
            self.p.fillRect(QRectF(0, 0, self.w, self.h), g)
        if "Matrix" in style:
            for i in range(0, int(self.w), 11):
                for j in range(0, int(self.h), 11):
                    alpha = round(12 + 15 * (1 + math.sin(i * 0.09 + j * 0.12 + t * 2)))
                    self.box(i, j, 2, 2, QColor(155, 160, 175, alpha), 1)
        if "Stars" in style:
            for i in range(48):
                self.box(
                    (i * 73.2 + t * (2 + i % 5)) % self.w,
                    (i * i * 13.7) % self.h,
                    1.6,
                    1.6,
                    QColor(240, 240, 250, 95),
                    1,
                )
