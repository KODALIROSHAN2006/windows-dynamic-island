from __future__ import annotations

import bisect
import math
import time

from PySide6.QtCore import QDateTime, QLocale, QPointF, QRectF
from PySide6.QtGui import QColor, QFontMetricsF

from . import __version__, art, earbuds
from . import theme as t
from .components import BackButton, MenuRow, Picker, Slider, Surface
from .strings import LABELS as S
from .strings import MENU, OPTIONS, SKY, TITLE

SIZES = {
    "Idle": (126, 36),
    "IdleBig": (338, 136),
    "Menu": (314, 330),
    "Settings": (362, 238),
    "Look": (366, 284),
    "Shelf": (388, 238),
    "TimerSet": (284, 190),
    "Timer": (146, 38),
    "TimerBig": (326, 92),
    "Finished": (310, 76),
    "Quick": (340, 142),
    "Weather": (352, 208),
    "Place": (354, 372),
    "Qr": (298, 146),
    "Update": (344, 206),
    "Media": (224, 38),
    "MediaBig": (398, 262),
    "Volume": (254, 38),
    "Brightness": (254, 38),
    "Headset": (320, 64),
    "Toast": (326, 76),
    "Disconnected": (324, 68),
    "Notice": (322, 76),
    "Charge": (250, 42),
    "Focus": (228, 38),
    "Loading": (200, 40),
    "Network": (304, 60),
    "Audio": (320, 66),
}


def duration(value: float, full: bool = False) -> str:
    minutes, seconds = divmod(max(0, math.ceil(value)), 60)
    if minutes >= 60:
        return f"{minutes // 60}:{minutes % 60:02}:{seconds:02}"
    return f"{minutes:02}:{seconds:02}" if full else f"{minutes}:{seconds:02}"


def shift(age: float) -> float:
    return 6 * math.sin(16 * math.pi * age) if age % 1.5 < 0.5 else 0.0


def clock(c: Surface, small: bool) -> None:
    u = c.u
    now = QDateTime.currentDateTime()
    locale = QLocale(QLocale.Language.English)
    hour = now.time().hour()
    digits = f"{hour % 12 or 12}:{now.time().minute():02}"
    suffix = S["PM"] if hour >= 12 else S["AM"]
    main = c.font(19 if small else 48)
    little = c.font(11 if small else 20, False)
    spacing = QFontMetricsF(main).horizontalAdvance(digits) + (4 if small else 6)
    margin = (
        (126 if small else 222)
        - spacing
        - QFontMetricsF(little).horizontalAdvance(suffix)
    ) / 2
    for label, font, x in [(digits, main, margin), (suffix, little, margin + spacing)]:
        c.p.setFont(font)
        c.p.setPen(QColor(t.WHITE))
        c.p.drawText(QPointF(x, 25 if small else 68), label)
    if small:
        return
    c.text(
        locale.toString(now.date(), "dddd, d MMMM"),
        14,
        81,
        196,
        28,
        16,
        t.SECOND,
        fit=True,
    )
    e = u.engine
    row = e.forecast.get("current", {})
    temp = f"{round(row['temperature_2m'])}°" if row else "--°"
    size = 23
    width = QFontMetricsF(c.font(size)).horizontalAdvance(temp) + 3
    center = 272
    left = center - (width + 22) / 2
    c.text(temp, left, 9, width, 31, size, fit=True)
    c.glyph(
        art.sky(row.get("weather_code"), bool(row.get("is_day", 7 <= hour < 18))),
        left + width + 14,
        25,
        16,
        weather=True,
    )
    c.text(
        u.cfg.place.name if u.cfg.place else S["Local"], 219, 39, 106, 19, 13, t.SECOND
    )
    if c.hit("Weather", 218, 8, 106, 52):
        c.box(218, 8, 106, 52)
    if charge := e.system.get("charge"):
        plugged, level = charge
        c.glyph("battery-charging" if plugged else "battery", 247, 78, 24)
        c.text(f"{level}%", 264, 64, 55, 28, 15)
    if e.headset:
        name, pct = e.headset
        art.device(c.p, name, 247 if pct is not None else 272, 111, 0.55, 10)
        if pct is not None:
            c.text(f"{pct}%", 264, 97, 55, 28, 15)
    else:
        c.glyph("bluetooth-off", 272, 109, 20, t.SECOND)


def weather(c: Surface) -> None:
    u = c.u
    BackButton(c)
    c.text(S["Weather"], 50, 9, 138, 30, 16)
    c.button("Place", 206, 10, 132, 28, u.cfg.place.name if u.cfg.place else S["Local"])
    report = u.engine.forecast
    if not report.get("current"):
        c.text(S["Forecast" if report else "Waiting"], 18, 75, c.w - 36, 34)
        c.button("Try", 111, 135, 130, 34)
        return
    row = report["current"]
    name = art.sky(row["weather_code"], bool(row.get("is_day", 1)))
    c.glyph(
        name,
        56,
        87 + 2 * math.sin(time.monotonic() * 2) if u.motion else 87,
        68,
        weather=True,
    )
    c.text(f"{round(row['temperature_2m'])}°", 94, 53, 88, 60, 34, fit=True)
    c.text(SKY[name], 196, 50, 138, 24, 17, align="left")
    c.text(
        f"{S['Feels']} {round(row['apparent_temperature'])}°",
        196,
        74,
        140,
        21,
        13,
        t.SECOND,
        "left",
    )
    c.text(
        f"{S['Wind']} {row['wind_speed_10m']} m/s",
        196,
        95,
        140,
        21,
        13,
        t.SECOND,
        "left",
    )
    hourly = report.get("hourly", {})
    for i, stamp in enumerate(hourly.get("time", [])[1:6], 1):
        if i >= min(
            len(hourly.get("temperature_2m", [])), len(hourly.get("weather_code", []))
        ):
            break
        day = hourly.get("is_day", [])
        x = 13 + (i - 1) * 66
        c.text(stamp[-5:], x, 126, 62, 16, 11, t.SECOND)
        c.glyph(
            art.sky(
                hourly["weather_code"][i],
                bool(day[i]) if i < len(day) else 6 <= int(stamp[11:13]) < 18,
            ),
            x + 31,
            158,
            28,
            weather=True,
        )
        c.text(f"{round(hourly['temperature_2m'][i])}°", x, 174, 62, 20, 14)


def controls(c: Surface) -> None:
    u = c.u
    e = u.engine
    keys = [
        "Previous",
        "Pause" if e.media.get("playing") else "Play",
        "Next",
        "Unmute" if e.output.mute else "Mute",
        "dnd",
        "Menu",
    ]
    for idx, key in enumerate(keys):
        c.button(
            key,
            10 + 108 * (idx % 3),
            9 + 41 * (idx // 3),
            104,
            36,
            S["On" if u.cfg.dnd else "Off"] if key == "dnd" else S[key],
        )
    for key, level, x in [
        ("Brightness", e.light, 18),
        ("Volume", e.output.level, 184 if e.light is not None else 100),
    ]:
        if level is None:
            continue
        c.glyph(
            "sun"
            if key == "Brightness"
            else ("volume-x" if e.output.mute else "volume-2"),
            x + 8,
            113,
            18,
        )
        Slider(c, key, x + 31, 113, 68, level / 100)
        c.text(f"{level}%", x + 105, 99, 42, 28, 12)


def timer(c: Surface, view: str) -> None:
    u = c.u
    if view == "TimerSet":
        c.heading(S["TimerSet"])
        c.button("Subtract", 35, 48, 42, 36, icon="minus")
        c.text(f"{u.minutes}:00", 80, 44, 124, 40, 24)
        c.button("Add", 207, 48, 42, 36, icon="plus")
        for i, n in enumerate((5, 10, 15, 25, 45)):
            c.button(f"minute:{n}", 12 + i * 53, 94, 48, 34, str(n))
        c.button("Start", 35, 144, 214, 36)
        return
    if view == "Finished":
        age = time.monotonic() - u.finished
        if u.motion and not u.cfg.dnd:
            c.p.translate(shift(age), 0)
        art.ring(c.p, QRectF(19, 13, 50, 50), 1, t.DANGER)
        c.glyph("hourglass", 44, 38, 24, t.DANGER)
        c.box(41, 41, 6, 4, t.DANGER, 1)
        c.text(S["Finish"], 84, 12, 200, 30, 21, align="left")
        c.text(S["Dismiss"], 84, 42, 200, 20, 13, t.SECOND, "left")
        return
    remaining = u.timer.left()
    sec = remaining if u.motion else math.ceil(remaining)
    fraction = sec / max(1, u.timer.total)
    color = t.heat(sec)
    large = view == "TimerBig"
    paused = u.timer.end is None
    if large:
        c.button("Stop", 18, 18, 56, 56, " ")
        c.box(35, 35, 22, 22, t.AMBER, 5)
        c.hit("Toggle", 86, 18, 56, 56)
        c.box(86, 18, 56, 56, t.CARD, 28)
        c.glyph("play" if paused else "pause", 114, 46, 24, t.AMBER)
        c.box(158, 19, 2, 54, t.TRACK, 1)
    c.p.save()
    if paused:
        c.p.setOpacity(0.6)
    elif u.motion and sec <= 10:
        c.p.setOpacity(0.85 + 0.15 * math.cos(math.tau * sec))
    art.ring(
        c.p, QRectF(86, 18, 56, 56) if large else QRectF(10, 4, 30, 30), fraction, color
    )
    if not large:
        c.p.save()
        c.p.translate(25, 19)
        if u.motion:
            c.p.rotate(180 * min(0.0, (time.monotonic() - u.started) / 0.4 - 1))
        c.glyph("hourglass", 0, 0, 16, color)
        c.box(-2, -5, 4, 3 * fraction, color, 1)
        c.box(-2, 2 + 3 * fraction, 4, 3 * (1 - fraction), color, 1)
        c.p.restore()
    c.text(
        duration(remaining, large),
        174 if large else 52,
        0,
        133 if large else 78,
        c.h,
        42 if large else 21,
        color,
        fit=True,
    )
    c.p.restore()


def player(c: Surface, compact: bool) -> None:
    u = c.u
    e = u.engine
    m = e.media
    now = time.monotonic()
    position = e.clock.read(now)
    length = m.get("length") or 1.0
    elapsed = position - (e.delay if e.headset else 0.0)
    index = bisect.bisect_right(e.lines, elapsed, key=lambda line: line[0]) - 1
    title = m.get("title", "")
    if compact:
        if u.timer.total:
            c.button(
                "TimerBig", 225, 4, 73, 30, duration(u.timer.left()), color=t.AMBER
            )
        c.image(7, 5, 28, 28, u.cover)
        c.text(
            e.lines[index][1] if index >= 0 else title, 40, 4, 135, 30, 13, align="left"
        )
    else:
        c.box(9, 9, c.w - 18, 91, t.DEEP if "Glow" in u.cfg.background else t.CARD, 18)
        if u.cfg.background != "Glow":
            for i in range(52):
                y = (i * 113 + (now * 13 if u.motion else 0)) % 80
                c.box(
                    15 + (i * 73) % 360,
                    14 + y,
                    2,
                    6 if "Matrix" in u.cfg.background and i % 2 else 2,
                    t.TERTIARY,
                    1,
                )
        c.image(19, 17, 74, 74, u.cover)
        c.hit("Open", 19, 17, 74, 74)
        c.text(title, 105, 21, 214, 30, 19, align="left")
        c.text(m.get("artist", ""), 105, 52, 214, 24, 14, t.SECOND, "left")
        if e.headset and e.headset[1] is not None:
            c.text(f"{e.headset[1]}%", 328, 66, 46, 18, 12)
        for j in range(3):
            line = index - 1 + j
            if not 0 <= line < len(e.lines):
                continue
            start, text = e.lines[line]
            y = 106 + j * 22
            age = max(0.0, elapsed - start)
            offset = 0.0
            if j == 1 and u.motion:
                if u.cfg.transition == "Smooth":
                    c.p.setOpacity(min(1.0, age * 5))
                else:
                    offset = (
                        (9 if u.cfg.transition == "Wave" else 14)
                        * math.exp(-age * 9)
                        * math.cos(age * 12)
                    )
            c.text(
                text, 20, y + offset, 358, 22, 16 if j == 1 else 13, t.SECOND, "left"
            )
            if j == 1:
                end = e.lines[line + 1][0] if line + 1 < len(e.lines) else length
                c.p.save()
                c.p.setClipRect(
                    QRectF(
                        20,
                        y - 2,
                        min(358.0, QFontMetricsF(c.font(16)).horizontalAdvance(text))
                        * min(1.0, age / max(0.1, end - start)),
                        35,
                    )
                )
                c.text(text, 20, y + offset, 358, 22, 16, t.WHITE, "left")
                c.p.restore()
            c.p.setOpacity(1)
        c.text(duration(position), 10, 178, 50, 22, 12, t.SECOND)
        c.text(duration(length), 338, 178, 50, 22, 12, t.SECOND)
        Slider(c, "Seek", 65, 189, 268, position / length)
        if u.cfg.seek == "Lyrics":
            for stamp, _ in e.lines:
                if 0 < stamp < length:
                    c.box(65 + 268 * stamp / length, 187, 1, 4, t.BLACK)
        if QRectF(65, 176, 268, 26).contains(u.pointer):
            x = u.pointer.x()
            height = {"Lift": 8, "Magnifier": 11, "Wave": 7}.get(u.cfg.seek_hover, 8)
            c.box(x - 26, 152, 52, 25, t.CARD, 9)
            c.text(duration((x - 65) / 268 * length), x - 26, 152, 52, 25, 12)
            c.box(x - height, 189 - height, height * 2, height * 2, t.WHITE, height)
        c.button(
            "AppMute", 16, 210, 36, 38, icon="volume-x" if e.player.mute else "volume-2"
        )
        Slider(c, "AppVolume", 65, 229, 91, e.player.level / 100)
        for i, (key, glyph) in enumerate(
            [
                ("Previous", "skip-back"),
                ("Toggle", "pause" if m.get("playing") else "play"),
                ("Next", "skip-forward"),
            ]
        ):
            c.button(key, 197 + i * 61, 208, 54, 42, icon=glyph, color=t.WHITE)
    for i, v in enumerate(e.bands):
        bar_height = 4 if u.cfg.bars == "Dots" else max(4, 24 * v)
        c.box(
            (182 if compact else 333) + i * 6,
            (19 if compact else 47) - bar_height / 2,
            4,
            bar_height,
            t.BLUE,
            2,
        )


def notice(c: Surface, view: str) -> None:
    u = c.u
    e = u.engine
    note = e.notice
    if not note:
        return
    if view in ("Volume", "Brightness"):
        volume = view == "Volume"
        level = e.output.level if volume else e.light or 0
        symbol = ("volume-x" if e.output.mute else "volume-2") if volume else "sun"
        c.glyph(symbol, 25, 19)
        if volume:
            c.hit("Mute", 7, 5, 36, 28)
        c.box(49, 16, 138, 6, t.PRESS, 3)
        c.box(49, 16, 138 * level / 100, 6, t.WHITE, 3)
        c.text(f"{level}%", 195, 3, 48, 32, 13)
    elif view == "Headset" and e.headset:
        name, pct = e.headset
        low = pct is not None and pct <= 20
        buds = earbuds.matches(name)
        ink = t.DANGER if low else t.EARBUD_CHARGE if buds else t.ON
        age = max(0.0, time.monotonic() - note.start) if u.motion else 10.0
        if buds:
            earbuds.draw_device(c.p, earbuds.sheet(), age if u.motion else None, low)
        else:
            art.device(c.p, name, 39, 32, 1, age)
        c.text(name, 73, 11, 152, 23, 15, align="left")
        c.text(note.detail, 73, 35, 153, 18, 12, ink, "left", False)
        if pct is not None:
            c.text(f"{pct}%", 224, 13, 76, 24, 20, ink, "right")
            c.box(269, 41, 29, 8, t.TRACK, 3)
            progress = (
                1 - (1 - min(1.0, max(0.0, (age - 0.25) / 0.7))) ** 3
                if buds
                else min(1.0, age * 3)
            )
            c.box(270, 42, 27 * pct / 100 * progress, 6, ink, 2)
    elif view == "Disconnected":
        c.text(note.title, 18, 9, 190, 24, 14, align="left")
        c.text(note.detail, 18, 33, 190, 21, 12, t.SECOND, "left")
        if e.paused_source and e.paused_source == e.track:
            c.button("Resume", 214, 16, 96, 36)
    else:
        x = 78 if view == "Toast" else 16
        if view == "Toast":
            c.image(11, 10, 56, 56, u.cover)
        if note.detail and c.h >= 58:
            c.text(note.title, x, 8, c.w - x - 16, 26, 16, align="left")
            c.text(note.detail, x, 34, c.w - x - 16, 21, 13, t.SECOND, "left")
        else:
            c.text(
                (note.title + " " + note.detail).strip(),
                12,
                0,
                c.w - 24,
                c.h,
                14,
                fit=True,
            )


def shelf(c: Surface) -> None:
    u = c.u
    c.heading(S["Shelf"])
    if not u.shelf.items:
        c.box(10, 51, c.w - 20, 172, t.FILL, 16)
        c.glyph("layers", c.w / 2, 115, 32, t.SECOND)
        c.text(S["Empty"], 20, 145, c.w - 40, 26, 14, t.SECOND)
        return
    c.button("Clear", 286, 10, 90, 28)
    for j, item in enumerate(u.shelf.items):
        x = 12 + j % 5 * 74
        y = 51 + j // 5 * 89
        active = c.hit("tile:" + item.uid, x, y, 68, 82)
        c.box(x, y, 68, 82, t.PRESS if active else t.FILL, 14)
        if item.text:
            for i, line in enumerate(item.text.splitlines()[:2]):
                c.text(line, x + 6, y + 25 + 18 * i, 56, 18, 11)
        else:
            pix = u.thumbnail(item)
            if pix.isNull():
                c.glyph("file", x + 34, y + 32, 27)
            else:
                c.image(x + 6, y + 5, 56, 51, pix)
            c.text(item.name, x + 4, y + 57, 60, 18, 11, t.SECOND)
        c.button("remove:" + item.uid, x + 45, y + 2, 21, 21, icon="x", color=t.WHITE)


def render(c: Surface, view: str) -> None:
    u = c.u
    cfg = u.cfg
    e = u.engine
    if view == "Menu":
        c.text(TITLE, 22, 8, 260, 33, 17, align="left")
        for index, (key, (label, glyph)) in enumerate(MENU.items()):
            value = str(len(u.shelf.items)) if key == "Shelf" else ""
            MenuRow(c, key, index, label, glyph, value)
    elif view == "Settings":
        for i, (key, glyph, value) in enumerate(
            [
                ("dnd", "moon", ""),
                ("Look", "paintbrush", ""),
                ("Transition", "music", cfg.transition),
                ("Update", "download", __version__),
            ]
        ):
            MenuRow(c, key, i, S[key], glyph, value)
        c.heading(S[view])
    elif view == "Look":
        c.heading(S[view])
        for i, (key, lo, hi, unit) in enumerate(
            [("scale", 85, 130, "%"), ("gap", 0, 24, " px")]
        ):
            y = 68 + 46 * i
            n = getattr(cfg, key)
            c.text(S[key], 22, y - 21, 113, 42, 14, align="left")
            Slider(c, key, 143, y, 136, (n - lo) / (hi - lo))
            c.text(str(n) + unit, 292, y - 20, 53, 40, 13, t.SECOND, "right")
        for n, code in enumerate(("bars", "progress", "background")):
            MenuRow(c, "pick:" + code, n + 2, S[code], value=u.choice(code))
    elif view == "Picker":
        Picker(
            c,
            S["Transition" if u.picker == "transition" else u.picker],
            OPTIONS[u.picker],
            u.choice(u.picker),
        )
    elif view == "Place":
        c.heading(S["Place"])
        for idx, place in enumerate(e.results[:5]):
            MenuRow(c, "city:" + str(idx), idx + 1, place.name, value=place.region)
        if not e.results:
            c.text(
                S["NoMatch"] if u.input.text() else S["Search"],
                16,
                120,
                322,
                36,
                14,
                t.SECOND,
            )
        c.button("Automatic", 14, 326, 155, 34)
        c.button("Location", 178, 326, 162, 34)
    elif view == "Qr":
        c.heading(S[view])
        for index, key in enumerate(("Screen", "Region")):
            MenuRow(c, key, index, S[key], "scan-line")
    elif view == "Update":
        c.heading(S[view])
        state = e.update
        action = "Upgrade" if "asset" in state else "Try"
        text = (
            S["Latest"]
            if state.get("current")
            else S["Failed"]
            if state.get("error")
            else S["Available"]
            if state
            else S["Check"]
        )
        c.text(text, 18, 53, c.w - 36, 27, 16)
        c.text(state.get("tag_name", __version__), 20, 81, c.w - 40, 24, 14, t.SECOND)
        c.text(
            state.get("notes", "").splitlines()[0] if state.get("notes") else "",
            18,
            105,
            c.w - 36,
            26,
            12,
            t.SECOND,
        )
        if e.progress >= 0:
            c.text(f"{S['Download']} {e.progress}%", 15, 144, c.w - 30, 38)
        elif state:
            c.button(action, 55, 146, c.w - 110, 40)
    elif view in ("Idle", "IdleBig"):
        clock(c, view == "Idle")
    elif view in ("Timer", "TimerSet", "TimerBig", "Finished"):
        timer(c, view)
    elif view == "Quick":
        controls(c)
    elif view == "Weather":
        weather(c)
    elif view in ("Media", "MediaBig"):
        player(c, view == "Media")
    elif view == "Shelf":
        shelf(c)
    else:
        notice(c, view)
    c.finish()
