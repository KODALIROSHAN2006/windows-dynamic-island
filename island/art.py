from __future__ import annotations

import json
import math
from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtSvg import QSvgRenderer

from . import theme as t

paths: dict[str, str] = json.loads(Path(__file__).with_name("icons.json").read_bytes())


def sky(code: int | None, day: bool) -> str:
    if code is None:
        return "cloud"
    if code <= 1:
        return "sun" if day else "moon"
    if code == 2:
        return "cloud-sun" if day else "cloud-moon"
    if code == 3:
        return "cloud"
    if code in (45, 48):
        return "cloud-fog"
    if 71 <= code <= 77 or code in (85, 86):
        return "snowflake"
    if code >= 95:
        return "cloud-lightning"
    return "cloud-drizzle" if code < 60 else "cloud-rain"


@lru_cache(128)
def icon(name: str, color: str, weather: bool = False) -> QSvgRenderer:
    fill = "none"
    defs = ""
    if weather:
        a, b = (t.GOLD, t.AMBER) if name == "sun" else (t.MIST, t.SKY)
        defs = f'<defs><linearGradient id="sky" x2="0" y2="1"><stop stop-color="{a}"/><stop offset="1" stop-color="{b}"/></linearGradient></defs>'
        fill = "url(#sky)"
        color = a
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="{fill}" stroke="{color}" stroke-width="1.75" stroke-linejoin="round" stroke-linecap="round">{defs}{paths[name]}</svg>'
    return QSvgRenderer(svg.encode())


def ring(p: QPainter, box: QRectF, remaining: float, color: str) -> None:
    if remaining <= 0:
        return
    # A geometric arc also works on Qt SVG backends without dash-offset support.
    angle = math.tau * (1 - min(1.0, remaining))
    x, y = 16 + 14 * math.sin(angle), 16 - 14 * math.cos(angle)
    shape = (
        '<circle cx="16" cy="16" r="14"/>'
        if remaining >= 1
        else f'<path d="M{x} {y} A14 14 0 {int(remaining > 0.5)} 1 16 2"/>'
    )
    content = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32" fill="none" stroke="{color}" stroke-width="3" stroke-linecap="round">{shape}</svg>'
    QSvgRenderer(content.encode()).render(p, box)


def pose(age: float) -> tuple[float, float]:
    return 32 - 20 * math.exp(-9 * age), 26 * math.cos(15 * age) * math.exp(-4 * age)


def device(
    p: QPainter, name: str, x: float, y: float, scale: float, age: float
) -> None:
    # Reconstruct the geometry from the tagged 320 by 64 connection alert.
    height, angle = pose(age)
    p.save()
    p.translate(x, y + scale * (height - 32))
    p.scale(scale, scale)
    p.rotate(angle)

    def block(left: int, top: int, w: int, h: int, r: int, ink: str) -> None:
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(ink))
        p.drawRoundedRect(QRectF(left, top, w, h), r, r)

    kind = name.casefold()
    if "speaker" in kind:
        block(-15, -20, 30, 40, 8, t.SHELL)
        for cy in (-10, 6):
            block(-7, cy, 14, 14, 7, t.DRIVER)
    elif any(word in kind for word in ("airpod", "bud", "in-ear", "pods")):
        for cx in (-15, 3):
            block(cx, -13, 14, 18, 7, t.WHITE)
            block(cx + 7, 0, 6, 16, 3, t.STEM)
            block(cx + 2, -9, 7, 5, 2, t.VENT)
    else:
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(t.BAND), 4))
        p.drawArc(QRectF(-17, -18, 34, 38), 0, 2880)
        for cx in (-19, 9):
            block(cx, -2, 11, 20, 5, t.PAD)
    p.restore()
