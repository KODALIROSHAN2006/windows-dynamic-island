"""Top-center overlay, input routing and service-to-view coordination."""

import asyncio
import bisect
import logging
import math
import os
import threading
import time
import winsound
from pathlib import Path

from PySide6.QtCore import (
    QFileInfo,
    QMimeData,
    QPointF,
    QRect,
    QRectF,
    Qt,
    QTimer,
    QUrl,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QCursor,
    QDesktopServices,
    QDrag,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QRegion,
)
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QFileIconProvider,
    QLineEdit,
    QWidget,
)

from . import __version__, lyrics, motion, qr, releases, views, weather, windows
from .model import Countdown, Preferences, SearchState, duration
from .paint import Canvas, AMBER, BLUE, DIM, WHITE
from .workers import Workers

SIZES = {
    "Idle": (118, 34),
    "Media": (210, 34),
    "Timer": (132, 34),
    "Record": (132, 34),
    "Volume": (250, 34),
    "Charge": (230, 34),
    "Headset": (320, 64),
    "Focus": (236, 34),
    "Toast": (340, 68),
    "Notice": (320, 64),
    "MediaBig": (380, 165),
    "IdleBig": (320, 124),
    "TimerBig": (330, 92),
    "TimerSet": (300, 190),
    "RecordBig": (340, 92),
    "RecordSet": (320, 92),
    "Menu": (300, 368),
    "Settings": (320, 374),
    "Look": (352, 430),
    "Shelf": (380, 136),
    "Weather": (340, 190),
    "Place": (320, 200),
    "Qr": (320, 104),
    "Update": (320, 170),
    "Lyrics": (352, 312),
    "Loading": (118, 34),
}
COMPACT = set(list(SIZES)[:10]) | {"Loading"}


class Island(QWidget):
    closed = Signal()

    def __init__(self, path, services=True):
        super().__init__(
            None,
            Qt.Tool
            | Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.NoDropShadowWindowHint,
        )
        self.setWindowTitle("Dynamic Island")
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setWindowFlag(Qt.WindowDoesNotAcceptFocus, True)
        self.setMouseTracking(True)
        self.setAcceptDrops(True)
        self.path = Path(path)
        self.pref = Preferences.load(self.path)
        self.jobs = Workers()
        self.jobs.done.connect(self.completed, Qt.QueuedConnection)
        self.jobs.levels.connect(self.set_levels, Qt.QueuedConnection)
        self.jobs.progress.connect(self.set_progress, Qt.QueuedConnection)
        self.services = services
        self.view = "Idle"
        self.demo_view = None
        self.last_bubble_parts = []
        self.look_tiles = None
        self.page_scroll = 0
        self.growing = True
        self.panel = ""
        self.now = time.monotonic()
        self.last_frame = self.now
        self.changed = self.now
        self.visual_w, self.visual_h = 90.0, 27.0
        self.vw = self.vh = 0.0
        self.pointer = QPointF(-100, -100)
        self.hits = []
        self.bubble_hits = []
        self.keyboard = -1
        self.held = None
        self.press_at = 0
        self.drag_path = None
        self.drag_slider = None
        self.pull = 0
        self.hidden_until = 0
        self.menu_modal = False
        self.search = SearchState()
        self.place_msg = "Type a city name"
        self.input = QLineEdit(self)
        self.input.setPlaceholderText("Search for a city")
        self.input.setAccessibleName("Search for a city")
        self.input.setStyleSheet(
            "QLineEdit {color:white;background:#242428;border:0;border-radius:9px;padding:3px 9px;font:14px 'Segoe UI';selection-background-color:#386f9d;}"
        )
        self.input.hide()
        self.input.textChanged.connect(self.query_changed)
        self.input.returnPressed.connect(self.pick_first)
        self.debounce = QTimer(self, singleShot=True, interval=150)
        self.debounce.timeout.connect(self.find_places)
        self.leave_timer = QTimer(self, singleShot=True, interval=550)
        self.leave_timer.timeout.connect(self.leave_collapse)
        self.timer = Countdown()
        self.minutes = 25
        self.ringing = False
        self.last_ring = 0
        self.audio = {}
        self.system = {}
        self.headset = None
        self.obs = {}
        self.obs_service = windows.Obs()
        self.media_service = windows.Media()
        self.media = {}
        self.media_queue = []
        self.paused_since = 0
        self.art = QPixmap()
        self.previous_art = QPixmap()
        self.art_changed = 0
        self.skip_direction = 1
        self.skip_at = 0
        self.glass_handle = None
        self.scrubbing = False
        self.seek_preview = None
        self.lean = 0
        self.bubble_width = 0.0
        self.bubble_speed = 0.0
        self.cover_scale = 1.0
        self.place_row = -1
        self.art_color = "#d5c2ad"
        self.bands = [0.0] * 5
        self.spectrum_stop = threading.Event()
        self.lines = []
        self.lyric_key = None
        self.line_index = -1
        self.line_changed = self.now
        self.cursor_lyric = motion.CursorLyric()
        self.input.installEventFilter(self)
        self.volume_hint = (0, 0)
        self.message = ("", "", None)
        self.transient = ""
        self.transient_until = 0
        self.weather_msg = "Getting the forecast…"
        self.report = None
        self.report_at = 0
        self.next_weather = 0
        self.weather_revision = 0
        self.autostart = windows.startup_enabled()
        self.release = {}
        self.update_msg = ""
        self.downloading = False
        self.percent = 0
        self.shelf_offset = 0
        self.icons = {}
        self.busy = set()
        self.next_poll = {}
        self.areas = []
        self.capture = False
        self.mask_key = None
        self.frame = QTimer(self, interval=16)
        self.frame.setTimerType(Qt.PreciseTimer)
        self.frame.timeout.connect(self.tick)
        self.frame.start()
        self.layout_window()
        self.show()

    @property
    def timer_page(self):
        return "TimerBig" if self.timer.total else "TimerSet"

    @property
    def record_page(self):
        return "RecordBig" if self.obs.get("active") else "RecordSet"

    def accent(self):
        return (
            views.COLORS.get(self.pref.accent, self.art_color)
            if self.pref.accent != "Artwork"
            else self.art_color
        )

    def content_size(self):
        w, h = SIZES[self.view]
        if self.view == "Place":
            h = max(157, 120 + 44 * len(self.search.results))
        if self.view == "MediaBig" and self.pref.lyrics and self.lines:
            h += 84
        if self.view == "Media" and self.lines:
            w = max(w, min(390, 80 + len(self.current_lyric()[1][1]) * 7))
        if self.view == "Menu" and not self.pref.weather:
            h -= 40
        if self.view == "Update" and self.release.get("tag_name"):
            h = 216
        if self.view == "Look":
            h = 137 + 34 * len(views.LOOK) + (61 if self.look_tiles else 0) + 76
        return w, h

    def target_size(self):
        w, h = self.content_size()
        if self.view not in COMPACT:
            available = QApplication.primaryScreen().availableGeometry().height()
            h = min(
                h, max(40, int((available - self.pref.gap - 8) * 100 / self.pref.scale))
            )
        return w, h

    def bubble_parts(self):
        if self.view not in COMPACT:
            return []
        parts = []
        if self.obs.get("active") and self.view != "Record":
            parts.append(("● " + duration(self.obs["seconds"]), "RecordBig", 76))
        if self.timer.total and self.view != "Timer":
            parts.append(("◴ " + duration(self.timer.remaining), "TimerBig", 76))
        if self.pref.shelf:
            parts.append(("▱ " + str(len(self.pref.shelf)), "Shelf", 52))
        return parts

    def shell_outline(self, width, height, scale, bubble_width, split):
        """Build the window mask and visible rim from the same droplet contour."""
        shell = QPainterPath()
        radius = min(height / 2, 35 * scale)
        shell.addRoundedRect(QRectF(0.5, 0.5, width - 1, height - 1), radius, radius)
        bubble = QRectF()
        if bubble_width < 1:
            return shell, bubble
        diameter = (22 + 12 * split) * scale
        gap = (7 * split - 10 * (1 - split)) * scale
        middle = min(height / 2, 17 * scale)
        bubble = QRectF(
            width + gap, max(0, middle - diameter / 2), bubble_width * scale, diameter
        )
        lobe = QPainterPath()
        rounding = min(bubble.width() / 2, diameter / 2)
        lobe.addRoundedRect(bubble, rounding, rounding)
        if split < 0.94:
            # The neck narrows to a point before the two rounded ends separate.
            left, right = (
                width - 8 * scale,
                bubble.left() + min(8 * scale, bubble.width() / 2),
            )
            half = min(diameter / 3, 9 * scale)
            neck = half * max(0, 1 - (split / 0.94) ** 2)
            center = (left + right) / 2
            bridge = QPainterPath()
            bridge.moveTo(left, middle - half)
            bridge.cubicTo(
                center, middle - neck, center, middle - neck, right, middle - half
            )
            bridge.lineTo(right, middle + half)
            bridge.cubicTo(
                center, middle + neck, center, middle + neck, left, middle + half
            )
            bridge.closeSubpath()
            shell = shell.united(bridge)
        return shell.united(lobe), bubble

    def layout_window(self):
        screen = QApplication.primaryScreen().geometry()
        scale = self.pref.scale / 100
        parts = self.bubble_parts()
        if parts:
            self.last_bubble_parts = parts
        ideal = sum(width for _, _, width in parts)
        total = self.bubble_width if self.frame.isActive() else ideal
        full_width = sum(width for _, _, width in self.last_bubble_parts)
        self.bubble_split = min(1, total / max(1, full_width))
        w, h = self.visual_w * scale, self.visual_h * scale
        left = round((screen.width() - w) / 2 + self.lean) + screen.left()
        if self.ringing:
            left += round(
                3
                * math.sin(self.now * 40)
                * max(0, 1 - (self.now - self.last_ring) * 1.8)
            )
        geom = QRect(
            left,
            screen.top() + self.pref.gap,
            math.ceil(w + (total + 9 if total else 0) * scale) + 1,
            math.ceil(h) + 1,
        )
        if self.geometry() != geom:
            self.setGeometry(geom)
        self.sx = w / self.target_size()[0]
        self.sy = h / self.target_size()[1]
        if self.view == "Place":
            self.input.setGeometry(
                round(15 * self.sx),
                round((31 - self.page_scroll) * self.sy),
                round(290 * self.sx),
                max(1, round(34 * self.sy)),
            )
        key = (round(w), round(h), round(total), full_width, scale)
        if key != self.mask_key:
            self.outline, self.bubble_rect = self.shell_outline(
                w, h, scale, total, self.bubble_split
            )
            self.setMask(QRegion(self.outline.toFillPolygon().toPolygon()))
            self.mask_key = key

    def save(self):
        try:
            self.pref.save(self.path)
        except OSError:
            self.notify(
                "Settings could not be saved", "Check the settings folder permissions."
            )

    def change(self, key, value):
        setattr(self.pref, key, value)
        self.save()
        if key in ("weather", "place"):
            self.weather_revision += 1
            self.next_weather = 0
            self.report = None
            self.weather_msg = "Getting the forecast…"
        if key in ("lyrics", "sources"):
            self.load_lyrics()
        self.update()

    def cycle(self, key, values):
        old = getattr(self.pref, key)
        self.change(
            key,
            values[(values.index(old) + 1) % len(values)]
            if old in values
            else values[0],
        )

    def source_toggle(self, name):
        sources = list(self.pref.sources)
        if name in sources:
            if len(sources) == 1:
                return
            sources.remove(name)
        else:
            sources.append(name)
        self.change("sources", sources)

    def set_slider(self, key):
        lo, hi, step = (85, 130, 5) if key == "scale" else (0, 24, 2)
        value = lo + step * round(
            (hi - lo) * max(0, min(1, (self.pointer.x() - 149) / 96)) / step
        )
        if getattr(self.pref, key) != value:
            self.change(key, value)

    def toggle_tiles(self, key):
        self.look_tiles = None if self.look_tiles == key else key
        self.page_scroll = min(
            self.page_scroll, self.content_size()[1] - self.target_size()[1]
        )
        self.update()

    def toggle_startup(self):
        try:
            windows.set_startup(not self.autostart)
            self.autostart = windows.startup_enabled()
        except OSError:
            self.alert("Could not change startup settings")

    def switch(self, view):
        if view == self.view:
            return
        old_height = self.target_size()[1]
        self.view = view
        self.page_scroll = 0
        self.growing = self.target_size()[1] >= old_height
        if self.frame.isActive():
            self.frame.setInterval(16)
        self.changed = self.now
        self.keyboard = -1
        self.hits = []
        self.update()

    def go(self, page):
        self.leave_timer.stop()
        self.demo_view = None
        if page == "Look":
            self.look_tiles = None
        if self.panel == "Place" and page != "Place":
            self.debounce.stop()
            self.search.begin()
            self.input.hide()
            self.setWindowFlag(Qt.WindowDoesNotAcceptFocus, True)
            self.show()
        self.transient = ""
        self.panel = page or ""
        if page == "Place":
            self.search.begin()
            self.input.blockSignals(True)
            self.input.clear()
            self.input.blockSignals(False)
            self.search.results = [self.pref.place] if self.pref.place else []
            self.place_msg = "Type a city name"
            self.setWindowFlag(Qt.WindowDoesNotAcceptFocus, False)
            self.show()
            self.activateWindow()
            self.input.show()
            self.input.setFocus()
        if page in ("Settings", "Update") and self.services:
            self.check_release()
        self.resolve()
        self.layout_window()
        self.update()

    def resolve(self):
        if self.demo_view:
            view = self.demo_view
        elif self.panel:
            view = self.panel
        elif self.ringing:
            view = "Notice"
        elif self.transient and self.now < self.transient_until:
            view = self.transient
        elif self.downloading:
            view = "Loading"
        elif self.media_active():
            view = "Media"
        elif self.obs.get("active"):
            view = "Record"
        elif self.timer.total:
            view = "Timer"
        else:
            view = "Idle"
        self.switch(view)

    def media_active(self):
        return self.media.get("title") and (
            self.media.get("playing") or self.now - self.paused_since < 30
        )

    def open_main(self):
        if self.ringing:
            self.ringing = False
            self.go(None)
        elif self.panel:
            self.go(None)
        elif self.view == "Notice" and self.message[2]:
            action = self.message[2]
            self.go(None)
            action()
        else:
            self.go(
                "MediaBig"
                if self.media_active()
                else "RecordBig"
                if self.obs.get("active")
                else "TimerBig"
                if self.timer.total
                else "IdleBig"
            )

    def notify(self, title, detail="", action=None, view="Notice", seconds=3):
        if self.ringing:
            return
        self.message = (title, detail, action)
        self.transient = view
        self.transient_until = self.now + seconds
        self.resolve()

    def alert(self, title, detail=""):
        self.go(None)
        self.notify(title, detail)

    def minutes_by(self, step):
        self.set_minutes(self.minutes + step)

    def set_minutes(self, value):
        self.minutes = min(99, max(1, value))

    def start_timer(self, seconds):
        self.ringing = False
        self.timer.start(seconds)
        self.go(None)

    def stop_timer(self):
        self.timer.stop()
        self.ringing = False
        self.go(None)

    def query_changed(self, query):
        self.search.begin()
        self.place_row = -1
        self.place_msg = "Searching…" if query.strip() else "Type a city name"
        if not query.strip() and self.pref.place:
            self.search.results = [self.pref.place]
        self.debounce.stop()
        if query.strip():
            self.debounce.start()
        self.update()

    def find_places(self):
        rev = self.search.revision
        query = self.input.text()

        def local_done(local, error):
            if not self.search.accept(rev, local or []):
                return
            self.place_msg = (
                "No matching places" if not error else "Local search unavailable"
            )
            self.update()
            if len(query.strip()) >= 2:

                def live_done(live, err):
                    if self.search.accept(
                        rev, weather.merge_places(local or [], live or [])
                    ):
                        self.place_msg = (
                            "Search unavailable" if err else "No matching places"
                        )
                        self.update()

                self.jobs.submit(lambda: weather.live_places(query), live_done)

        self.jobs.submit(lambda: weather.local_places(query), local_done)

    def pick_first(self):
        if self.search.results:
            self.pick(self.search.results[max(0, self.place_row)])

    def eventFilter(self, obj, event):
        from PySide6.QtCore import QEvent

        if obj is self.input and event.type() == QEvent.KeyPress:
            if event.key() == Qt.Key_Escape:
                self.go("Weather")
                return True
            if event.key() in (Qt.Key_Down, Qt.Key_Up) and self.search.results:
                self.place_row = (
                    self.place_row + (1 if event.key() == Qt.Key_Down else -1)
                ) % len(self.search.results)
                self.update()
                return True
        return super().eventFilter(obj, event)

    def pick(self, place):
        self.search.begin()
        self.change("place", place)
        self.go("Weather")

    def location_settings(self):
        QDesktopServices.openUrl(QUrl("ms-settings:privacy-location"))

    def tick(self):
        self.now = time.monotonic()
        dt = min(0.08, self.now - self.last_frame)
        self.last_frame = self.now
        if self.timer.total and self.timer.remaining <= 0:
            self.timer.stop()
            self.go(None)
            self.ringing = True
            self.message = ("Time’s up", "Click to dismiss", None)
        if self.ringing and self.now - self.last_ring >= 1.5:
            self.last_ring = self.now
            if self.services:
                winsound.PlaySound(
                    "SystemExclamation", winsound.SND_ALIAS | winsound.SND_ASYNC
                )
        if self.services:
            self.poll()
        self.resolve()
        if not self.capture:
            hidden = (
                self.now < self.hidden_until or getattr(self, "full", False)
            ) and not self.ringing
            if hidden and self.isVisible():
                self.hide()
            if not hidden and not self.isVisible():
                self.show()
        tw, th = self.target_size()
        if self.pull > 0:
            rubber = 96 * (1 - 1 / (1 + self.pull * 0.9 / 96))
            th += rubber
            tw += rubber * 0.40
        elif self.view in COMPACT and self.underMouse():
            factor = 0.93 if self.held is not None else 1.07
            tw *= factor
            th *= factor
        target_bubble = sum(width for _, _, width in self.bubble_parts())
        self.bubble_speed += (
            (target_bubble - self.bubble_width) * 280 - self.bubble_speed * 26
        ) * dt
        self.bubble_width = max(0, self.bubble_width + self.bubble_speed * dt)
        self.cover_scale += (
            (1.0 if self.media.get("playing") else 0.82) - self.cover_scale
        ) * min(1, dt * 12)
        if self.services:
            handle = (int(self.winId()), self.pref.glass)
            if handle != self.glass_handle:
                windows.blur_behind(*handle)
                self.glass_handle = handle
        kw, dw, kh, dh = (330, 22, 220, 22) if self.growing else (260, 27, 400, 33)
        while dt > 0:
            step = min(dt, 1 / 240)
            self.vw += ((tw - self.visual_w) * kw - self.vw * dw) * step
            self.vh += ((th - self.visual_h) * kh - self.vh * dh) * step
            self.visual_w += self.vw * step
            self.visual_h += self.vh * step
            dt -= step
        self.layout_window()
        self.cursor_text()
        moving = max(abs(self.vw), abs(self.vh), abs(self.bubble_speed)) > 1
        idle = self.view in (
            "Idle",
            "IdleBig",
            "Settings",
            "Look",
            "Place",
            "Qr",
            "Weather",
            "Menu",
            "Shelf",
            "Update",
            "Lyrics",
        )
        self.frame.setInterval(
            80
            if idle and not moving and self.now - self.changed > 0.5 and not self.held
            else 16
        )
        self.update()

    def completed(self, callback, result, error):
        if not self.jobs.closing:
            callback(result, error)

    def job(self, key, work, done):
        if key in self.busy:
            return
        self.busy.add(key)

        def deliver(result, error):
            self.busy.discard(key)
            done(result, error)

        self.jobs.submit(work, deliver)

    def due(self, key, seconds):
        if self.now < self.next_poll.get(key, 0) or key in self.busy:
            return False
        self.next_poll[key] = self.now + seconds
        return True

    def poll(self):
        if self.due("fullscreen", 0.5):
            self.full = (
                self.pref.fullscreen
                and not self.capture
                and windows.fullscreen(int(self.winId()))
            )
        if self.due("audio", 0.7):
            self.job("audio", windows.audio_state, self.on_audio)
        if self.due("system", 3):
            self.job("system", windows.status, self.on_system)
        if self.due("headset", 30) and self.audio:
            device = self.audio["device"]
            self.job(
                "headset",
                lambda: asyncio.run(windows.headset(device)),
                lambda r, e: self.on_headset(device, r, e),
            )
        if self.due("obs", 1 if self.obs.get("available") else 8):
            self.job("obs", self.obs_service.run, self.on_obs)
        if self.media_queue and "media" not in self.busy:
            action, arg = self.media_queue.pop(0)
            self.read_media(action, arg)
        elif self.due("media", 1):
            self.read_media()
        if (
            self.pref.weather
            and self.now >= self.next_weather
            and "weather" not in self.busy
        ):
            rev = self.weather_revision
            place = self.pref.place

            def forecast_done(report, error):
                if rev != self.weather_revision:
                    return
                if report:
                    self.report = report
                    self.report_at = self.now
                elif self.now - self.report_at > 7200:
                    self.report = None
                self.weather_msg = (
                    "Location access unavailable"
                    if isinstance(error, (PermissionError, TimeoutError))
                    or (error and not place)
                    else "Forecast unavailable"
                )
                self.next_weather = self.now + (900 if report else 60)

            self.job("weather", lambda: weather.forecast(place), forecast_done)

    def on_audio(self, data, error):
        if not data:
            return
        old, self.audio = self.audio, data
        if old and old["device"] != data["device"]:
            self.spectrum_stop.set()
            self.headset = None
            self.next_poll["headset"] = 0
            self.notify("Audio output changed", data["device"])
        elif old and (data["volume"], data["muted"]) != (old["volume"], old["muted"]):
            self.volume_hint = (self.now + 1.6, data["volume"])
            self.notify("Volume", view="Volume", seconds=1.6)

    def on_system(self, data, error):
        if not data:
            return
        old, self.system = self.system, data
        if not old:
            return
        if data["charge"] and old["charge"] and data["charge"][0] != old["charge"][0]:
            plugged, pct = data["charge"]
            self.notify(
                ("Charging" if plugged else "On battery") + f"   {pct}%", view="Charge"
            )
        if data["focus"] is not None and data["focus"] != old["focus"]:
            self.notify(
                "☾   Do Not Disturb " + ("on" if data["focus"] else "off"), view="Focus"
            )
        if self.pref.network:
            if data["network"] != old["network"]:
                self.notify(*data["network"])
            if data["vpn"] != old["vpn"]:
                self.notify(
                    "VPN connected" if data["vpn"] else "VPN disconnected",
                    ", ".join(data["vpn"] or old["vpn"]),
                )

    def on_headset(self, device, data, error):
        if self.audio.get("device") != device or error:
            return
        old, self.headset = self.headset, data
        if data and (not old or any(old[1] > level >= data[1] for level in (10, 20))):
            self.notify(
                data[0],
                ("Low battery" if data[1] <= 20 else "Connected") + f"  ·  {data[1]}%",
                view="Headset",
            )

    def obs_action(self, action):
        if "obs-action" in self.busy:
            return

        def done(r, e):
            if e:
                self.alert("OBS command failed", "Check the OBS WebSocket settings.")
            else:
                self.go(None)
                self.on_obs(r, e)

        self.job("obs-action", lambda: self.obs_service.run(action), done)

    def on_obs(self, data, error):
        self.obs = data or {}
        if self.panel in ("RecordSet", "RecordBig"):
            self.panel = self.record_page
        if self.obs.get("saved"):
            path = Path(self.obs["saved"])
            self.notify(
                "Recording saved", path.name, lambda: self.open_file(str(path.parent))
            )

    def media_action(self, action, arg=None):
        if action in ("previous", "next"):
            self.skip_direction = -1 if action == "previous" else 1
            self.skip_at = self.now
        self.media_queue.append((action, arg))

    def read_media(self, action="read", arg=None):
        def done(data, error):
            if error:
                if action != "read":
                    self.alert("Media control unavailable")
                return
            old, self.media = self.media, data or {}
            if self.media.get("playing"):
                self.paused_since = self.now
            elif old.get("playing") or (not old and self.media):
                self.paused_since = self.now
            key = lambda m: (m.get("source"), m.get("title"), m.get("artist"))
            if key(old) != key(self.media):
                self.previous_art = self.art
                self.art_changed = self.now
                self.art = QPixmap()
                if self.media.get("art"):
                    self.art.loadFromData(self.media["art"])
                    if not self.art.isNull():
                        self.art_color = (
                            self.art.toImage()
                            .scaled(1, 1, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
                            .pixelColor(0, 0)
                            .lighter(155)
                            .name()
                        )
                self.load_lyrics()
                if self.media.get("title"):
                    self.notify(self.media["title"], self.media["artist"], view="Toast")
            if action == "cycle" and self.media:
                self.notify("Media source", self.media["source"])
            if self.panel == "MediaBig" and not self.media:
                self.go("IdleBig")
            if self.media.get("playing") and self.due("spectrum", 6):
                self.spectrum_stop.clear()
                self.job(
                    "spectrum",
                    lambda: windows.spectrum(self.spectrum_stop, self.jobs.levels.emit),
                    lambda r, e: None,
                )
            if not self.media.get("playing"):
                self.spectrum_stop.set()
                self.bands = [0.0] * 5

        self.job(
            "media", lambda: asyncio.run(self.media_service.run(action, arg)), done
        )

    def set_levels(self, levels):
        self.bands = levels

    def load_lyrics(self):
        m = self.media
        self.lines = []
        key = (
            m.get("title"),
            m.get("artist"),
            tuple(self.pref.sources),
            self.pref.lyrics,
        )
        self.lyric_key = key
        if self.services and self.pref.lyrics and key[0] and key[1]:

            def done(r, e):
                if self.lyric_key == key:
                    self.lines = r or []

            self.jobs.submit(
                lambda: lyrics.lyrics(key[0], key[1], m["length"], key[2]), done
            )

    def position(self):
        m = self.media
        if self.scrubbing and self.seek_preview is not None:
            return self.seek_preview
        return min(
            m.get("length", 0),
            m.get("position", 0)
            + (max(0, self.now - m.get("at", self.now)) if m.get("playing") else 0),
        )

    def current_lyric(self):
        pos = self.position()
        i = bisect.bisect_right(self.lines, pos, key=lambda item: item[0]) - 1
        line = lambda j: self.lines[j][1] if 0 <= j < len(self.lines) else ""
        if i != self.line_index:
            self.line_index = i
            self.line_changed = self.now
        if i < 0:
            return i, ("", "", line(0)), 0
        start = self.lines[i][0]
        end = (
            self.lines[i + 1][0]
            if i + 1 < len(self.lines)
            else self.media.get("length", start + 4)
        )
        return (
            i,
            (line(i - 1), line(i), line(i + 1)),
            max(0, min(1, (pos - start) / max(0.1, end - start))),
        )

    def cursor_text(self):
        if (
            self.pref.cursor == "Off"
            or not self.lines
            or not self.media.get("playing")
            or self.underMouse()
            or not self.isVisible()
            or self.capture
        ):
            self.cursor_lyric.hide()
            return
        _, lines, p = self.current_lyric()
        text = lines[1]
        if not text:
            self.cursor_lyric.hide()
            return
        point = QCursor.pos()
        screen = QApplication.screenAt(point) or QApplication.primaryScreen()
        self.cursor_lyric.follow(text, p, self.pref.cursor, point, screen.geometry())

    def seek(self):
        length = self.media.get("length", 0)
        if length > 0:
            frac = max(
                0, min(1, (self.pointer.x() - 61) / (self.target_size()[0] - 122))
            )
            self.media_action("seek", frac * length)

    def leave_collapse(self):
        if (
            not self.underMouse()
            and not self.menu_modal
            and not (self.panel == "Place" and self.input.hasFocus())
        ):
            self.go(None)

    def leaveEvent(self, event):
        self.pointer = QPointF(-100, -100)
        if self.panel:
            self.leave_timer.start()

    def enterEvent(self, event):
        self.leave_timer.stop()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setCompositionMode(QPainter.CompositionMode_Source)
        p.fillRect(self.rect(), Qt.transparent)
        p.setCompositionMode(QPainter.CompositionMode_SourceOver)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.fillPath(
            self.outline,
            QColor(12, 12, 15, 175) if self.pref.glass else QColor("#050506"),
        )
        p.scale(self.sx, self.sy)
        w, h = self.target_size()
        radius = min(35, h / 2)
        path = QPainterPath()
        path.addRoundedRect(QRectF(0.65, 0.65, w - 1.3, h - 1.3), radius, radius)
        p.save()
        p.setClipPath(path)
        if self.panel:
            fade = min(1, (self.now - self.changed) / 0.19)
            p.setOpacity(max(0.08, fade))
            p.translate((1 - fade) * 11, 0)
        c = Canvas(self, p)
        self.hits = []
        p.translate(0, -self.page_scroll)
        if self.view in ("Settings", "Look"):
            c.box(10, 31, w - 20, c.h - 40, "#18181b", 15)
            c.box(11, 32, w - 22, c.h - 42, "#111114", 14)
        views.draw(self, c)
        if 0 <= self.keyboard < len(self.hits):
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor(BLUE), 1))
            p.drawRoundedRect(self.hits[self.keyboard][0], 6, 6)
        p.restore()
        p.setBrush(Qt.NoBrush)
        p.resetTransform()
        if self.pref.rim:
            color = QColor(self.accent())
            if color.hsvSaturation() < 45:
                color = QColor(BLUE)
            color.setAlpha(54)
            p.setPen(QPen(color, 1))
            p.drawPath(self.outline)
        scale = self.pref.scale / 100
        x = self.bubble_rect.left()
        self.bubble_hits = []
        parts = self.bubble_parts()
        if not self.bubble_rect.isEmpty():
            p.setClipRect(self.bubble_rect)
            p.setOpacity(max(0, (self.bubble_split - 0.35) / 0.65))
            for label, page, width in parts or self.last_bubble_parts:
                r = QRectF(x, 0, width * scale, 34 * scale)
                if parts and self.bubble_split >= 0.75:
                    self.bubble_hits.append((r.intersected(self.bubble_rect), page))
                c.text(
                    x,
                    0,
                    width * scale,
                    34 * scale,
                    label,
                    round(13 * scale),
                    AMBER if page == "TimerBig" else WHITE,
                    True,
                    "center",
                )
                x += width * scale
        p.end()

    def mousePressEvent(self, e):
        self.pointer = QPointF(e.position().x() / self.sx, e.position().y() / self.sy)
        if e.button() == Qt.LeftButton:
            self.held = e.globalPosition()
            self.press_at = self.now
            for r, label, _ in self.hits:
                if r.contains(self.pointer):
                    if label == "Seek":
                        self.scrubbing = True
                        self.seek_preview = self.media.get("length", 0) * max(
                            0,
                            min(
                                1,
                                (self.pointer.x() - 61) / (self.target_size()[0] - 122),
                            ),
                        )
                    if self.view == "Shelf" and label in self.pref.shelf:
                        self.drag_path = label
                    if self.view == "Look" and label in ("Island size", "Top gap"):
                        self.drag_slider = "scale" if label == "Island size" else "gap"

    def mouseMoveEvent(self, e):
        self.pointer = QPointF(e.position().x() / self.sx, e.position().y() / self.sy)
        if self.held is not None:
            delta = e.globalPosition() - self.held
            if (
                self.drag_path
                and delta.manhattanLength() > QApplication.startDragDistance()
            ):
                path = self.drag_path
                self.drag_path = self.held = None
                self.drag_out(path)
            elif self.drag_slider:
                self.set_slider(self.drag_slider)
            elif self.scrubbing:
                self.seek_preview = self.media.get("length", 0) * max(
                    0, min(1, (self.pointer.x() - 61) / (self.target_size()[0] - 122))
                )
            elif not self.panel:
                if abs(delta.x()) > abs(delta.y()):
                    self.lean = math.copysign(
                        35 * (1 - math.exp(-abs(delta.x()) / 75)), delta.x()
                    )
                else:
                    self.pull = max(0, delta.y())
        hovered = next(
            (label for r, label, _ in reversed(self.hits) if r.contains(self.pointer)),
            "",
        )
        if hovered != self.toolTip():
            self.setToolTip(hovered)

    def mouseReleaseEvent(self, e):
        start = self.held
        self.held = self.drag_slider = self.drag_path = None
        self.pull = self.lean = 0
        if self.scrubbing:
            self.scrubbing = False
            if e.button() == Qt.LeftButton and self.seek_preview is not None:
                self.media_action("seek", self.seek_preview)
            self.seek_preview = None
            return
        if e.button() == Qt.RightButton:
            if self.ringing:
                self.ringing = False
            self.go(None if self.panel == "Menu" else "Menu")
            return
        if e.button() == Qt.MiddleButton:
            self.go(None)
            self.hidden_until = self.now + 5
            return
        if e.button() != Qt.LeftButton or start is None:
            return
        delta = e.globalPosition() - start
        ratio = self.pref.scale / 100
        if not self.panel and max(abs(delta.x()), abs(delta.y())) > 6 * ratio:
            horiz = abs(delta.x()) > abs(delta.y())
            dist = (abs(delta.x()) if horiz else delta.y()) / ratio
            fast = dist / max(0.01, self.now - self.press_at) > 550
            if dist >= (40 if horiz else 42) or (dist >= 12 and fast):
                if horiz and self.media_active():
                    self.media_action("next" if delta.x() < 0 else "previous")
                elif not horiz:
                    self.open_main()
            return
        for r, page in self.bubble_hits:
            if r.contains(e.position()):
                self.go(page)
                return
        self.pointer = QPointF(e.position().x() / self.sx, e.position().y() / self.sy)
        for r, label, action in reversed(self.hits):
            if r.contains(self.pointer):
                action()
                return
        self.open_main()

    def wheelEvent(self, e):
        step = 1 if e.angleDelta().y() > 0 else -1
        if e.modifiers() & Qt.ControlModifier:
            self.media_action("cycle", -step)
        elif self.content_size()[1] > self.target_size()[1]:
            limit = self.content_size()[1] - self.target_size()[1]
            self.page_scroll = max(0, min(limit, self.page_scroll - step * 36))
            self.layout_window()
            self.update()
        elif self.view == "TimerSet":
            self.minutes_by(step)
        elif self.view == "Shelf":
            self.shelf_offset = max(
                0, min(len(self.pref.shelf) - 5, self.shelf_offset - step)
            )
        elif self.view == "Look":
            y = self.pointer.y()
            if self.pointer.y() >= 28 and 32 <= y < 67:
                self.change("scale", max(85, min(130, self.pref.scale + 5 * step)))
            elif self.pointer.y() >= 28 and 67 <= y < 102:
                self.change("gap", max(0, min(24, self.pref.gap + 2 * step)))
        elif self.services:
            source = (
                self.media.get("source", "")
                if self.panel == "MediaBig" and self.pref.app_volume
                else ""
            )
            self.jobs.submit(
                lambda: windows.adjust_volume(step * 0.02, source), self.volume_changed
            )

    def volume_changed(self, level, error):
        if error:
            self.alert("Volume control unavailable")
        else:
            self.volume_hint = (self.now + 1.6, level)

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.go("Weather" if self.panel == "Place" else None)
        elif e.key() in (Qt.Key_Down, Qt.Key_Up) and self.hits:
            self.keyboard = (
                self.keyboard + (1 if e.key() == Qt.Key_Down else -1)
            ) % len(self.hits)
        elif e.key() in (Qt.Key_Return, Qt.Key_Enter) and 0 <= self.keyboard < len(
            self.hits
        ):
            self.hits[self.keyboard][2]()

    def closeEvent(self, event):
        self.frame.stop()
        self.jobs.closing = True
        self.spectrum_stop.set()
        self.cursor_lyric.close()
        self.debounce.stop()
        self.leave_timer.stop()
        super().closeEvent(event)
        self.closed.emit()

    def add_files(self, paths):
        entries = list(self.pref.shelf)
        known = {os.path.normcase(p) for p in entries}
        for path in paths:
            key = os.path.normcase(path)
            if key not in known and Path(path).exists():
                entries.append(path)
                known.add(key)
        self.change("shelf", entries)
        self.go("Shelf")

    def pick_files(self):
        self.menu_modal = True
        self.leave_timer.stop()
        try:
            files, _ = QFileDialog.getOpenFileNames(
                self, "Add files to shelf", options=QFileDialog.DontUseNativeDialog
            )
            if files:
                self.add_files(files)
        finally:
            self.menu_modal = False

    def remove_file(self, path):
        self.change("shelf", [p for p in self.pref.shelf if p != path])
        self.shelf_offset = max(0, min(self.shelf_offset, len(self.pref.shelf) - 5))
        self.icons.pop(path, None)

    def tile_image(self, path):
        if path not in self.icons:
            from PySide6.QtGui import QImageReader

            reader = QImageReader(path)
            if reader.canRead() and reader.size().isValid():
                reader.setScaledSize(reader.size().scaled(96, 96, Qt.KeepAspectRatio))
                self.icons[path] = QPixmap.fromImage(reader.read())
            else:
                self.icons[path] = (
                    QFileIconProvider().icon(QFileInfo(path)).pixmap(64, 64)
                )
                if self.services:

                    def loaded(image, error):
                        if image is not None and path in self.pref.shelf:
                            self.icons[path] = QPixmap.fromImage(image)
                            self.update()

                    self.jobs.submit(lambda: windows.shell_thumbnail(path), loaded)
        return self.icons[path]

    def open_file(self, path):
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(path)):
            self.alert("Could not open file", Path(path).name)

    def drag_out(self, path):
        mime = QMimeData()
        mime.setUrls([QUrl.fromLocalFile(path)])
        drag = QDrag(self)
        drag.setMimeData(mime)
        drag.setPixmap(self.tile_image(path))
        self.menu_modal = True
        try:
            if drag.exec(Qt.CopyAction) == Qt.CopyAction:
                self.remove_file(path)
        finally:
            self.menu_modal = False

    def dragEnterEvent(self, event):
        if event.source() is not self and any(
            url.isLocalFile() for url in event.mimeData().urls()
        ):
            event.setDropAction(Qt.CopyAction)
            event.accept()
            self.go("Shelf")

    def dropEvent(self, event):
        if event.source() is self:
            return
        paths = [u.toLocalFile() for u in event.mimeData().urls() if u.isLocalFile()]
        if paths:
            self.add_files(paths)
            event.setDropAction(Qt.CopyAction)
            event.accept()

    def scan(self, region):
        self.go(None)
        self.capture = True
        self.hide()
        self.cursor_lyric.hide()

        def capture():
            screens = QApplication.screens()
            images = []
            self.areas = []
            for screen in screens:
                try:
                    if region:
                        self.areas.append(qr.Area(screen))
                    else:
                        image = screen.grabWindow(0).toImage()
                        if image.isNull():
                            raise RuntimeError("Empty screen image")
                        images.append(image)
                except Exception:
                    logging.exception("QR capture failed on %s", screen.name())
            if self.areas:
                for area in self.areas:
                    area.finished.connect(self.region_finished)
                    area.show()
                next(
                    (a for a in self.areas if a.geometry().contains(QCursor.pos())),
                    self.areas[0],
                ).activateWindow()
            elif images:
                self.decode_images(images)
            else:
                self.decode_images([])
                self.notify(
                    "Screen capture failed", "The display could not be captured."
                )

        QTimer.singleShot(150, capture)

    def region_finished(self, image):
        for area in self.areas:
            area.close()
        self.areas = []
        self.decode_images([image] if image is not None else [])

    def decode_images(self, images):
        self.capture = False
        self.show()
        if not images:
            return

        def read():
            for image in images:
                if not image.isNull():
                    value = qr.decode(image)
                    if value:
                        return value
            return ""

        def done(value, error):
            if error:
                logging.error(
                    "QR decode failed",
                    exc_info=(type(error), error, error.__traceback__),
                )
                if isinstance(error, ImportError):
                    self.notify("QR decoder missing", "Reinstall the application.")
                else:
                    self.notify(
                        "QR decoder failed",
                        "See DynamicIslandPython.log in your temp folder.",
                    )
            elif value:
                QApplication.clipboard().setText(value)
                url = QUrl(value)
                action = (
                    (lambda: QDesktopServices.openUrl(url))
                    if url.scheme().lower() in ("http", "https") and url.host()
                    else None
                )
                self.notify("QR code copied", value, action, seconds=6)
            else:
                self.notify("No QR code found", "Try selecting a smaller area.")

        self.jobs.submit(read, done)

    def check_release(self):
        if self.downloading:
            return
        self.update_msg = "Checking for updates…"

        def done(info, error):
            self.release = info or {}
            self.update_msg = (
                "Could not check for updates"
                if error
                else "Up to date"
                if info.get("current")
                else "New version available"
                if info
                else "No Python release feed configured"
            )

        self.job("release", releases.latest, done)

    def set_progress(self, value):
        self.percent = value

    def update_click(self):
        if not self.release.get("asset"):
            self.check_release()
            return
        import sys

        if not getattr(sys, "frozen", False):
            self.alert("Run the packaged app to update")
            return
        info = self.release
        self.downloading = True
        self.percent = 0

        def done(_, err):
            self.downloading = False
            if err:
                self.alert(
                    "Update failed", "Check the connection and installation folder."
                )
            else:
                self.close()

        self.job(
            "install", lambda: releases.install(info, self.jobs.progress.emit), done
        )

    def draw_update(self, c):
        if self.view == "Loading":
            c.ring(12, 6, 22, self.percent / 100, AMBER)
            c.text(39, 0, 66, 34, f"{self.percent}%", 15, WHITE, True, "center")
            return
        c.header("Software update", "Settings")
        c.text(
            20,
            37,
            c.w - 40,
            43,
            "v" + self.release.get("tag_name", __version__),
            32,
            WHITE,
            True,
        )
        c.text(21, 82, c.w - 42, 22, self.update_msg or "Python edition", 12, DIM)
        if self.release.get("notes"):
            for i, line in enumerate(self.release["notes"].splitlines()[:3]):
                c.text(21, 108 + i * 16, c.w - 42, 16, line, 11, DIM)
        if self.downloading:
            c.text(
                20,
                c.h - 48,
                c.w - 40,
                36,
                f"Downloading {self.percent}%",
                15,
                AMBER,
                True,
                "center",
            )
        else:
            c.button(
                18,
                c.h - 50,
                c.w - 36,
                34,
                "Update and restart" if self.release.get("asset") else "Check again",
                self.update_click,
            )
