"""Playback of the original 1.28.0 device sheets in logical pixels."""

import math
from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap

from . import theme

STAY = 3.6
ROCK = (0, -13, 11, -8, 5, -2, 0)


@lru_cache(maxsize=3)
def sheet(model):
    return QPixmap(str(Path(__file__).with_name("Gadgets") / f"{model}.png"))


def interpolate(start, end, t):
    return start + (end - start) * (1 - math.cos(math.pi * t)) / 2


def sway(age, start, run, amplitude, period):
    elapsed = max(0, age - 0.08)
    if elapsed < run:
        # WPF BackEase, EaseOut, amplitude 0.45.
        t = 1 - elapsed / run
        return start * (t**3 - 0.45 * t * math.sin(math.pi * t))
    phase = (elapsed - run) / period
    step = int(phase)
    end = -amplitude if step % 2 else amplitude
    return interpolate(-end if step else 0, end, phase - step)


def status_model(device, form_factor):
    name = device.casefold()
    if "bud" in name or "pods" in name or "in-ear" in name:
        return "Earbuds"
    if "speaker" in name or form_factor == 1:
        return "Speaker"
    if "headphone" in name or "headset" in name or form_factor in (3, 5):
        return "Headphones"
    return None


def frame_rect(frame):
    return QRectF(frame % 9 * 144, frame // 9 * 112, 144, 112)


def draw(u, c):
    device, percent = u.headset
    low = percent is not None and percent <= 20
    ink = theme.RED if low else theme.GREEN
    age = max(0, u.now - u.changed)
    model = status_model(device, u.audio.get("form_factor")) or "Headphones"
    image = sheet(model)
    if image.isNull():
        # Public builds omit the upstream device sheets.
        draw_static(c, model)
    else:
        draw_device(c.p, image, age if u.menu_motion else None, low)

    c.text(73, 11, 152, 23, device, 15, theme.WHITE, True)
    c.text(73, 35, 153, 18, "Low battery" if low else "Connected", 12, ink)
    if percent is None:
        return
    c.text(224, 13, 76, 24, f"{percent}%", 20, ink, True, "right")
    c.box(269, 41, 29, 8, theme.GADGET_BATTERY, 3)
    progress = min(1, max(0, (age - 0.25) / 0.7)) if u.menu_motion else 1
    width = min(27, 27 * percent / 100) * (1 - (1 - progress) ** 3)
    if width > 0:
        c.box(270, 42, width, 6, ink, 2)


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


def draw_static(c, model):
    p = c.p
    p.save()
    p.translate(39, 32)
    if model == "Speaker":
        c.box(-15, -20, 30, 40, theme.GADGET_SPEAKER, 8)
        for yy in (-10, 6):
            c.box(-7, yy, 14, 14, theme.GADGET_DRIVER, 7)
    elif model == "Earbuds":
        for xx in (-15, 3):
            c.box(xx, -13, 14, 18, theme.WHITE, 7)
            c.box(xx + 7, 0, 6, 16, theme.GADGET_STEM, 3)
            c.box(xx + 2, -9, 7, 5, theme.GADGET_VENT, 2)
    else:
        p.setPen(QPen(QColor(theme.GADGET_BAND), 4))
        p.setBrush(Qt.NoBrush)
        p.drawArc(QRectF(-17, -18, 34, 38), 0, 180 * 16)
        for xx in (-19, 9):
            c.box(xx, -2, 11, 20, theme.GADGET_PAD, 5)
    p.restore()
