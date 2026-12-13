"""Views use a shared coordinate system for drawing, hit testing and keyboard navigation."""

import math

from PySide6.QtCore import QDate, QLocale, QRectF, QTime
from PySide6.QtGui import QColor

from . import __version__, gadget, motion, theme, timer_ui, windows
from .menu_icon import MenuRow, status_art
from .model import PROGRESS, TRANSITIONS, duration
from .theme import ACCENT, AMBER, DIM, GREEN, RED, WHITE
from .weather import sky
from .weather_icons import icon_for, night


def privacy_status(u, c):
    active = [(names, color) for names, color in zip(u.privacy, (theme.AMBER, GREEN)) if names]
    if not active:
        return
    if u.view in ("Idle", "Media", "Timer"):
        c.w -= 24
        for i, (_, color) in enumerate(active):
            c.box(c.w - 4 + 10 * i, 14, 6, 6, color, 3)
    elif u.view in ("IdleBig", "MediaBig", "TimerBig"):
        c.h -= 24
        width = (c.w - 44) / len(active)
        for i, (names, color) in enumerate(active):
            x = 22 + width * i
            c.box(x, c.h + 3, 7, 7, color, 4)
            c.text(x + 12, c.h - 3, width - 14, 19, ", ".join(names), 12, WHITE)


def draw(u, c):
    privacy_status(u, c)
    name = u.view
    if name in ("Idle", "IdleBig"):
        clock(u, c)
    elif name in ("Timer", "TimerBig", "TimerSet"):
        timer(u, c)
    elif name in ("Media", "Toast", "MediaBig"):
        player(u, c)
    elif name == "Menu":
        menu(u, c)
    elif name == "Quick":
        quick(u, c)
    elif name == "Settings":
        settings(u, c)
    elif name == "Look":
        appearance(u, c)
    elif name == "Weather":
        weather(u, c)
    elif name == "Place":
        places(u, c)
    elif name == "Shelf":
        shelf(u, c)
    elif name == "Qr":
        c.header("Screen QR Code")
        c.row(36, "All screens", lambda: u.scan(False), "›", "▣", 44)
        c.row(82, "Select area", lambda: u.scan(True), "›", "⌗", 44)
    elif name in ("Update", "Loading"):
        u.draw_update(c)
    else:
        notice(u, c)


def clock(u, c):
    locale = QLocale(QLocale.English)
    digits, period = locale.toString(QTime.currentTime(), "h:mm AP").split()
    if u.view == "Idle":
        c.clock_time(digits, period, 24, compact=True)
        return
    c.clock_time(digits, period, 59)
    date = locale.toString(QDate.currentDate(), "dddd, d MMMM")
    c.text(23, 82, 191, 24, date, 15, DIM)
    if u.pref.weather:
        current = (u.report or {}).get("current")
        city = u.pref.place.name if u.pref.place else (u.report or {}).get("city", "")
        if current:
            c.weather_line(
                263, 21,
                f"{round(current['temperature_2m'])}°",
                icon_for(current["weather_code"], night(u.report, current.get("time"))),
            )
        else:
            c.weather_line(263, 21, "--°", icon_for(None, False))
        c.text(216, 33, 94, 20, city or "Local weather", 14, DIM, False, "center")
        c.hit(214, 4, 96, 51, "Weather", lambda: u.go("Weather"))
    if charge := u.system.get("charge"):
        c.battery(224, 65 if u.pref.weather else 33, charge)
    c.bluetooth_status(224, 101 if u.pref.weather else 84, u.headset)


def menu_rows(u) -> list[MenuRow]:
    icons = u.menu_icons
    rows = [
        MenuRow(icons["timer"], "Timer", duration(u.timer.remaining) if u.timer.total else "›", u.timer_page),
        MenuRow(icons["shelf"], "File Shelf", str(len(u.cards)) if u.cards else "›", "Shelf"),
    ]
    if u.pref.weather:
        rows.append(MenuRow(icons["weather"], "Weather", "›", "Weather"))
    return rows + [
        MenuRow(icons["qr"], "Screen QR Code", "›", "Qr"),
        MenuRow(icons["settings"], "Settings", "›", "Settings"),
        MenuRow(icons["quit"], "Quit Island", "", None, True),
    ]


def menu(u, c):
    c.header("Dynamic Island", None)
    for index, row in enumerate(menu_rows(u)):
        row.draw(c, index)


SETTINGS_HEIGHT = 232


def settings(u, c):
    if u.transition_picker:
        c.header("Lyric transition", "Settings")
        for i, style in enumerate(TRANSITIONS):
            selected = u.pref.transition == style
            c.button(theme.INSET, 44 + i * 60, c.w - 2 * theme.INSET, 55, style,
                     lambda value=style: u.change("transition", value),
                     selected=selected, color=theme.FILL_STRONG if selected else theme.FILL,
                     ink=ACCENT if selected else WHITE)
        return
    c.header("Settings")
    c.row(36, "Do Not Disturb", lambda: u.change("dnd", not u.pref.dnd), u.pref.dnd, "☾", 44)
    c.row(82, "Appearance", lambda: u.go("Look"), "›", "paintbrush", 44)
    c.row(128, "Lyric transition", u.pick_transition, u.pref.transition + "  ›", "♫", 44)
    version = u.release.get("tag_name", __version__)
    c.row(174, "Software update", lambda: u.go("Update"), version + "  ›", "↓", 44)


def quick(u, c):
    playing = u.media.get("playing", False)
    mute = "Unmute" if u.volume_state().get("muted") else "Mute"
    buttons = (
        ("Previous", lambda: u.media_action("previous")),
        ("Pause" if playing else "Play", lambda: u.media_action("toggle")),
        ("Next", lambda: u.media_action("next")),
        (mute, u.set_volume),
        ("DND on" if u.pref.dnd else "DND off", lambda: u.change("dnd", not u.pref.dnd)),
        ("Menu", lambda: u.go("Menu")),
    )
    width = (c.w - 2 * theme.INSET - 16) / 3
    for i, (label, action) in enumerate(buttons):
        x = theme.INSET + (i % 3) * (width + 8)
        y = theme.INSET + (i // 3) * 42
        c.button(x, y, width, 34, label, action, size=13)
        if i == 1:
            timer_ui.symbol("pause" if playing else "play", ACCENT).render(
                c.p, QRectF(x + 14, y + 10, 14, 14)
            )
    if u.brightness is not None:
        brightness_controls(u, c, quick=True)
    volume_controls(u, c, quick=True)
    u.quick_controls.sync(u)


LOOK = [
    ("bars", "Equalizer", ["Bars", "Dots"]),
    ("progress", "Progress style", PROGRESS),
    ("background", "Player background", ["Glow", "Matrix", "Stars", "Matrix + Stars"]),
]


def appearance(u, c):
    c.header("Appearance", "Settings")
    for i, (key, label, low, high, suffix) in enumerate(
        [("scale", "Island size", 85, 130, "%"), ("gap", "Top gap", 0, 24, " px")]
    ):
        y = 36 + i * 46
        hover = c.hit(theme.INSET, y, c.w - 2 * theme.INSET, 44, label, lambda k=key: u.set_slider(k) if 137 <= u.pointer.x() <= 257 else None)
        c.row_background(y, label, 44, hover)
        y += 6
        c.text(19, y, 110, 32, label, 14, WHITE, True)
        value = getattr(u.pref, key)
        x, w = 149, 96
        c.box(x, y + 14, w, 4, theme.TERTIARY, 2)
        xx = x + (value - low) * w / (high - low)
        c.box(x, y + 14, xx - x, 4, ACCENT, 2)
        c.thumb(xx, y + 16)
        c.text(249, y, c.w - 272, 32, str(value) + suffix, 14, DIM, False, "right")
    y = 128
    for key, label, values in LOOK:
        tiles = key == "background"
        choose = (
            (lambda k=key: u.toggle_tiles(k))
            if tiles
            else (lambda k=key, v=values: u.cycle(k, v))
        )
        c.row(y, label, choose, getattr(u.pref, key) + "   ›", height=44)
        y += 46
        if u.look_tiles == key:
            width = (c.w - 34) / len(values)
            for i, value in enumerate(values):
                x = 17 + i * width
                selected = getattr(u.pref, key) == value
                ink = ACCENT if selected else DIM
                c.box(x, y, width - 4, 55, theme.FILL_STRONG if selected else theme.FILL, 12)
                if selected:
                    c.text(x + 4, y, 16, 16, "\u2713", 13, ACCENT, True)
                if "Matrix" in value or "Stars" in value:
                    for point in range(19):
                        xx = (
                            point * 23 + u.now * (2 if "Stars" in value and u.menu_motion else 0)
                        ) % (width - 15)
                        yy = (point * 13) % 22
                        c.box(x + 6 + xx, y + 5 + yy, 2, 2, ink, 1)
                else:
                    glow = QColor(ink)
                    for n in range(5):
                        glow.setAlpha(30 + n * 9)
                        c.box(
                            x + width / 2 - 14 + n * 2,
                            y + 5 + n * 2,
                            26 - n * 4,
                            26 - n * 4,
                            glow,
                            13 - n * 2,
                        )
                c.text(x + 2, y + 32, width - 8, 20, value, 10, WHITE, False, "center")
                c.hit(x, y, width - 4, 55, value, lambda k=key, v=value: u.change(k, v))
            y += 61


def timer(u, c):
    if u.view == "TimerSet":
        c.header("Timer")
        c.button(19, 46, 35, 36, "−", lambda: u.minutes_by(-1), tip="Subtract a minute")
        c.text(56, 34, 188, 60, f"{u.minutes}:00", 38, WHITE, True, "center")
        c.button(246, 46, 35, 36, "+", lambda: u.minutes_by(1), tip="Add a minute")
        if u.pref.presets:
            for i, n in enumerate((5, 10, 25)):
                c.button(15 + i * 92, 98, 86, 27, f"{n} min", lambda v=n: u.set_minutes(v),
                         selected=u.minutes == n, size=12)
        y = 140 if u.pref.presets else 98
        if u.pref.pomodoro:
            c.button(146, y, 139, 35, "Pomodoro 25/5", lambda: u.start_timer(1500, True), size=12)
        c.button(
            15,
            y,
            123 if u.pref.pomodoro else 270,
            35,
            "Start",
            lambda: u.start_timer(u.minutes * 60),
            color=AMBER,
            ink=theme.INK,
        )
    else:
        timer_ui.draw(u, c)


def player(u, c):
    m = u.media
    _, lines, progress = u.current_lyric()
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
    if u.plain_lines and u.pref.lyrics and not u.lines:
        for i, line in enumerate(u.plain_lines[:3]):
            c.text(21, 91 + i * 23, c.w - 42, 23, line, 13, DIM)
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
                16 if i == 1 else 13,
                progress,
                i == 1,
            )
    y = c.h - 66
    pos = u.position()
    length = m.get("length", 0)
    c.text(18, y, 40, 18, duration(pos), 10, DIM)
    c.text(c.w - 59, y, 41, 18, "−" + duration(length - pos), 10, DIM, False, "right")
    x, w = 61, c.w - 122
    c.box(x, y + 7, w, 4, theme.TERTIARY, 2)
    c.box(x, y + 7, min(w, w * pos / max(1, length)), 4, ACCENT, 2)
    if u.pref.progress.startswith("Lyrics") and length:
        for at, _ in u.lines:
            if 0 < at < length:
                c.box(x + w * at / length, y + 6, 2, 6, theme.INK, 1)
    if c.hit(x, y - 5, w, 26, "Seek", u.seek):
        fraction = max(0, min(1, (u.pointer.x() - x) / w))
        c.text(x, y - 24, w, 21, duration(length * fraction), 12, WHITE, True, "center")
        radius = {"Magnifier": 6, "Wave": 4, "Lift": 3}[u.pref.progress.split(" · ")[1]]
        c.thumb(u.pointer.x(), y + 9, radius)
    for i, (action, tip) in enumerate(
        [
            ("previous", "Previous track"),
            ("toggle", "Play or pause"),
            ("next", "Next track"),
        ]
    ):
        c.transport(c.w / 2 - 86 + i * 62, action, tip)
    volume_controls(u, c, player=True)
    if u.headset and u.headset[1] is not None:
        c.text(c.w - 80, c.h - 41, 59, 27, f"{u.headset[1]}%", 12, DIM, False, "right")


def weather(u, c):
    c.header("Weather")
    chosen = u.pref.place.name if u.pref.place else "Automatic location"
    c.button(
        148,
        8,
        172,
        23,
        chosen + "  ›",
        lambda: u.go("Place"),
        tip="Choose location",
        size=11,
    )
    if u.report:
        now = u.report["current"]
        drift = 1.8 * math.sin(u.now * 1.8) if u.weather_motion and u.menu_motion else 0
        icon = icon_for(now["weather_code"], night(u.report, now.get("time")))
        c.weather_icon(13, 36 + drift, 68, icon)
        temperature = f"{round(now['temperature_2m'])}°"
        c.text(83, 36, 105, 67, temperature, 35 if len(temperature) > 4 else 40, WHITE, True)
        c.text(193, 37, 134, 23, sky(now["weather_code"]), 16, WHITE, True)
        c.text(193, 61, 134, 19, f"Feels like {round(now['apparent_temperature'])}°", 13, DIM)
        c.text(193, 81, 134, 20, f"Wind {round(now['wind_speed_10m'])} m/s", 12, DIM)
        h = u.report["hourly"]
        for i, (stamp, temp, code) in enumerate(zip(
            h["time"][1:6], h["temperature_2m"][1:6], h["weather_code"][1:6]
        ), 1):
            x = 14 + (i - 1) * 63
            c.text(x, 114, 60, 19, stamp[-5:], 11, DIM, False, "center")
            c.weather_icon(x + 16, 136, 28, icon_for(code, night(u.report, stamp)))
            c.text(x, 167, 60, 25, f"{round(temp)}°", 18, WHITE, True, "center")
    else:
        c.text(22, 42, c.w - 44, 30, u.weather_msg, 17, WHITE, True)
        c.row(84, "Choose a city", lambda: u.go("Place"))
        c.row(130, "Windows location settings", u.location_settings)


def places(u, c):
    c.header("Location", "Weather")
    c.row(
        78,
        "Use Windows location",
        lambda: u.pick(None),
        "✓" if not u.pref.place else "",
    )
    for i, p in enumerate(u.search.results):
        y = 124 + i * 46
        hover = c.hit(
            theme.INSET, y, c.w - 2 * theme.INSET, 44, p.name + ", " + p.region, lambda place=p: u.pick(place)
        )
        selected = u.place_row == i
        if hover or selected:
            c.box(theme.INSET, y, c.w - 2 * theme.INSET, 44, theme.FILL, 12)
        if selected:
            c.text(c.w - 42, y, 20, 43, "\u2713", 15, ACCENT, True)
        c.text(21, y + 1, c.w - 66, 22, p.name, 14, WHITE, True)
        c.text(21, y + 22, c.w - 66, 17, p.region, 11, DIM)
    if not u.search.results:
        c.text(21, 123, c.w - 42, 24, u.place_msg, 12, DIM)


def shelf(u, c):
    c.header("File Shelf")
    if u.undo_timer.isActive():
        c.button(c.w - 118, 8, 100, 24, "Undo clear", u.undo_clear, size=12)
    elif u.cards:
        c.button(c.w - 118, 8, 100, 24, "Clear all", u.shelf.clear, size=12)
    if not u.cards:
        c.box(theme.INSET, 47, c.w - 2 * theme.INSET, 137, theme.FILL, 16)
        c.text(17, 47, c.w - 34, 137, "Drop files here", 14, DIM, False, "center")
    for i, card in enumerate(u.cards):
        x, y = 14 + (i % 5) * 71, 39 + (i // 5) * 80
        hover = c.hit(x, y + 5, 65, 69, card.id, lambda key=card.id: u.copy_tile(key))
        c.box(x, y + 5, 65, 69, theme.FILL_STRONG if hover else theme.FILL, 16)
        pix = u.tile_image(card)
        if card.lines:
            for row, line in enumerate(card.lines):
                c.text(x + 5, y + 16 + row * 16, 55, 16, line, 11, WHITE)
        elif not pix.isNull():
            ratio = 41 / max(pix.width(), pix.height())
            w, h = pix.width() * ratio, pix.height() * ratio
            c.p.drawPixmap(QRectF(x + 32 - w / 2, y + 30 - h / 2, w, h), pix, QRectF(pix.rect()))
        else:
            c.text(x, y + 9, 65, 41, "▤", 24, DIM, False, "center")
        c.text(x + 3, y + 52, 59, 19, card.name, 11, WHITE, False, "center")
        c.button(x + 48, y, 19, 19, "×", lambda key=card.id: u.shelf.remove(key),
                 color=theme.CHIP, ink=RED, tip="Remove " + card.name, size=13)
        if u.pref.pins or card.pinned:
            c.button(x - 1, y, 19, 19, "",
                     lambda key=card.id: u.shelf.pin(key),
                     tip=("Unpin " if card.pinned else "Pin ") + card.name,
                     size=12)
            c.pin_icon(x + 8.5, y + 9.5, card.pinned)
    if u.shelf_message:
        c.text(18, c.h - 30, c.w - 36, 23, u.shelf_message, 12, RED, False, "center")
    else:
        c.text(18, c.h - 30, c.w - 36, 23, "Click to copy · Double-click to open · Drag to share",
               11, DIM, False, "center")


def level_track(c, x, y, width, level, thumb=True):
    c.box(x, y - 2, width, 4, theme.TERTIARY, 2)
    end = x + width * (level or 0) / 100
    if level:
        c.box(x, y - 2, end - x, 4, ACCENT, 2)
    if thumb and level is not None:
        c.thumb(end, y, 7)


def volume_controls(u, c, player=False, quick=False, interactive=True):
    state = u.volume_state()
    pct = state.get("volume")
    muted = state.get("muted", False)
    label = "Player volume" if u.volume_source() else "System volume"
    x, y, width = (20, c.h - 14, 72) if player else (46, 17, 147)
    single = quick and u.brightness is None
    if quick:
        x, y, width = (82, 108, 147) if single else (201, 108, 63)
    speaker_y = c.h - 33 if player else y
    icon_x = x - 27 if quick else 17
    if interactive:
        if not quick:
            c.hit(icon_x - 8, speaker_y - 12, 29, 24, "Toggle mute", u.set_volume)
        c.hit(x, y - 10, width, 20, label, lambda: None)
    c.speaker(icon_x, speaker_y, pct or 0, muted)
    level_track(c, x, y, width, 0 if muted else pct)
    value = "--" if pct is None else f"{pct}%"
    c.text(x + width + 6 if quick else 40 if player else 194, speaker_y - 10, 41 if quick else 52 if player else 46, 20,
           value, 12 if player or quick else 13, WHITE, True, "right")


def brightness_controls(u, c, quick=False):
    level = u.brightness or 0
    x, y, width = (45, 108, 61) if quick else (46, 17, 147)
    status_art("sun").render(c.p, QRectF(15, y - 10, 20, 20))
    level_track(c, x, y, width, level, thumb=quick)
    if quick:
        c.hit(x, y - 10, width, 20, "Brightness", lambda: None)
    c.text(112 if quick else 194, y - 13, 41 if quick else 46, 26,
           f"{level}%", 12 if quick else 13, WHITE, True, "right")


def level_popup(u, c, zone, y):
    # Keep the expanded hit area stable while the wheel gesture continues.
    c.p.save()
    c.p.translate((c.w - 250) / 2, y)
    c.box(0, 0, 250, 34, theme.CHIP, 17)
    if zone == "Volume":
        volume_controls(u, c, interactive=False)
    else:
        brightness_controls(u, c)
    c.p.restore()


def notice(u, c):
    title, detail = u.message[:2]
    if u.view == "Volume":
        volume_controls(u, c)
    elif u.view == "Brightness":
        brightness_controls(u, c)
    elif u.view == "Disconnected":
        c.text(18, 8, 213, 26, title, 15, WHITE, True)
        c.text(18, 33, 213, 20, detail, 12, DIM)
        if u.message[2]:
            c.button(235, 16, 82, 32, "Resume", u.message[2], size=12)
    elif u.view == "Headset" and u.headset:
        gadget.draw(u, c)
    elif u.view in ("Focus", "Charge"):
        c.text(
            14,
            0,
            c.w - 28,
            34,
            title,
            14,
            GREEN if u.view == "Charge" else theme.LINK,
            True,
            "center",
        )
    elif u.ringing or u.phase and title.endswith("complete"):
        timer_ui.finished(u, c, title, detail)
    else:
        c.box(14, 12, 40, 40, theme.FILL, 14)
        c.text(14, 12, 40, 40, "●", 22, ACCENT, True, "center")
        c.text(66, 8, c.w - 84, 26, title, 16, WHITE, True)
        c.text(66, 34, c.w - 84, 21, detail, 12, DIM)
