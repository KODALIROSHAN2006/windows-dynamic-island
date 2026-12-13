"""Shared logical pixel tokens, SVG outlines and keyboard-accessible menu rows."""

from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache
from typing import Literal

from PySide6.QtCore import (
    QAbstractAnimation,
    QEasingCurve,
    QPointF,
    QRectF,
    Qt,
    QVariantAnimation,
)
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QMenu

from . import theme
from .theme import RED, WHITE

ICON_SIZE, CHIP_SIZE, CHIP_RADIUS, GAP = 20, 32, 10, 12
ROW_HEIGHT, STRIDE, TOP = 44, 46, 46

IconName = Literal["timer", "shelf", "weather", "qr", "settings", "quit"]
# Lucide SVGs (ISC, with Feather MIT attribution for log-out). See CREDITS.md.
ICONS: dict[IconName, str] = {
    "timer": (  # hourglass
        '<path d="M5 22h14" />'
        '<path d="M5 2h14" />'
        '<path d="M17 22v-4.172a2 2 0 0 0-.586-1.414L12 12l-4.414 4.414A2 2 0 0 0 7 17.828V22" />'
        '<path d="M7 2v4.172a2 2 0 0 0 .586 1.414L12 12l4.414-4.414A2 2 0 0 0 17 6.172V2" />'
    ),
    "shelf": (  # layers
        '<path d="M12.83 2.18a2 2 0 0 0-1.66 0L2.6 6.08a1 1 0 0 0 0 1.83l8.58 3.91a2 2 0 0 0 1.66 0l8.58-3.9a1 1 0 0 0 0-1.83z" />'
        '<path d="M2 12a1 1 0 0 0 .58.91l8.6 3.91a2 2 0 0 0 1.65 0l8.58-3.9A1 1 0 0 0 22 12" />'
        '<path d="M2 17a1 1 0 0 0 .58.91l8.6 3.91a2 2 0 0 0 1.65 0l8.58-3.9A1 1 0 0 0 22 17" />'
    ),
    "weather": (  # cloud-sun
        '<path d="M12 2v2" />'
        '<path d="m4.93 4.93 1.41 1.41" />'
        '<path d="M20 12h2" />'
        '<path d="m19.07 4.93-1.41 1.41" />'
        '<path d="M15.947 12.65a4 4 0 0 0-5.925-4.128" />'
        '<path d="M13 22H7a5 5 0 1 1 4.9-6H13a3 3 0 0 1 0 6" />'
    ),
    "qr": (  # scan-line
        '<path d="M3 7V5a2 2 0 0 1 2-2h2" />'
        '<path d="M17 3h2a2 2 0 0 1 2 2v2" />'
        '<path d="M21 17v2a2 2 0 0 1-2 2h-2" />'
        '<path d="M7 21H5a2 2 0 0 1-2-2v-2" />'
        '<path d="M7 12h10" />'
    ),
    "settings": (  # sliders-horizontal
        '<path d="M10 5H3" />'
        '<path d="M12 19H3" />'
        '<path d="M14 3v4" />'
        '<path d="M16 17v4" />'
        '<path d="M21 12h-9" />'
        '<path d="M21 19h-5" />'
        '<path d="M21 5h-7" />'
        '<path d="M8 10v4" />'
        '<path d="M8 12H3" />'
    ),
    "quit": (  # log-out
        '<path d="m16 17 5-5-5-5" />'
        '<path d="M21 12H9" />'
        '<path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4" />'
    ),
}


# Lucide status symbols. See CREDITS.md.
STATUS = {
    "paintbrush": (  # paintbrush
        '<path d="m14.622 17.897-10.68-2.913" />'
        '<path d="M18.376 2.622a1 1 0 1 1 3.002 3.002L17.36 9.643a.5.5 0 0 0 0 .707l.944.944a2.41 2.41 0 0 1 0 3.408l-.944.944a.5.5 0 0 1-.707 0L8.354 7.348a.5.5 0 0 1 0-.707l.944-.944a2.41 2.41 0 0 1 3.408 0l.944.944a.5.5 0 0 0 .707 0z" />'
        '<path d="M9 8c-1.804 2.71-3.97 3.46-6.583 3.948a.507.507 0 0 0-.302.819l7.32 8.883a1 1 0 0 0 1.185.204C12.735 20.405 16 16.792 16 15" />'
    ),
    "volume-2": (
        '<path d="M11 4.702a.705.705 0 0 0-1.203-.498L6.413 7.587A1.4 1.4 0 0 1 5.416 8H3a1 1 0 0 0-1 1v6a1 1 0 0 0 1 1h2.416a1.4 1.4 0 0 1 .997.413l3.383 3.384A.705.705 0 0 0 11 19.298z" />'
        '<path d="M16 9a5 5 0 0 1 0 6" />'
        '<path d="M19.364 18.364a9 9 0 0 0 0-12.728" />'
    ),
    "volume-x": (
        '<path d="M11 4.702a.7.7 0 0 0-1.203-.498L6.413 7.587A1.4 1.4 0 0 1 5.416 8H3a1 1 0 0 0-1 1v6a1 1 0 0 0 1 1h2.416a1.4 1.4 0 0 1 .997.413l3.383 3.384A.7.7 0 0 0 11 19.298z" />'
        '<path d="m16.5 14.5 5-5" />'
        '<path d="m16.5 9.5 5 5" />'
    ),
    "sun": (
        '<circle cx="12" cy="12" r="4" />'
        '<path d="M12 2v2" />'
        '<path d="M12 20v2" />'
        '<path d="m4.93 4.93 1.41 1.41" />'
        '<path d="m17.66 17.66 1.41 1.41" />'
        '<path d="M2 12h2" />'
        '<path d="M20 12h2" />'
        '<path d="m6.34 17.66-1.41 1.41" />'
        '<path d="m19.07 4.93-1.41 1.41" />'
    ),
}


@lru_cache(maxsize=len(STATUS))
def status_art(name: str) -> QSvgRenderer:
    return QSvgRenderer(f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"
        fill="none" stroke="{WHITE}" stroke-width="1.75" stroke-linecap="round"
        stroke-linejoin="round">{STATUS[name]}</svg>""".encode())


@lru_cache(maxsize=2 * len(ICONS))
def artwork(name: IconName, active: bool = True, pressed: bool = False) -> QSvgRenderer:
    color = WHITE if active else QColor(theme.DIM).name()
    if name == "quit":
        color = theme.DANGER_STRONG if pressed else RED
    return QSvgRenderer(f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"
        color="{color}" fill="none" stroke="currentColor" stroke-width="1.75"
        stroke-linecap="round" stroke-linejoin="round"
        aria-hidden="true">{ICONS[name]}</svg>""".encode())


class Ease:
    def __init__(self, update: Callable[[], None]):
        self.active = False
        self.animation = QVariantAnimation()
        self.animation.setDuration(150)
        self.animation.setStartValue(0.0)
        self.animation.setEndValue(1.0)
        curve = QEasingCurve(QEasingCurve.Type.BezierSpline)
        curve.addCubicBezierSegment(QPointF(.2, .8), QPointF(.2, 1), QPointF(1, 1))
        self.animation.setEasingCurve(curve)
        self.animation.valueChanged.connect(update)

    def amount(self, active: bool, motion: bool) -> float:
        anim = self.animation
        if not motion:
            anim.stop()
            anim.setCurrentTime(anim.duration() if active else 0)
        elif active != self.active:
            direction = QAbstractAnimation.Direction
            anim.setDirection(direction.Forward if active else direction.Backward)
            if anim.state() != QAbstractAnimation.State.Running:
                anim.start()
        self.active = active
        return float(anim.currentValue())


def chip(painter: QPainter, x: float, y: float, amount: float):
    painter.setBrush(theme.fill(amount))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawRoundedRect(QRectF(x, y - CHIP_SIZE / 2, CHIP_SIZE, CHIP_SIZE), CHIP_RADIUS, CHIP_RADIUS)


class MenuIcon(Ease):
    def __init__(self, name: IconName, update: Callable[[], None], size: int = ICON_SIZE):
        super().__init__(update)
        self.name = name
        self.size = size

    def draw(self, painter: QPainter, x: float, middle: float, amount: float, pressed: bool = False):
        chip(painter, x, middle, amount)
        painter.save()
        rect = QRectF(x + (CHIP_SIZE - self.size) / 2, middle - self.size / 2, self.size, self.size)
        opacity = painter.opacity()
        if self.name != "quit" and amount < 1:
            painter.setOpacity(opacity * QColor(theme.DIM).alphaF() * (1 - amount))
            artwork(self.name, False).render(painter, rect)
        painter.setOpacity(opacity if self.name == "quit" else opacity * amount)
        artwork(self.name, pressed=pressed).render(painter, rect)
        painter.restore()


@dataclass(frozen=True)
class MenuRow:
    icon: MenuIcon
    label: str
    trailing: str
    target: str | None
    danger: bool = False

    def activate(self, ui):
        ui.go(self.target) if self.target else ui.close()

    def draw(self, c, index: int):
        u, p = c.ui, c.p
        y = TOP + index * STRIDE
        rect = QRectF(theme.INSET, y, c.w - 2 * theme.INSET, ROW_HEIGHT)
        hover = c.hit(rect.x(), y, rect.width(), ROW_HEIGHT, self.label, lambda: self.activate(u))
        focus = u.keyboard == index
        amount = self.icon.amount(hover or focus, u.menu_motion)
        p.save()
        c.press(rect, hover)
        c.highlight(rect, amount, hover)
        x = rect.left() + GAP
        pressed = self.danger and hover and u.held is not None
        self.icon.draw(p, x, y + 22, amount, pressed)
        danger = theme.DANGER_STRONG if pressed else RED
        c.text(x + CHIP_SIZE + GAP, y, c.w - 156, ROW_HEIGHT, self.label, 15,
               danger if self.danger else WHITE, True)
        right = rect.right() - GAP - 2
        if self.trailing == "›":
            p.setPen(QPen(QColor(theme.TERTIARY), 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(QPointF(right - 5, y + 18), QPointF(right - 1, y + 22))
            p.drawLine(QPointF(right - 1, y + 22), QPointF(right - 5, y + 26))
        elif self.trailing:
            width = 68 if ":" in self.trailing else 32
            c.text(right - width, y, width, ROW_HEIGHT, self.trailing, 13, theme.DIM, False, "right")
        p.restore()


class AccessibleMenu(QMenu):
    """Native menu and menuitem semantics. The overlay paints the same actions."""
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowFlags(Qt.WindowType.Widget)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setAccessibleName("Dynamic Island")
        self.hide()

    def sync(self, ui, rows: list[MenuRow]):
        self.clear()
        for row in rows:
            self.addAction(row.label).triggered.connect(lambda checked=False, r=row: r.activate(ui))

    def paintEvent(self, event):
        pass
