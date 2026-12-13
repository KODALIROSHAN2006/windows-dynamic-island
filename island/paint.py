"""Logical-pixel drawing primitives shared by all island views."""

import math

from PySide6.QtCore import QEasingCurve, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPainterPath, QPen

from . import gadget, theme, weather_icons
from .menu_icon import Ease, chip, status_art
from .theme import ACCENT, DIM, GREEN, INK, RED, WHITE


class Canvas:
    def __init__(self, ui, painter):
        self.ui = ui
        self.p = painter
        self.w, self.h = ui.content_size()

    def box(self, x, y, w, h, color, radius=0):
        self.p.setPen(Qt.NoPen)
        self.p.setBrush(QColor(color))
        if radius not in (12, 16) or min(w, h) <= 2 * radius:
            self.p.drawRoundedRect(QRectF(x, y, w, h), radius, radius)
            return
        # Longer tangents soften the joins between straight edges and corners.
        r, d = radius, radius * .3
        right, bottom = x + w, y + h
        path = QPainterPath(QPointF(x + r, y))
        path.lineTo(right - r, y)
        path.cubicTo(right - d, y, right, y + d, right, y + r)
        path.lineTo(right, bottom - r)
        path.cubicTo(right, bottom - d, right - d, bottom, right - r, bottom)
        path.lineTo(x + r, bottom)
        path.cubicTo(x + d, bottom, x, bottom - d, x, bottom - r)
        path.lineTo(x, y + r)
        path.cubicTo(x, y + d, x + d, y, x + r, y)
        self.p.drawPath(path)

    def focus_ring(self, rect: QRectF, radius: int) -> None:
        self.p.setBrush(Qt.BrushStyle.NoBrush)
        # The inner edge of a centered 2px stroke sits 2px outside the control.
        outline = rect.adjusted(-3, -3, 3, 3)
        for color, width in ((INK, 4), (ACCENT, 2)):
            self.p.setPen(QPen(QColor(color), width))
            self.p.drawRoundedRect(outline, radius, radius)

    def text(self, x, y, w, h, value, size=14, color=WHITE, bold=False, align="left"):
        font = theme.font(size, bold)
        if self.ui.view == "Menu" and str(value).isdigit():
            font.setFeature(QFont.Tag("tnum"), 1)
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

    def clock_time(self, digits, period, baseline, compact=False):
        face = theme.font(19 if compact else 46, True)
        suffix = theme.font(11 if compact else 19)
        advance = QFontMetricsF(face).horizontalAdvance(digits) + (3 if compact else 6)
        x = 22
        if compact:
            x = (self.w - advance - QFontMetricsF(suffix).horizontalAdvance(period)) / 2
        self.p.setPen(QColor(WHITE))
        self.p.setFont(face)
        self.p.drawText(QPointF(x, baseline), digits)
        self.p.setFont(suffix)
        self.p.drawText(QPointF(x + advance, baseline), period)

    def bluetooth_status(self, x, y, headset):
        name, percent = headset or ("", None)
        model = gadget.status_model(name, self.ui.audio.get("form_factor")) if headset else None
        image = gadget.sheet(model) if model else None
        center = x + (14 if percent is not None else 39)
        p = self.p
        p.save()
        if image and not image.isNull():
            # Frame 71 is the original animation's front-facing, zero-degree pose.
            p.setRenderHint(QPainter.SmoothPixmapTransform)
            p.drawPixmap(QRectF(center - 16, y - 12.5, 32, 25), image, gadget.frame_rect(71))
        else:
            font = QFont("Segoe MDL2 Assets")
            font.setPixelSize(18)
            p.setFont(font)
            color = QColor(WHITE if headset else DIM)
            p.setPen(color)
            p.drawText(QRectF(center - 12, y - 12, 24, 24), Qt.AlignCenter, "\ue702")
            if not headset:
                for ink, width in ((QColor(theme.BLACK), 4), (color, 1.5)):
                    p.setPen(QPen(ink, width, Qt.SolidLine, Qt.RoundCap))
                    p.drawLine(center - 8, y - 8, center + 8, y + 8)
        p.restore()
        if percent is not None:
            self.text(x + 32, y - 11, 46, 22, f"{percent}%", 13, WHITE, True, "right")

    def hit(self, x, y, w, h, label, action):
        offset = 0 if self.ui.view == "Settings" and label == "Back" else self.ui.page_scroll
        r = QRectF(x, y - offset, w, h)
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
        color=theme.FILL,
        ink=ACCENT,
        size=14,
        selected=False,
    ):
        hover = self.hit(x, y, w, h, tip or label, action)
        self.p.save()
        rect = QRectF(x, y, w, h)
        self.press(rect, hover)
        if color == theme.FILL:
            t = self.effect(("button", self.ui.view, x, y), hover or selected)
            color = theme.FILL_STRONG if hover and self.ui.held is not None else theme.fill(t)
            if t > 0:
                if ink == ACCENT:
                    ink = theme.LINK
                elif ink == RED:
                    ink = theme.DANGER_STRONG
        self.box(x, y, w, h, color, min(12, h / 2))
        if selected:
            self.text(x + 4, y, 14, h, "\u2713", 13, ACCENT, True, "center")
            x, w, ink = x + 14, w - 14, WHITE
        if self.ui.view == "Quick" and label in ("Play", "Pause"):
            x, w = x + 18, w - 18
        self.text(x + 3, y, w - 6, h, label, size, ink, True, "center")
        self.p.restore()

    def press(self, rect, hover):
        if not self.ui.menu_motion:
            return
        t = self.effect(("press", self.ui.view, rect.x(), rect.y()), hover and self.ui.held is not None)
        self.p.translate(rect.center())
        self.p.scale(1 - .03 * t, 1 - .03 * t)
        self.p.translate(-rect.center())

    def highlight(self, rect, amount, hover):
        fill = theme.FILL_STRONG if hover and self.ui.held is not None else theme.FILL
        self.box(*rect.getRect(), theme.alpha(WHITE, QColor(fill).alphaF() * amount), 12)

    def thumb(self, x, y, radius=9):
        for spread in (2, 1, 0):
            r = radius + spread
            self.box(x - r, y - r + 1, 2 * r, 2 * r, theme.SHADOW, r)
        self.box(x - radius, y - radius, radius * 2, radius * 2, WHITE, radius)

    def header(self, label, back="Menu"):
        if back is None:
            self.text(24, 8, self.w - 48, 32, label, 18, WHITE, True)
            return
        self.back_button(back)
        self.text(
            58,
            8,
            self.w - 78,
            27,
            label,
            15,
            WHITE,
            True,
        )

    def back_button(self, target):
        hover = self.hit(20, 8, 28, 28, "Back", lambda: self.ui.go(target))
        self.p.save()
        self.press(QRectF(20, 8, 28, 28), hover)
        t = self.effect(("back", target), hover)
        self.box(20, 8, 28, 28, theme.fill(t), 14)
        self.p.setPen(QPen(QColor(ACCENT), 1.8, Qt.SolidLine, Qt.RoundCap))
        self.p.drawLine(36, 17, 31, 22)
        self.p.drawLine(31, 22, 36, 27)
        self.p.restore()

    def battery(self, x, y, charge):
        plugged, level = charge
        self.box(x, y, 26, 14, DIM, 4)
        self.box(x + 1.5, y + 1.5, 23, 11, theme.BLACK, 3)
        self.box(x + 27, y + 4, 2, 6, DIM, 1)
        if level:
            self.box(x + 3, y + 3, 20 * level / 100, 8, GREEN if plugged else RED if level <= 20 else WHITE, 2)
        if plugged and level < 100:
            bolt = QPainterPath(QPointF(x - 6, y - 1))
            for dx, dy in [(-14, 8), (-9, 8), (-11, 15), (-3, 5), (-8, 5)]:
                bolt.lineTo(x + dx, y + dy)
            self.p.fillPath(bolt, QColor(GREEN))
        self.text(
            x + 32,
            y - 4,
            46,
            22,
            f"{level}%",
            13,
            RED if level <= 20 and not plugged else WHITE,
            True,
            "right",
        )

    def weather_icon(self, x, y, size, icon):
        weather_icons.renderer(icon).render(self.p, QRectF(x, y, size, size))

    def weather_line(self, x, y, temperature, icon):
        digits = theme.font(22, True)
        number = QFontMetricsF(digits).tightBoundingRect(temperature)
        left = x - (number.width() + 6 + 14) / 2
        self.p.setFont(digits)
        self.p.setPen(QColor(WHITE))
        self.p.drawText(QPointF(left - number.left(), y - number.center().y()), temperature)
        self.weather_icon(left + number.width() + 6, y - 7, 14, icon)

    def transport(self, x, action, label):
        u = self.ui
        y = self.h - 42
        over = self.hit(x, y, 48, 31, label, lambda: u.media_action(action))
        p = self.p
        p.save()
        p.translate(x + 24, y + 15.5)
        if over:
            dx = max(-5, min(5, (u.pointer.x() - x - 24) * 0.2))
            stretch = abs(dx) if u.menu_motion else 0
            self.box(-15 - stretch, -15, 30 + 2 * stretch, 30, theme.FILL_STRONG, 15)
            if u.held is not None and u.menu_motion:
                p.scale(.97, .97)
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
        status_art("volume-x" if muted or not level else "volume-2").render(
            self.p, QRectF(x - 2, y - 10, 20, 20)
        )

    def effect(self, key, active):
        effects = self.ui.row_effects
        if key not in effects:
            effects[key] = Ease(self.ui.update)
            if key[0] == "toggle":
                anim = effects[key].animation
                anim.setDuration(300)
                curve = QEasingCurve(QEasingCurve.Type.InOutBack)
                curve.setOvershoot(.8)
                anim.setEasingCurve(curve)
                effects[key].amount(active, False)
        return effects[key].amount(active, self.ui.menu_motion)

    def row_background(self, y, label, height, hover):
        focus = self.ui.keyboard == len(self.ui.hits) - 1
        amount = self.effect(("row", label), hover or focus)
        self.highlight(QRectF(theme.INSET, y, self.w - 2 * theme.INSET, height), amount, hover)
        return amount

    def row(self, y, label, action, value="›", icon="", height=44, ink=WHITE):
        hover = self.hit(theme.INSET, y, self.w - 2 * theme.INSET, height, label, action)
        if self.ui.view == "Settings":
            rect = self.ui.hits[-1][0]
            if rect.top() < 34 or rect.bottom() > self.ui.target_size()[1] - 10:
                # Retain the vertical position for keyboard scrolling, but exclude partial rows.
                rect.moveLeft(-self.w)
                return
        self.p.save()
        self.press(self.ui.hits[-1][0], hover)
        amount = self.row_background(y, label, height, hover)
        left = 64 if icon else 22
        if icon:
            chip(self.p, 20, y + height / 2, amount)
            self.p.save()
            self.p.translate(5, 0)
            self.row_icon(icon, y + height / 2)
            self.p.restore()
        vw = (
            58
            if isinstance(value, bool)
            else max(24, min(170, len(str(value).rstrip(" ›")) * 8 + 9))
        )
        self.text(left, y, self.w - left - vw - 24, height, label, 15 if icon else 14, ink, True)
        if isinstance(value, bool):
            t = self.effect(("toggle", label), value)
            x, top = self.w - 74, y + (height - 31) / 2
            self.box(x, top, 51, 31, theme.OFF, 15.5)
            self.box(x, top, 51, 31, theme.alpha(theme.ON, t), 15.5)
            self.thumb(x + 15.5 + 20 * t, top + 15.5, 13.5)
        else:
            if value.endswith("›"):
                self.p.save()
                self.p.translate(self.w - 27, y + height / 2)
                self.p.setPen(QPen(QColor(theme.TERTIARY), 1.7, Qt.SolidLine, Qt.RoundCap))
                self.p.drawLine(-2, -4, 2, 0)
                self.p.drawLine(2, 0, -2, 4)
                self.p.restore()
                value = value[:-1].rstrip()
                self.text(
                    self.w - vw - 40, y, vw, height, value, 14, DIM, False, "right"
                )
            else:
                self.text(
                    self.w - vw - 23, y, vw, height, value, 14,
                    ACCENT if value == "✓" else DIM, False, "right"
                )

        self.p.restore()

    def pin_icon(self, x: float, y: float, pinned: bool):
        p = self.p
        p.save()
        p.translate(x, y)
        p.rotate(35)
        p.setBrush(QColor(ACCENT) if pinned else Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(ACCENT if pinned else DIM), 1.3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        pin = QPainterPath(QPointF(-3, -5))
        for a, b in ((3, -5), (2, -4), (2, -1), (4, 1), (-4, 1), (-2, -1), (-2, -4)):
            pin.lineTo(a, b)
        pin.closeSubpath()
        p.drawPath(pin)
        p.drawLine(0, 1, 0, 5)
        p.restore()

    def row_icon(self, icon, middle):
        if icon == "paintbrush":
            self.p.setOpacity(self.p.opacity() * QColor(DIM).alphaF())
            status_art(icon).render(self.p, QRectF(21, middle - 10, 20, 20))
            return
        if icon == "⊞":
            for dx in (-7, 1):
                for dy in (-7, 1):
                    self.box(31 + dx, middle + dy, 6, 6, DIM)
            return
        # The Windows system icon font keeps navigation glyphs on a common baseline.
        glyph = {
            "bt": 0xE702, "power": 0xE83F, "time": 0xE916, "pin": 0xE718,
            "quick": 0xE945, "screen": 0xE7F4, "keys": 0xE765, "eye": 0xE890,
            "T": 0xE77F,
            "☁": 0xE753,
            "♫": 0xE8D6,
            "☾": 0xE708,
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
        self.p.setPen(QPen(QColor(theme.FILL_STRONG), thick))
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
                    self.box(xx, y + h / 2 - high / 2 + i * 4, w / 8, 2, ACCENT, 1)
            else:
                self.box(xx, y + (h - high) / 2, w / 8, high, ACCENT, w / 16)

    def cover(self, x, y, size):
        path = QPainterPath()
        r = QRectF(x, y, size, size)
        radius = 12 if self.ui.view == "Toast" else size * .19
        path.addRoundedRect(r, radius, radius)
        self.p.save()
        self.p.setClipPath(path)
        if self.ui.art.isNull():
            self.box(x, y, size, size, theme.FILL_STRONG)
            self.text(
                x, y, size, size, "♫", max(12, int(size * 0.46)), WHITE, False, "center"
            )
        else:
            t = min(1, max(0, (self.ui.now - self.ui.art_changed) / 0.32))
            if not self.ui.menu_motion:
                t = 1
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
        t = self.ui.now if self.ui.menu_motion else 0
        if style == "Glow":
            g = QRadialGradient(QPointF(self.w * 0.3, self.h * 0.15), self.w * 0.75)
            color = QColor(ACCENT)
            color.setAlpha(44 + min(40, round(sum(self.ui.bands) * 15)))
            g.setColorAt(0, color)
            g.setColorAt(1, Qt.transparent)
            self.p.fillRect(QRectF(0, 0, self.w, self.h), g)
        if "Matrix" in style:
            for i in range(0, int(self.w), 11):
                for j in range(0, int(self.h), 11):
                    alpha = round(12 + 15 * (1 + math.sin(i * 0.09 + j * 0.12 + t * 2)))
                    self.box(i, j, 2, 2, theme.alpha(DIM, alpha / 255), 1)
        if "Stars" in style:
            for i in range(48):
                self.box(
                    (i * 73.2 + t * (2 + i % 5)) % self.w,
                    (i * i * 13.7) % self.h,
                    1.6,
                    1.6,
                    theme.alpha(WHITE, .37),
                    1,
                )
