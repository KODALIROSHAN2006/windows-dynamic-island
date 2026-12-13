"""Deterministic, offline reference views for portfolio demos and visual checks."""

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPixmap

from . import theme
from .model import Place


def configure(island, view, headset=70, gadget="Headphones"):
    u = island
    u.demo_view = view
    u.media = {
        "title": "Night Drive",
        "artist": "Demo session",
        "source": "Demo",
        "length": 213,
        "playing": True,
        "position": 75,
        "at": u.now,
    }
    u.audio = {"device": gadget, "volume": 46, "muted": False}
    u.headset = (gadget, headset)
    u.lines = [
        (65, "Streetlights along the river"),
        (73, "The city rolls quietly by"),
        (82, "One more mile before the bridge"),
    ]
    u.bands = [0.22, 0.54, 0.83, 0.61, 0.30]
    u.art = QPixmap(128, 128)
    p = QPainter(u.art)
    g = QLinearGradient(QPointF(0, 0), QPointF(128, 128))
    g.setColorAt(0, QColor(theme.DEMO_DUSK))
    g.setColorAt(0.5, QColor(theme.DEMO_HORIZON))
    g.setColorAt(1, QColor(theme.DEMO_DAWN))
    p.fillRect(u.art.rect(), g)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(theme.DEMO_SUN))
    p.drawEllipse(64, 27, 27, 27)
    for i, h in enumerate([49, 38, 60, 44, 29, 45, 50, 36]):
        p.fillRect(i * 17, 128 - h, 15, h, QColor(theme.DEMO_SKYLINE))
    p.end()
    u.timer.start(90)
    u.pref.place = Place("Moscow", "Russia", 55.75, 37.62, 524901)
    u.report = {
        "current": {
            "temperature_2m": 12,
            "apparent_temperature": 10,
            "weather_code": 2,
            "wind_speed_10m": 3,
        },
        "hourly": {
            "time": [f"2026-01-01T{h}:00" for h in range(13, 19)],
            "temperature_2m": [12, 13, 12, 11, 11, 10],
            "weather_code": [2, 2, 3, 3, 2, 0],
        },
    }
    u.percent = 64
    u.message = {
        "Headset": (gadget, f"Connected  ·  {headset}%", None),
        "Charge": ("Charging   85%", "", None),
        "Focus": ("☾   Do Not Disturb on", "", None),
    }.get(view, ("Timer ready", "5 minutes", None))
    if view == "Place":
        u.go("Place")
    else:
        u.switch(view)
