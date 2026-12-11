"""Views use a shared coordinate system for drawing, hit testing and keyboard navigation."""

import math
from datetime import datetime

from PySide6.QtCore import QDate, QLocale, Qt, QRectF
from PySide6.QtGui import QColor

from . import __version__, lyrics, motion, windows
from .model import duration
from .paint import AMBER, BLUE, DIM, GREEN, RED, WHITE
from .weather import sky


def draw(u, c):
    name = u.view
    if name in ("Idle", "IdleBig"):
        clock(u, c)
    elif name in ("Timer", "TimerBig", "TimerSet"):
        timer(u, c)
    elif name in ("Media", "Toast", "MediaBig"):
        player(u, c)
    elif name in ("Record", "RecordSet", "RecordBig"):
        record(u, c)
    elif name == "Menu":
        menu(u, c)
    elif name == "Settings":
        settings(u, c)
    elif name == "Look":
        appearance(u, c)
    elif name == "Lyrics":
        lyric_settings(u, c)
    elif name == "Weather":
        weather(u, c)
    elif name == "Place":
        places(u, c)
    elif name == "Shelf":
        shelf(u, c)
    elif name == "Qr":
        c.header("Screen QR code")
        c.row(31, "All screens", lambda: u.scan(False), "›", "▣", 32)
        c.row(63, "Select area", lambda: u.scan(True), "›", "⌗", 32)
    elif name in ("Update", "Loading"):
        u.draw_update(c)
    else:
        notice(u, c)


def clock(u, c):
    time = datetime.now().strftime("%H:%M")
    if u.view == "Idle":
        c.text(0, 0, c.w, c.h, time, 15, WHITE, True, "center")
        return
    c.text(22, 12, 190, 66, time, 49, WHITE, True)
    date = QLocale(QLocale.English).toString(QDate.currentDate(), "dddd, d MMMM")
    c.text(23, 78, 211, 23, date + ("   ☾" if u.system.get("focus") else ""), 13, DIM)
    level = "Muted" if u.audio.get("muted") else str(u.audio.get("volume", "–")) + "%"
    c.text(220, 27, 81, 22, "◖  " + level, 13, WHITE, True, "right")
    if u.headset:
        c.text(
            209, 51, 92, 21, "♧  " + str(u.headset[1]) + "%", 12, DIM, False, "right"
        )
    if u.pref.weather:
        val = (
            str(round(u.report["current"]["temperature_2m"])) + "°"
            if u.report
            else "Weather"
        )
        c.text(214, 78, 88, 22, "☁  " + val, 12, DIM, False, "right")
        c.hit(212, 75, 92, 29, "Weather", lambda: u.go("Weather"))


def menu(u, c):
    c.header("Dynamic Island", None)
    items = [
        (
            "Timer",
            u.timer_page,
            "◴",
            duration(u.timer.remaining) if u.timer.total else "›",
        ),
        ("OBS recording", u.record_page, "⦿", "●" if u.obs.get("active") else "›"),
        ("File shelf", "Shelf", "▱", str(len(u.pref.shelf)) if u.pref.shelf else "›"),
    ]
    if u.pref.weather:
        items.append(("Weather", "Weather", "☁", "›"))
    items += [
        ("Screen QR code", "Qr", "⌗", "›"),
        ("Settings", "Settings", "⚙", "›"),
        ("Appearance", "Look", "◐", "›"),
        ("Quit island", None, "⏻", ""),
    ]
    for i, (label, target, icon, value) in enumerate(items):
        c.row(
            31 + i * 40,
            label,
            lambda dest=target: u.go(dest) if dest else u.close(),
            value,
            icon,
            40,
            RED if target is None else WHITE,
        )


def settings(u, c):
    c.header("Settings")
    c.row(
        32, "Lyrics", lambda: u.change("lyrics", not u.pref.lyrics), u.pref.lyrics, "♫"
    )
    for i, (key, label, icon) in enumerate(
        [
            ("rim", "Colored rim", "◌"),
            ("app_volume", "App volume in player", "◖"),
            ("network", "Network notifications", "⌁"),
            ("weather", "Weather", "☁"),
            ("fullscreen", "Hide in fullscreen", "⛶"),
        ]
    ):
        c.row(
            68 + i * 36,
            label,
            lambda k=key: u.change(k, not getattr(u.pref, k)),
            getattr(u.pref, key),
            icon,
        )
    c.row(248, "Start with Windows", u.toggle_startup, u.autostart, "⊞")
    c.row(284, "Lyric settings", lambda: u.go("Lyrics"), "›", "♫")
    c.row(
        320,
        "Software update",
        lambda: u.go("Update"),
        u.release.get("tag_name", __version__) + "   ›",
        "↓",
    )


def lyric_settings(u, c):
    c.header("Lyrics", "Settings")
    for i, (key, label) in enumerate(
        [
            ("lyrics", "Show lyrics"),
            ("effects", "Line effects"),
            ("parting", "Letters follow pointer"),
        ]
    ):
        c.row(
            32 + i * 36,
            label,
            lambda k=key: u.change(k, not getattr(u.pref, k)),
            getattr(u.pref, key),
        )
    c.row(
        140,
        "At the cursor",
        lambda: u.cycle("cursor", ["Off", "Column", "Line"]),
        u.pref.cursor,
    )
    c.text(20, 184, 300, 22, "LYRIC SOURCES", 10, DIM, True)
    for i, s in enumerate(lyrics.SOURCES):
        col, row = i % 3, i // 3
        c.button(
            18 + col * 105,
            215 + row * 36,
            98,
            30,
            s,
            lambda s=s: u.source_toggle(s),
            color="#454549" if s in u.pref.sources else "#19191b",
            size=12,
        )


LOOK = [
    ("bars", "Equalizer", ["Bars", "Dots"]),
    ("seek", "Track progress", ["Continuous", "Lyrics"]),
    ("seek_hover", "Seek preview", ["Magnifier", "Lift", "Wave"]),
    ("background", "Player background", ["Glow", "Matrix", "Stars", "Matrix + Stars"]),
    ("transition", "Lyric transition", ["Smooth", "Wave", "Drum"]),
    ("hover", "Button hover", ["Disc", "Magnet", "Flow"]),
]
COLORS = {
    "Artwork": "#cccccc",
    "White": "#ffffff",
    "Red": "#ff5d56",
    "Orange": "#ff9b32",
    "Yellow": "#f5d334",
    "Green": "#74d25b",
    "Teal": "#55cfc7",
    "Blue": "#4998ff",
    "Violet": "#b28bff",
    "Pink": "#fa76b1",
}


def appearance(u, c):
    c.header("Appearance")
    for i, (key, label, low, high, suffix) in enumerate(
        [("scale", "Island size", 85, 130, "%"), ("gap", "Top gap", 0, 24, " px")]
    ):
        y = 32 + i * 35
        c.text(19, y, 110, 32, label, 14, WHITE, True)
        value = getattr(u.pref, key)
        x, w = 149, 96
        c.box(x, y + 15, w, 3, "#444449", 2)
        xx = x + (value - low) * w / (high - low)
        c.box(x, y + 15, xx - x, 3, WHITE, 2)
        c.box(xx - 6, y + 10, 12, 12, WHITE, 6)
        c.text(249, y, c.w - 272, 32, str(value) + suffix, 14, DIM, False, "right")
        c.hit(x - 10, y, w + 20, 32, label, lambda k=key: u.set_slider(k))
    c.row(
        102,
        "Frosted glass",
        lambda: u.change("glass", not u.pref.glass),
        u.pref.glass,
        height=34,
    )
    y = 137
    for key, label, values in LOOK:
        tiles = key in ("background", "transition", "hover")
        choose = (
            (lambda k=key: u.toggle_tiles(k))
            if tiles
            else (lambda k=key, v=values: u.cycle(k, v))
        )
        c.row(y, label, choose, getattr(u.pref, key) + "   ›", height=34)
        y += 34
        if u.look_tiles == key:
            width = (c.w - 34) / len(values)
            for i, value in enumerate(values):
                x = 17 + i * width
                selected = getattr(u.pref, key) == value
                c.box(x, y, width - 4, 55, "#424249" if selected else "#19191c", 10)
                if key == "background":
                    if "Matrix" in value or "Stars" in value:
                        for point in range(19):
                            xx = (
                                point * 23 + u.now * (2 if "Stars" in value else 0)
                            ) % (width - 15)
                            yy = (point * 13) % 22
                            c.box(x + 6 + xx, y + 5 + yy, 2, 2, BLUE, 1)
                    else:
                        for n in range(5):
                            c.box(
                                x + width / 2 - 14 + n * 2,
                                y + 5 + n * 2,
                                26 - n * 4,
                                26 - n * 4,
                                QColor(133, 155, 188, 30 + n * 9),
                                13 - n * 2,
                            )
                elif key == "transition":
                    for j, ch in enumerate("Lyrics"):
                        wave = math.sin(u.now * 4 + (j * 0.6 if value == "Wave" else 0))
                        c.text(
                            x + 10 + j * 10,
                            y + 4 + (wave * 3 if value != "Smooth" else 0),
                            13,
                            23,
                            ch,
                            13,
                            WHITE,
                            True,
                        )
                else:
                    offset = math.sin(u.now * 3) * 6
                    c.box(
                        x + width / 2 - 10 + offset,
                        y + 7,
                        20 if value != "Flow" else 26,
                        20,
                        BLUE,
                        10,
                    )
                c.text(x + 2, y + 32, width - 8, 20, value, 10, WHITE, False, "center")
                c.hit(x, y, width - 4, 55, value, lambda k=key, v=value: u.change(k, v))
            y += 61
    c.text(20, y + 3, 180, 25, "Accent color", 14, WHITE, True)
    c.text(171, y + 3, c.w - 194, 25, u.pref.accent, 12, DIM, False, "right")
    for i, (name, color) in enumerate(COLORS.items()):
        x = 21 + i * 32
        if u.pref.accent == name:
            c.box(x - 3, y + 39, 22, 22, WHITE, 11)
        c.box(x, y + 42, 16, 16, color, 8)
        c.hit(x - 6, y + 35, 28, 30, name, lambda n=name: u.change("accent", n))


def timer(u, c):
    remain = u.timer.remaining
    color = RED if 0 < remain <= 10 else AMBER
    urgent = 0 < remain <= 10 and u.timer.deadline is not None
    pulse = max(0, math.sin((u.timer.deadline - u.now) * math.tau)) if urgent else 0
    if u.view == "TimerSet":
        c.header("Timer")
        c.button(19, 46, 35, 36, "−", lambda: u.minutes_by(-1), tip="Subtract a minute")
        c.text(56, 34, 188, 60, f"{u.minutes}:00", 38, WHITE, True, "center")
        c.button(246, 46, 35, 36, "+", lambda: u.minutes_by(1), tip="Add a minute")
        for i, n in enumerate([5, 10, 15, 25, 45]):
            c.button(
                14 + i * 55,
                98,
                51,
                27,
                f"{n} min",
                lambda v=n: u.set_minutes(v),
                color="#444448" if u.minutes == n else "#202023",
                size=11,
            )
        c.button(
            15,
            140,
            270,
            35,
            "Start",
            lambda: u.start_timer(u.minutes * 60),
            color=AMBER,
            ink="#201001",
        )
    elif u.view == "Timer":
        c.ring(
            16 - pulse,
            8 - pulse,
            18 + 2 * pulse,
            remain / max(1, u.timer.total),
            color,
            2,
        )
        c.text(44, 0, 75, 34, duration(remain), 17, color, True, "right")
    else:
        c.button(18, 23, 45, 45, "■", u.stop_timer, tip="Stop timer", ink=color)
        c.button(
            70,
            23,
            45,
            45,
            "Ⅱ" if u.timer.deadline is not None else "▶",
            u.timer.toggle,
            tip="Pause or resume timer",
            ink=color,
        )
        c.ring(69, 22, 47, remain / max(1, u.timer.total), color)
        c.text(
            123,
            9,
            181,
            20,
            f"Timer · {duration(u.timer.total)}",
            12,
            color,
            True,
            "right",
        )
        c.text(
            125,
            29,
            182,
            48,
            duration(remain),
            36 + round(2 * pulse),
            color,
            True,
            "right",
        )


def record(u, c):
    active = u.obs.get("active", False)
    paused = u.obs.get("paused", False)
    ink = AMBER if paused else RED
    elapsed = duration(u.obs.get("seconds", 0))
    if u.view == "Record":
        c.text(15, 0, 104, 34, "●     " + elapsed, 17, ink, True, "center")
    elif active:
        c.button(
            14,
            27,
            40,
            40,
            "■",
            lambda: u.obs_action("stop"),
            tip="Stop recording",
            ink=ink,
        )
        c.button(
            60,
            27,
            40,
            40,
            "▶" if paused else "Ⅱ",
            lambda: u.obs_action("resume" if paused else "pause"),
            tip="Pause or resume recording",
            ink=ink,
        )
        c.text(
            105, 9, 212, 23, u.obs.get("scene", "Recording"), 12, DIM, False, "right"
        )
        c.text(111, 30, 206, 39, elapsed, 30, ink, True, "right")
        c.text(
            109,
            66,
            207,
            18,
            f"{u.obs.get('size', 0) / 1048576:.1f} MB",
            11,
            DIM,
            False,
            "right",
        )
    else:
        c.header("OBS recording")
        if u.obs.get("available"):
            c.button(
                18,
                36,
                c.w - 36,
                38,
                "Start recording",
                lambda: u.obs_action("start"),
                color=RED,
                ink="#1b0000",
            )
        else:
            c.text(20, 29, c.w - 40, 23, "Waiting for OBS Studio", 16, WHITE, True)
            c.text(
                20, 54, c.w - 40, 20, "Enable its WebSocket server in Tools.", 12, DIM
            )


def player(u, c):
    m = u.media
    index, lines, progress = u.current_lyric()
    title = m.get("title", "Media")
    if u.view in ("Media", "Toast"):
        big = u.view == "Toast"
        size = 44 if big else 22
        c.cover(12 if big else 7, (c.h - size) / 2, size)
        left = size + (24 if big else 16)
        value = lines[1] if (lines[1] and not big) else title
        if not big and lines[1]:
            motion.line(c, left, 5, c.w - left - 44, value, 13, progress)
        else:
            c.text(
                left,
                8 if big else 0,
                c.w - left - 44,
                28 if big else c.h,
                value,
                16 if big else 13,
                WHITE,
                True,
            )
        if big:
            c.text(left, 34, c.w - left - 45, 24, m.get("artist", ""), 13, DIM)
        c.spectrum(c.w - 34, (c.h - 21) / 2, 21, 21)
        return
    c.backdrop()
    size = 64 * u.cover_scale
    c.cover(20 + (64 - size) / 2, 20 + (64 - size) / 2, size)
    c.hit(
        17,
        16,
        70,
        72,
        "Open media app",
        lambda: windows.open_source(m["source"], m.get("title", "")),
    )
    c.text(98, 24, 210, 27, title, 18, WHITE, True)
    c.text(98, 50, 210, 21, m.get("artist", ""), 13, DIM)
    c.spectrum(c.w - 59, 36, 37, 28)
    if u.lines and u.pref.lyrics:
        for i, line in enumerate(lines):
            y = 91 + i * 23
            dots = "• " * max(1, 3 - int(progress * 3))
            val = line or (dots.strip() if i == 1 else "")
            motion.line(
                c,
                21,
                y,
                c.w - 42,
                val,
                16 if i == 1 or not u.pref.effects else 13,
                progress,
                i == 1,
            )
    y = c.h - 66
    pos = u.position()
    length = m.get("length", 0)
    c.text(18, y, 40, 18, duration(pos), 10, DIM)
    c.text(c.w - 59, y, 41, 18, "−" + duration(length - pos), 10, DIM, False, "right")
    x, w = 61, c.w - 122
    c.box(x, y + 7, w, 4, "#4a4a4e", 2)
    c.box(x, y + 7, min(w, w * pos / max(1, length)), 4, WHITE, 2)
    if u.pref.seek == "Lyrics" and length:
        for at, _ in u.lines:
            if 0 < at < length:
                c.box(x + w * at / length, y + 6, 2, 6, "#101010", 1)
    if c.hit(x, y - 5, w, 26, "Seek", u.seek):
        fraction = max(0, min(1, (u.pointer.x() - x) / w))
        c.text(x, y - 24, w, 21, duration(length * fraction), 12, WHITE, True, "center")
        radius = {"Magnifier": 6, "Wave": 4, "Lift": 3}[u.pref.seek_hover]
        c.box(
            u.pointer.x() - radius,
            y + 8 - radius,
            radius * 2,
            radius * 2,
            WHITE,
            radius,
        )
    for i, (action, tip) in enumerate(
        [
            ("previous", "Previous track"),
            ("toggle", "Play or pause"),
            ("next", "Next track"),
        ]
    ):
        c.transport(c.w / 2 - 86 + i * 62, action, tip)
    if u.volume_hint[0] > u.now:
        c.text(19, c.h - 41, 78, 27, f"{u.volume_hint[1]}%", 12, DIM)
    if u.headset:
        c.text(c.w - 80, c.h - 41, 59, 27, f"{u.headset[1]}%", 12, DIM, False, "right")


def weather(u, c):
    c.header("Weather")
    chosen = u.pref.place.name if u.pref.place else "Automatic location"
    c.button(
        148,
        7,
        172,
        23,
        chosen + "  ›",
        lambda: u.go("Place"),
        tip="Choose location",
        size=11,
    )
    if u.report:
        now = u.report["current"]
        c.text(20, 36, 117, 62, f"{round(now['temperature_2m'])}°", 45, WHITE, True)
        c.text(137, 36, 181, 23, sky(now["weather_code"]), 17, WHITE, True)
        c.text(
            137,
            61,
            184,
            19,
            f"Feels like {round(now['apparent_temperature'])}°",
            13,
            DIM,
        )
        c.text(137, 81, 184, 20, f"Wind {round(now['wind_speed_10m'])} m/s", 12, DIM)
        h = u.report["hourly"]
        for i, stamp in enumerate(h["time"][1:6], 1):
            x = 14 + (i - 1) * 63
            c.text(x, 109, 60, 19, stamp[-5:], 11, DIM, False, "center")
            c.text(x, 129, 60, 18, sky(h["weather_code"][i]), 10, DIM, False, "center")
            c.text(
                x,
                149,
                60,
                25,
                f"{round(h['temperature_2m'][i])}°",
                18,
                WHITE,
                True,
                "center",
            )
    else:
        c.text(22, 42, c.w - 44, 30, u.weather_msg, 17, WHITE, True)
        c.row(84, "Choose a city", lambda: u.go("Place"))
        c.row(122, "Windows location settings", u.location_settings)


def places(u, c):
    c.header("Location", "Weather")
    c.row(
        72,
        "Use Windows location",
        lambda: u.pick(None),
        "✓" if not u.pref.place else "",
    )
    for i, p in enumerate(u.search.results):
        y = 111 + i * 44
        hover = c.hit(
            12, y, c.w - 24, 43, p.name + ", " + p.region, lambda place=p: u.pick(place)
        )
        if hover or u.place_row == i:
            c.box(12, y, c.w - 24, 43, "#222225", 10)
        c.text(21, y + 1, c.w - 42, 22, p.name, 14, WHITE, True)
        c.text(21, y + 22, c.w - 42, 17, p.region, 11, DIM)
    if not u.search.results:
        c.text(21, 115, c.w - 42, 24, u.place_msg, 12, DIM)


def shelf(u, c):
    from pathlib import Path

    c.header("File shelf")
    c.button(c.w - 52, 9, 33, 24, "+", u.pick_files, tip="Add files")
    if not u.pref.shelf:
        c.button(
            15,
            44,
            c.w - 30,
            70,
            "Drop files here or choose files",
            u.pick_files,
            color="#171719",
        )
        return
    for i, path in enumerate(u.pref.shelf[u.shelf_offset : u.shelf_offset + 5]):
        x = 14 + i * 71
        pix = u.tile_image(path)
        if pix and not pix.isNull():
            c.p.drawPixmap(QRectF(x + 11, 44, 43, 43), pix, QRectF(pix.rect()))
        c.text(x, 91, 67, 29, Path(path).name, 11, WHITE, False, "center")
        c.hit(x, 42, 65, 80, path, lambda p=path: u.open_file(p))
        c.button(
            x + 47,
            33,
            18,
            18,
            "×",
            lambda p=path: u.remove_file(p),
            tip="Remove " + Path(path).name,
            size=12,
        )


def notice(u, c):
    title, detail = u.message[:2]
    if u.view == "Volume":
        pct = u.audio.get("volume", 0)
        c.speaker(16, 17, pct, u.audio.get("muted", False))
        c.box(46, 14, 147, 6, "#38383b", 3)
        c.box(46, 14, 147 * pct / 100 if not u.audio.get("muted") else 0, 6, WHITE, 3)
        c.text(
            195,
            0,
            42,
            34,
            "Off" if u.audio.get("muted") else str(pct),
            13,
            WHITE,
            True,
            "right",
        )
    elif u.view == "Headset" and u.headset:
        device, percent = u.headset
        low = percent <= 20
        ink = RED if low else GREEN
        age = max(0, u.now - u.changed)
        p = c.p
        p.save()
        p.translate(39, 32 - 20 * math.exp(-age * 9))
        p.rotate(26 * math.cos(age * 15) * math.exp(-age * 4))
        if "speaker" in device.lower():
            c.box(-15, -20, 30, 40, "#a4abb3", 8)
            for yy in (-10, 6):
                c.box(-7, yy, 14, 14, "#30353c", 7)
        elif any(k in device.lower() for k in ("bud", "airpod", "in-ear")):
            for xx in (-15, 3):
                c.box(xx, -13, 14, 18, WHITE, 7)
                c.box(xx + 7, 0, 6, 16, "#c4c6cb", 3)
                c.box(xx + 2, -9, 7, 5, "#414146", 2)
        else:
            from PySide6.QtGui import QPen

            p.setPen(QPen(QColor("#c9cdd3"), 4))
            p.setBrush(Qt.NoBrush)
            p.drawArc(QRectF(-17, -18, 34, 38), 0, 180 * 16)
            for xx in (-19, 9):
                c.box(xx, -2, 11, 20, "#969da8", 5)
        p.restore()
        c.text(73, 11, 152, 23, device, 15, WHITE, True)
        c.text(73, 35, 153, 18, "Low battery" if low else "Connected", 12, ink)
        c.text(224, 13, 76, 24, f"{percent}%", 20, ink, True, "right")
        c.box(269, 41, 29, 8, "#424249", 3)
        c.box(270, 42, min(27, 27 * percent / 100) * min(1, age * 3), 6, ink, 2)
    elif u.view in ("Focus", "Charge"):
        c.text(
            14,
            0,
            c.w - 28,
            34,
            title,
            14,
            GREEN if u.view == "Charge" else "#b9a3ff",
            True,
            "center",
        )
    else:
        symbol = "◴" if u.ringing else "♧" if u.view == "Headset" else "●"
        ink = RED if u.ringing else BLUE
        c.box(14, 12, 40, 40, "#202127", 14)
        c.text(14, 12, 40, 40, symbol, 22, ink, True, "center")
        c.text(66, 8, c.w - 84, 26, title, 16, WHITE, True)
        c.text(66, 34, c.w - 84, 21, detail, 12, DIM)
