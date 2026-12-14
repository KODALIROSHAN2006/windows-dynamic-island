"""Original device motion for the licensed 81-frame earbud sheet."""

from __future__ import annotations

import math
from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import QRectF
from PySide6.QtGui import QPainter, QPixmap


def matches(name: str) -> bool:
    return any(
        token in name.casefold() for token in ("airpod", "bud", "in-ear", "pods")
    )


@lru_cache(maxsize=1)
def sheet() -> QPixmap:
    return QPixmap(
        str(Path(__file__).resolve().parent.parent / "assets" / "Earbuds.png")
    )


STAY = 3.6
ROCK = (0, -13, 11, -8, 5, -2, 0)


def interpolate(start: float, end: float, t: float) -> float:
    return start + (end - start) * (1 - math.cos(math.pi * t)) / 2


def sway(
    age: float, start: float, run: float, amplitude: float, period: float
) -> float:
    elapsed = max(0, age - 0.08)
    if elapsed < run:
        # WPF BackEase, EaseOut, amplitude 0.45.
        t = 1 - elapsed / run
        return start * (t**3 - 0.45 * t * math.sin(math.pi * t))
    phase = (elapsed - run) / period
    step = int(phase)
    end = -amplitude if step % 2 else amplitude
    return interpolate(-end if step else 0, end, phase - step)


def frame_rect(frame: int) -> QRectF:
    return QRectF(frame % 9 * 144, frame // 9 * 112, 144, 112)


def draw_device(p: QPainter, image: QPixmap, age: float | None, low: bool) -> None:
    turn = sway(age, -140, 0.9, 11, 1.25) if age is not None else 0
    lift = sway(age, -34, 0.7, 1, 1.05) if age is not None else 0
    at = min(80, max(0, (turn + 142) / 2))
    near = int(at)
    p.save()
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    p.translate(40, 32 + lift)
    if low and age is not None and 0.98 <= age < 1.68:
        phase = min(6.0, (age - 0.98) * 6 / 0.7)
        i = min(5, int(phase))
        p.rotate(interpolate(ROCK[i], ROCK[i + 1], phase - i))
    # Each row holds nine 144 x 112 views, two degrees apart.
    for frame in range(near, math.ceil(at) + 1):
        if frame != near:
            p.setOpacity(p.opacity() * (at - near))
        p.drawPixmap(QRectF(-29, -22.5, 58, 45), image, frame_rect(frame))
    p.restore()
