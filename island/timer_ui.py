"""Timer faces in logical pixels. All countdown state belongs to the overlay."""

import math
from functools import lru_cache
from typing import Literal

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPainterPath, QPen
from PySide6.QtSvg import QSvgRenderer

from . import theme
from .menu_icon import ICONS
from .model import duration
from .theme import CHIP, DIM, DIVIDER, RED, URGENT, WHITE
from .theme import FILL as BORDER
from .theme import TIMER_AMBER as AMBER

DONE = RED
RESIZE, FADE = .2, .15

# Lucide (ISC / MIT, see CREDITS.md)
SYMBOLS = {
    "hourglass": ICONS["timer"],
    "pause": '<rect x="14" y="3" width="5" height="18" rx="1" />'
             '<rect x="5" y="3" width="5" height="18" rx="1" />',
    "play": '<path d="M5 5a2 2 0 0 1 3.008-1.728l11.997 6.998a2 2 0 0 1 .003 3.458l-12 7A2 2 0 0 1 5 19z" />',
}


@lru_cache(maxsize=4)
def symbol(name: Literal["hourglass", "pause", "play"], color: str) -> QSvgRenderer:
    return QSvgRenderer(f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"
        fill="none" stroke="{color}" stroke-width="2" stroke-linecap="round"
        stroke-linejoin="round">{SYMBOLS[name]}</svg>""".encode())


def hourglass(p: QPainter, x: float, y: float, size: float, fraction: float,
              color: str = AMBER, angle: float = 0) -> None:
    p.save()
    p.translate(x, y)
    p.rotate(angle)
    p.scale(size / 24, size / 24)
    symbol("hourglass", color).render(p, QRectF(-12, -12, 24, 24))
    # Clip both chambers to the inside of the Lucide outline.
    for bottom, fill in ((True, 1 - fraction), (False, fraction)):
        path = QPainterPath()
        path.moveTo(0, 1)
        for dx, dy in ((4, 5), (4, 9), (-4, 9), (-4, 5)):
            path.lineTo(dx, dy)
        p.save()
        p.setClipPath(path, Qt.ClipOperation.IntersectClip)
        p.fillRect(QRectF(-4, 9 - 8 * fill if bottom else 1, 8, 8 * fill), QColor(color))
        p.restore()
        p.rotate(180)
    p.restore()


@lru_cache(maxsize=64)
def fitted(size: int, width: int, height: int, sample: str) -> QFont:
    font = theme.font(size, True)
    font.setFeature(QFont.Tag("tnum"), 1)
    font.setPixelSize(size)
    metrics = QFontMetricsF(font)
    fit = min(1., (width - 2) / metrics.horizontalAdvance(sample), height / metrics.height())
    font.setPixelSize(max(1, int(size * fit)))
    return font


def heavy(p: QPainter, box: QRectF, value: str, size: int, color: str, right: bool = True) -> None:
    sample = "".join("0" if ch.isdigit() else ch for ch in value)
    font = fitted(size, round(box.width()), round(box.height()), sample)
    p.setFont(font)
    p.setPen(QColor(color))
    metrics = QFontMetricsF(font)
    x = box.right() - metrics.horizontalAdvance(value) if right else box.left()
    y = box.center().y() - metrics.tightBoundingRect("0" if right else value).center().y()
    p.drawText(QPointF(x, y), value)


def ring_color(seconds: float) -> QColor:
    mix = max(0., 1 - seconds / 10)
    start, end = QColor(AMBER), QColor(URGENT)
    return QColor(round(start.red() + (end.red() - start.red()) * mix),
                   round(start.green() + (end.green() - start.green()) * mix),
                   round(start.blue() + (end.blue() - start.blue()) * mix))


def ring(p: QPainter, box: QRectF, fraction: float, seconds: float, opacity: float) -> None:
    if fraction <= 0:
        return
    # The gap grows clockwise from twelve. A full circle needs its own SVG primitive.
    radius = (box.width() - 3) / 2
    angle = math.tau * (1 - fraction)
    x, y = radius * math.sin(angle), -radius * math.cos(angle)
    shape = (f'<circle r="{radius}"/>' if fraction >= 1 else
             f'<path d="M{x} {y} A{radius} {radius} 0 {int(fraction > .5)} 1 0 {-radius}"/>')
    color = ring_color(seconds)
    side = box.width()
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="{-side/2} {-side/2} {side} {side}"
        fill="none" stroke="{color.name()}" stroke-width="3" stroke-linecap="round">{shape}</svg>"""
    p.save()
    p.setOpacity(p.opacity() * opacity)
    QSvgRenderer(svg.encode()).render(p, box)
    p.restore()


def running(u, c, expanded: float, outgoing: bool = False):
    p = c.p
    seconds = u.timer.seconds_left
    remain = math.ceil(seconds)
    if not u.menu_motion:
        seconds = remain
    fraction = min(1., seconds / max(.001, u.timer.total))
    strength = 1.
    if u.timer.deadline is None and not outgoing:
        strength = .6
    elif u.menu_motion and 0 < seconds <= 10:
        strength = .85 + .15 * math.cos(math.tau * seconds)
    paused = u.timer.deadline is None and not outgoing
    w, h = 132 + 198 * expanded, 34 + 58 * expanded
    value = duration(remain)
    sample = "0" * (len(value) - 3) + ":00"
    compact_width = QFontMetricsF(fitted(22, 69, 34, sample)).horizontalAdvance(sample)
    ring_x = (132 - 18 - compact_width) / 2
    p.save()
    width, height = c.w, c.h
    p.scale(width / w, height / h)
    opacity = p.opacity()
    if expanded < 1:
        p.save()
        p.setOpacity(opacity * (1 - expanded))
        p.translate(ring_x + (114 - ring_x) * expanded, h / 2)
        ring(p, QRectF(-13.5, -13.5, 27, 27), fraction, seconds, strength)
        flip = min(1, max(0, (u.now - u.timer_started) / .4)) if u.menu_motion else 1
        hourglass(p, 0, 0, 17, fraction, AMBER, 180 * (flip - 1))
        p.restore()
    if expanded > 0:
        p.save()
        p.setOpacity(opacity * expanded)
        p.translate(0, h / 2 - 46)
        p.setBrush(QColor(CHIP))
        p.setPen(QPen(QColor(BORDER), 1))
        p.drawRoundedRect(QRectF(18.5, 18.5, 55, 55), 16, 16)
        c.box(36, 36, 20, 20, AMBER, 4)
        p.setBrush(QColor(CHIP))
        p.setPen(Qt.PenStyle.NoPen)
        circle = QRectF(86, 18, 56, 56)
        p.drawEllipse(circle)
        ring(p, circle, fraction, seconds, strength)
        symbol("play" if paused else "pause", AMBER).render(p, QRectF(101, 33, 26, 26))
        c.box(157, 19, 2, 54, DIVIDER, 1)
        p.restore()
    p.setOpacity(opacity * strength)
    if expanded >= .5:
        hours, seconds = divmod(remain, 3600)
        value = f"{hours}:{seconds // 60:02}:{seconds % 60:02}" if hours else value.zfill(5)
    right = (ring_x + 13.5 + 18 + compact_width) * (1 - expanded) + 310 * expanded
    span = 69 + 69 * expanded
    heavy(p, QRectF(right - span, 0, span, h), value, round(22 + 26 * expanded), AMBER)
    p.restore()


def draw(u, c):
    if u.view == "TimerBig":
        c.hit(18, 18, 56, 56, "Stop timer", u.stop_timer)
        c.hit(86, 18, 56, 56, "Pause or resume timer", u.timer.toggle)
    ratio = float(u.view == "TimerBig")
    if u.timer_transition == RESIZE and u.menu_motion:
        ratio = max(0., min(1., (u.visual_w - 132) / 198))
    running(u, c, ratio)


def shake_offset(age: float) -> float:
    burst = age % 1.5
    return 6 * math.sin(math.tau * 8 * burst) if burst < .5 else 0.


def finished(u, c, title: str, detail: str):
    p = c.p
    age = max(0., u.now - u.last_ring)
    p.save()
    if u.timer_transition == FADE and age < FADE and u.ringing and u.finish_animated():
        p.setOpacity(1 - age / FADE)
        running(u, c, float(u.timer_from == "TimerBig"), True)
        p.setOpacity(age / FADE)
    shake = u.ringing and not u.pref.dnd and u.finish_animated()
    offset = shake_offset(age) if shake else 0.
    p.translate(offset, (u.target_size()[1] - 64) / 2)
    pulse = math.sin(math.pi * age / .6) ** 2 if age < 1.8 and u.finish_animated() else 0
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(QColor(DONE), 4))
    radius = 21 + pulse * 4
    p.drawEllipse(QRectF(41 - radius, 32 - radius, radius * 2, radius * 2))
    hourglass(p, 41, 32, 28, 0, DONE)
    heavy(p, QRectF(79, 4, c.w - 98, 32), title, 22, WHITE, False)
    c.text(79, 34, c.w - 98, 22, detail, 14, DIM)
    p.restore()
