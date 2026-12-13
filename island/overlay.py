"""Top-center overlay, input routing and service-to-view coordination."""

import asyncio
import bisect
import logging
import math
import threading
import time
from pathlib import Path

from PySide6.QtCore import (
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
    QPainter,
    QPainterPath,
    QPixmap,
)
from PySide6.QtWidgets import (
    QApplication,
    QLineEdit,
    QWidget,
)

from . import (
    __version__,
    gadget,
    lyrics,
    monitors,
    qr,
    releases,
    theme,
    timer_ui,
    views,
    weather,
    windows,
)
from .alarm import Alarm
from .controls import PaintedButton, QuickControls
from .menu_icon import ICONS, AccessibleMenu, MenuIcon
from .model import Countdown, Preferences, SearchState, duration
from .paint import Canvas
from .playback import PlaybackClock
from .shadow import Shadow
from .shelf import ShelfService, text_mime
from .shelf_sources import ShelfSources
from .theme import ACCENT, AMBER, DIM, WHITE
from .workers import Workers

SIZES = {
    "Idle": (118, 34),
    "Media": (210, 34),
    "Timer": (132, 34),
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
    "Menu": (312, 336),
    "Settings": (360, views.SETTINGS_HEIGHT),
    "Look": (352, 430),
    "Shelf": (380, 226),
    "Weather": (340, 210),
    "Place": (320, 200),
    "Qr": (320, 134),
    "Update": (320, 170),
    "Quick": (326, 132),
    "Loading": (118, 34),
    "Brightness": (250, 34),
    "Disconnected": (335, 64),
}
LEVEL_FOOTER = 42
LEVEL_VIEWS = {"Brightness", "Volume"}
WHEEL_VIEWS = {"Idle", "IdleBig", "Media", "MediaBig", "Timer", "TimerBig"} | LEVEL_VIEWS
COMPACT = set(list(SIZES)[:9]) | {"Loading", "Brightness", "Disconnected"}


PILL_VIEWS = {"Idle", "Media", "Timer", "IdleBig", "MediaBig", "TimerBig"}
PANELS = {"Quick", "Menu"}
PANEL_TIME = .15
FOCUS_PAGES = {"Menu", "Settings", "Look", "Shelf", "MediaBig", "Quick", "TimerSet", "TimerBig"}


class Island(QWidget):
    closed = Signal()
    endpoint_changed = Signal(str, int, bool)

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
        self.jobs.latency.connect(self.set_latency, Qt.QueuedConnection)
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
        self.drag_id = None
        self.drag_slider = None
        self.pull = 0
        self.hidden_until = 0
        self.menu_modal = False
        self.menu_motion = windows.animations_enabled()
        self.menu_access = AccessibleMenu(self)
        self.row_effects = {}
        self.phase = ""
        self.battery_sent = set()
        self.full_sent = False
        self.panel_transition = False
        self.outside_down = False
        self.long_press = QTimer(self, singleShot=True, interval=400)
        self.long_press.setTimerType(Qt.TimerType.PreciseTimer)
        self.long_press.timeout.connect(self.open_quick)
        self.menu_icons = {name: MenuIcon(name, self.update) for name in ICONS}
        self.search = SearchState()
        self.place_msg = "Type a city name"
        self.input = QLineEdit(self)
        self.input.setPlaceholderText("Search for a city")
        self.input.setFont(theme.font(14))
        self.input.setAccessibleName("Search for a city")
        self.input.setStyleSheet(
            f"QLineEdit {{color:{theme.WHITE};background:{theme.FIELD};border:0;border-radius:12px;"
            f"padding:3px 9px;selection-background-color:{ACCENT};selection-color:{theme.BLACK};}}"
        )
        self.input.hide()
        self.input.textChanged.connect(self.query_changed)
        self.input.returnPressed.connect(self.pick_first)
        self.debounce = QTimer(self, singleShot=True, interval=150)
        self.debounce.timeout.connect(self.find_places)
        self.leave_timer = QTimer(self, singleShot=True, interval=550)
        self.leave_timer.timeout.connect(self.leave_collapse)
        self.timer = Countdown()
        self.alarm = Alarm() if services else None
        self.suspended = False
        self.dismiss_press = None
        self.minutes = 25
        self.ringing = False
        self.last_ring = 0
        self.quick_controls = QuickControls(self)
        self.timer_buttons = (
            PaintedButton(self, "Stop timer", self.stop_timer),
            PaintedButton(self, "Pause or resume timer", self.timer.toggle),
        )
        self.timer_started = self.now
        self.timer_transition = 0.
        self.timer_from = self.resume_panel = ""
        self.timer_origin = (0., 0.)
        self.audio = {}
        self.endpoint: monitors.Endpoint | None = None
        self.endpoint_changed.connect(self.endpoint_volume, Qt.ConnectionType.QueuedConnection)
        self.privacy: tuple[tuple[str, ...], tuple[str, ...]] = ((), ())
        self.brightness: int | None = None
        self.bt_output = ""
        self.last_disconnect = -10.
        self.output_changed_at = -10.
        self.system = {}
        self.headset = None
        self.media_service = windows.Media()
        self.playback = PlaybackClock()
        self.media_revision = 0
        self.sync_next_report = False
        self.last_track_at: float | None = None
        self.output_delay = .15
        self.plain_lines: list[str] = []
        self.media = {}
        self.media_queue = []
        self.paused_since = 0
        self.art = QPixmap()
        self.previous_art = QPixmap()
        self.art_changed = 0
        self.skip_direction = 1
        self.skip_at = 0
        self.frame_handle = None
        self.scrubbing = False
        self.seek_preview = None
        self.lean = 0
        self.bubble_width = 0.0
        self.bubble_speed = 0.0
        self.cover_scale = 1.0
        self.place_row = -1
        self.bands = [0.0] * 5
        self.spectrum_stop = threading.Event()
        self.lines = []
        self.lyric_key = None
        self.line_index = -1
        self.line_changed = self.now
        self.transition_picker = False
        self.input.installEventFilter(self)
        self.volume_preview = {}
        self.volume_pending = []
        self.volume_drag = None
        self.volume_writing = False
        self.wheel_delta: dict[str, float] = {}
        self.wheel_zone = ""
        self.wheel_at = -10.
        self.brightness_target: int | None = None
        self.brightness_drag = None
        self.brightness_after = 0.
        self.volume_timer = QTimer(self, singleShot=True, interval=35)
        self.volume_timer.timeout.connect(self.write_volume)
        self.message = ("", "", None)
        self.transient = ""
        self.transient_until = 0
        self.weather_msg = "Getting the forecast…"
        self.report = None
        self.report_at = 0
        self.next_weather = 0
        self.weather_revision = 0
        self.release = {}
        self.update_msg = ""
        self.downloading = False
        self.percent = 0
        self.shelf = ShelfService(self.path.parent)
        self.cards = self.shelf.list()
        self.shelf.changed.connect(self.shelf_changed)
        self.undo_timer = QTimer(self, singleShot=True, interval=10_000)
        self.undo_timer.timeout.connect(self.shelf.expire_clear)
        self.undo_timer.timeout.connect(self.update)
        self.shelf.cleared.connect(self.show_undo)
        self.shelf.error.connect(self.shelf_error)
        self.shelf.highlight.connect(self.highlight_drop)
        # Opening a focusable panel can replace the HWND. Finish OLE first.
        self.shelf.dropped.connect(self.show_shelf, Qt.QueuedConnection)
        self.installEventFilter(self.shelf)
        self.sources = None
        self.dropping = False
        self.shelf_message = ""
        self.weather_motion = windows.animations_enabled()
        self.click_timer = QTimer(self, singleShot=True)
        self.click_timer.timeout.connect(lambda: self.shelf.copy(self.copy_id))
        self.input.setAcceptDrops(False)
        self.icons = {}
        self.busy = set()
        self.next_poll = {}
        self.areas = []
        self.capture = False
        self.contour_key = None
        self.shade = Shadow(self)
        self.frame = QTimer(self, interval=16)
        self.frame.setTimerType(Qt.PreciseTimer)
        self.frame.timeout.connect(self.tick)
        self.frame.start()
        self.layout_window()
        self.show()
        if services:
            if self.pref.startup and not windows.startup_enabled():
                try:
                    windows.set_startup(True)
                except OSError:
                    logging.getLogger(__name__).exception("Could not enable Start with Windows")
            if self.pref.shelf:
                self.shelf.import_files(self.pref.shelf[-10:])
                self.pref.shelf = []
                self.save()
            self.sources = ShelfSources(self.shelf, self.pref.save_text)
            self.sources.register(int(self.winId()))
            app = QApplication.instance()
            app.commitDataRequest.connect(lambda _: self.shelf.flush())
            self.bind_endpoint()
            app.aboutToQuit.connect(self.unbind_endpoint)
            app.aboutToQuit.connect(self.stop_shelf)
            app.aboutToQuit.connect(self.alarm.stop)

    def host_screen(self):
        return QApplication.primaryScreen()

    def open_quick(self) -> None:
        if self.held is not None and self.view in PILL_VIEWS | {"Quick"} and not self.ringing:
            self.held = None
            self.pull = self.lean = 0
            self.go(None if self.view == "Quick" else "Quick")

    def check_outside_click(self) -> None:
        # Only sample mouse buttons during an open panel. No desktop hook or grab.
        down = windows.mouse_down()
        if down and not self.outside_down and self.held is None and not self.dropping:
            point = self.mapFromGlobal(QCursor.pos())
            if not self.surface.contains(QPointF(point)):
                self.go(None)
        self.outside_down = down

    def finish_animated(self) -> bool:
        return self.pref.finish_motion and self.menu_motion

    def silence(self):
        if self.alarm:
            self.alarm.stop()

    def dismiss_timer(self):
        self.silence()
        self.ringing = False
        self.go(self.resume_panel)
        self.resume_panel = ""

    def finish_timer(self, woke: bool = False):
        self.last_ring = self.now
        if self.phase:
            previous = self.phase
            self.phase = "Break" if previous == "Focus" else "Focus"
            minutes = 5 if self.phase == "Break" else 25
            self.timer.start(minutes * 60)
            self.timer_started = self.now
            self.go(None)
            self.notify(previous + " complete", f"{self.phase} · {minutes} min")
        else:
            self.timer.stop()
            self.resume_panel = self.panel if self.panel != "TimerBig" else ""
            self.long_press.stop()
            self.ringing = True
            self.message = ("Time’s up", "Click to dismiss", None)
            self.go(None)
            self.windowHandle().setFlag(Qt.WindowType.WindowDoesNotAcceptFocus, False)
            self.activateWindow()
            self.setFocus()
        if self.alarm and self.pref.finish_sound and not self.pref.dnd:
            self.alarm.play(loop=not woke and self.ringing)

    def check_timer(self, resumed: bool = False):
        if self.alarm:
            self.alarm.collect()
        if self.ringing and self.now - self.last_ring >= 60:
            self.dismiss_timer()
        if self.timer.total and self.timer.remaining <= 0:
            self.finish_timer(woke=resumed or self.suspended)
        elif (self.alarm and self.timer.deadline and self.timer.seconds_left <= 3
              and not self.pref.dnd and self.pref.finish_sound and not self.suspended):
            self.alarm.prepare()
        elif self.alarm and self.timer.total and not self.timer.deadline:
            self.alarm.cancel_prepare()

    @property
    def timer_page(self):
        return "TimerBig" if self.timer.total else "TimerSet"

    def level_footer(self) -> bool:
        return (self.view in {"IdleBig", "MediaBig", "TimerBig"} and bool(self.wheel_zone)
                and self.transient == self.wheel_zone and self.now < self.transient_until
                and not self.pref.dnd)

    def content_size(self):
        w, h = SIZES[self.view]
        if self.level_footer():
            h += LEVEL_FOOTER
        if any(self.privacy):
            if self.view in ("Idle", "Media", "Timer"):
                w += 24
            elif self.view in ("IdleBig", "MediaBig", "TimerBig"):
                h += 24
        if self.view == "Place":
            h = max(157, 134 + 46 * len(self.search.results))
        if self.view == "MediaBig" and self.pref.lyrics and (self.lines or self.plain_lines):
            h += 84
        if self.view == "Media" and self.lines:
            w = max(w, min(390, 80 + len(self.current_lyric()[1][1]) * 7))
        if self.view == "Menu" and not self.pref.weather:
            h -= 46
        if self.view == "TimerSet" and not self.pref.presets:
            h -= 42
        if self.view == "Update" and self.release.get("tag_name"):
            h = 216
        if self.view == "Look":
            h = 128 + 46 * len(views.LOOK) + (61 if self.look_tiles else 0) + 16
        return w, h

    def target_size(self):
        w, h = self.content_size()
        if self.view not in COMPACT:
            available = self.host_screen().availableGeometry().height()
            h = min(
                h, max(40, int((available - self.pref.gap - 8) * 100 / self.pref.scale))
            )
        return w, h

    def bubble_parts(self):
        if self.view not in COMPACT:
            return []
        parts = []
        if self.timer.total and self.view != "Timer":
            parts.append((duration(self.timer.remaining), "TimerBig", 82))
        return parts

    def showEvent(self, event):
        super().showEvent(event)
        self.shade.show()

    def hideEvent(self, event):
        self.shade.hide()
        super().hideEvent(event)

    def shell_outline(self, width, height, scale, bubble_width, split):
        """Use the alpha contour for both the surface and its shadow."""
        shell = QPainterPath()
        radius = min(height / 2, width / 2, theme.PANEL_RADIUS * scale)
        shell.addRoundedRect(QRectF(0, 0, width, height), radius, radius)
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
        screen = self.host_screen().geometry()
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
        if self.view == "TimerBig":
            for x, button in zip((18, 86), self.timer_buttons):
                button.setGeometry(round(x * self.sx), round(18 * self.sy),
                                   round(56 * self.sx), round(56 * self.sy))
        self.page_scroll = min(self.page_scroll, self.content_size()[1] - self.target_size()[1])
        if self.view == "Menu":
            factor = self.sy
            self.menu_access.setGeometry(round(8*self.sx), round((45-self.page_scroll)*factor),
                                         round(296*self.sx), round(46*len(self.menu_access.actions())*factor))
            if getattr(self, "_menu_scale", None) != self.pref.scale:
                self._menu_scale = self.pref.scale
                self.menu_access.setStyleSheet(
                    "QMenu{padding:0;border:0} QMenu::item{padding:0;"
                    f"width:{round(296*scale)}px;height:{round(46*scale)}px;}}"
                )
        if self.view == "Place":
            if self.input.font().pixelSize() != round(14 * scale):
                self.input.setFont(theme.font(round(14 * scale)))
            self.input.setGeometry(
                round(15 * self.sx),
                round((40 - self.page_scroll) * self.sy),
                round(290 * self.sx),
                max(1, round(34 * self.sy)),
            )
        key = (round(w, 2), round(h, 2), round(total, 2), full_width, scale)
        if key != self.contour_key:
            self.surface, self.bubble_rect = self.shell_outline(
                w, h, scale, total, self.bubble_split
            )
            self.contour_key = key
        self.shade.sync(self, self.surface)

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
        if (key == "dnd" and value) or (key == "finish_sound" and not value):
            self.silence()
        if key == "dnd":
            if value and self.transient in ("Volume", "Brightness", "Headset", "Disconnected", "Charge"):
                self.transient = ""
            self.notify("Do Not Disturb " + ("on" if value else "off"), view="Focus")
        if key in ("weather", "place"):
            self.weather_revision += 1
            self.next_weather = 0
            self.report = None
            self.weather_msg = "Getting the forecast…"
        if key == "lyrics":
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

    def pick_transition(self) -> None:
        self.transition_picker = True
        self.keyboard = -1
        self.page_scroll = 0
        self.hits = []
        self.update()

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

    def switch(self, view):
        if view == self.view:
            return
        old_height = self.target_size()[1]
        self.long_press.stop()
        self.panel_transition = view in PANELS or self.view in PANELS
        if self.view == "Quick":
            self.quick_controls.hide()
        if view in PANELS:
            self.leave_timer.stop()
            self.outside_down = windows.mouse_down()
        if self.panel == "Place":
            self.input.setVisible(view == "Place")
            if view == "Place":
                self.input.setFocus()
        if view not in WHEEL_VIEWS or (view not in LEVEL_VIEWS and view != self.view):
            self.wheel_delta.clear()
            self.wheel_zone = ""
        if view != "Quick":
            self.brightness_drag = None
        self.timer_from = self.view
        self.timer_origin = (self.visual_w, self.visual_h)
        self.timer_transition = 0.
        if self.menu_motion:
            if {view, self.view} == {"Timer", "TimerBig"}:
                self.timer_transition = timer_ui.RESIZE
            elif self.ringing and self.view in ("Timer", "TimerBig") and self.finish_animated():
                self.timer_transition = timer_ui.FADE
        focus_overlays = ("Volume", "Timer", "Notice", "Disconnected")
        if view in focus_overlays or self.view in focus_overlays:
            # Accept keyboard focus on click without activating the HUD on external changes.
            self.windowHandle().setFlag(
                Qt.WindowDoesNotAcceptFocus,
                view not in FOCUS_PAGES and view not in ("Volume", "Place", "Timer", "Disconnected") and not self.ringing,
            )
        self.setToolTip("")
        self.view = view
        for button in self.timer_buttons:
            button.setVisible(view == "TimerBig")
        if view == "Quick":
            self.setAccessibleName("Quick Actions")
        elif view == "TimerBig":
            self.setAccessibleName("Timer. Stop timer or pause and resume with Space")
        elif view == "Timer":
            self.setAccessibleName("Timer. Click to expand")
        elif self.ringing:
            self.setAccessibleName("Time’s up. Click to dismiss")
        else:
            self.setAccessibleName("Dynamic Island")
        self.row_effects.clear()
        if view == "Menu":
            self.menu_access.sync(self, views.menu_rows(self))
        self.menu_access.setVisible(view == "Menu")
        self.page_scroll = 0
        self.growing = self.target_size()[1] >= old_height
        if self.frame.isActive():
            self.frame.setInterval(16)
        self.changed = time.monotonic() if self.panel_transition else self.now
        self.keyboard = -1
        self.hits = []
        self.update()

    def go(self, page):
        self.transition_picker = False
        if page and self.ringing:
            self.silence()
            self.ringing = False
            self.resume_panel = ""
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
        if self.panel in FOCUS_PAGES and page != self.panel:
            self.setWindowFlag(Qt.WindowDoesNotAcceptFocus, True)
            self.show()
        self.transient = ""
        self.panel = page or ""
        if page == "Weather":
            self.weather_motion = windows.animations_enabled()
        if page in FOCUS_PAGES:
            self.menu_motion = windows.animations_enabled()
        if page in ("Shelf", "MediaBig", "Quick"):
            self.next_poll["audio"] = 0
        if page in FOCUS_PAGES:
            self.setWindowFlag(Qt.WindowDoesNotAcceptFocus, False)
            self.show()
            self.activateWindow()
            self.setFocus()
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
        elif self.transient == "Disconnected" and self.now < self.transient_until:
            view = "Disconnected"
        elif self.transient == "Headset" and self.headset and self.now < self.transient_until:
            view = "Headset"
        elif self.panel:
            view = self.panel
        elif self.ringing:
            view = "Notice"
        elif self.volume_drag:
            view = "Volume"
        elif self.transient and self.transient != "Headset" and self.now < self.transient_until:
            view = self.transient
        elif self.downloading:
            view = "Loading"
        elif self.media_active():
            view = "Media"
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
            self.dismiss_timer()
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
                else "TimerBig"
                if self.timer.total
                else "IdleBig"
            )

    def notify(self, title, detail="", action=None, view="Notice", seconds=3):
        if self.view in ("Headset", "Disconnected") and view in ("Volume", "Toast", "Brightness"):
            return
        if self.ringing or (self.pref.dnd and view in ("Charge", "Toast", "Headset", "Volume", "Brightness", "Disconnected")):
            return
        self.message = (title, detail, action)
        if view == self.view == "Headset":
            self.changed = self.now  # A second device can replace a still-visible popup.
        self.transient = view
        self.transient_until = self.now + seconds
        self.resolve()

    def alert(self, title, detail=""):
        if self.view == "Quick":
            from PySide6.QtWidgets import QToolTip

            QToolTip.showText(self.mapToGlobal(self.rect().bottomLeft()), title, self)
            return
        self.go(None)
        self.notify(title, detail)

    def minutes_by(self, step):
        self.set_minutes(self.minutes + step)

    def set_minutes(self, value):
        self.minutes = min(99, max(1, value))

    def start_timer(self, seconds: float, pomodoro: bool = False):
        self.silence()
        self.phase = "Focus" if pomodoro else ""
        self.ringing = False
        self.now = self.timer_started = time.monotonic()
        self.timer.start(seconds)
        self.go(None)

    def stop_timer(self):
        self.silence()
        self.phase = ""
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
        if self.view in PANELS:
            self.check_outside_click()
        self.flush_wheel()
        self.check_timer()
        if self.services:
            self.poll()
        self.resolve()
        if not self.capture:
            hidden = (
                self.now < self.hidden_until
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
        elif (self.menu_motion and self.view in COMPACT and self.underMouse() and not self.volume_drag
              and (self.view != "Timer" or not self.timer_transition)):
            factor = .97 if self.held is not None else 1.03
            tw *= factor
            th *= factor
        target_bubble = sum(width for _, _, width in self.bubble_parts())
        if not self.menu_motion:
            self.bubble_width, self.bubble_speed = target_bubble, 0.
            self.cover_scale = 1.0 if self.media.get("playing") else .82
        self.bubble_speed += (
            (target_bubble - self.bubble_width) * 280 - self.bubble_speed * 26
        ) * dt
        self.bubble_width = max(0, self.bubble_width + self.bubble_speed * dt)
        self.cover_scale += (
            (1.0 if self.media.get("playing") else 0.82) - self.cover_scale
        ) * min(1, dt * 12)
        if self.services:
            handle = int(self.winId())
            if handle != self.frame_handle:
                windows.disable_frame(handle)
                self.frame_handle = handle
                if self.sources:
                    self.sources.register(handle)
        kw, dw, kh, dh = (330, 27, 220, 23) if self.growing else (260, 27, 400, 33)
        if self.panel_transition:
            t = min(1., max(0., (self.now - self.changed) / PANEL_TIME))
            ease = 1 - (1 - t) ** 3 if self.menu_motion else 1.
            start_w, start_h = self.timer_origin
            self.visual_w = start_w + (tw - start_w) * ease
            self.visual_h = start_h + (th - start_h) * ease
            self.vw = self.vh = dt = 0.
            if t == 1:
                self.panel_transition = False
        elif self.timer_transition:
            t = min(1., max(0., (self.now - self.changed) / self.timer_transition))
            ease = t * t * (3 - 2 * t)
            start_w, start_h = self.timer_origin
            self.visual_w = start_w + (tw - start_w) * ease
            self.visual_h = start_h + (th - start_h) * ease
            self.vw = self.vh = dt = 0.
            if t == 1:
                self.timer_transition = 0.
        elif not self.menu_motion:
            self.visual_w, self.visual_h = tw, th
            self.vw = self.vh = 0
        while dt > 0:
            step = min(dt, 1 / 240)
            self.vw += ((tw - self.visual_w) * kw - self.vw * dw) * step
            self.vh += ((th - self.visual_h) * kh - self.vh * dh) * step
            self.visual_w += self.vw * step
            self.visual_h += self.vh * step
            dt -= step
        self.layout_window()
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
        )
        self.frame.setInterval(
            80
            if idle and self.view not in PANELS and not moving and self.now - self.changed > 0.5 and not self.held
            and self.brightness_target is None and self.now - self.wheel_at > .4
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

        self.jobs.submit(work, deliver, audio=key == "audio")

    def due(self, key, seconds):
        if self.now < self.next_poll.get(key, 0) or key in self.busy:
            return False
        self.next_poll[key] = self.now + seconds
        return True

    def nativeEvent(self, event_type, message):
        if event_type == b"windows_generic_MSG" and hasattr(self, "next_poll"):
            from ctypes.wintypes import MSG

            msg = MSG.from_address(int(message))
            if msg.message == 0x0218:  # WM_POWERBROADCAST
                self.next_poll["system"] = 0
                if msg.wParam == 4:
                    self.suspended = True
                    self.silence()
                    self.shelf.flush()
                elif msg.wParam in (7, 18):
                    self.suspended = False
                    self.now = time.monotonic()
                    self.invalidate_media()
                    self.check_timer(resumed=True)
                    if self.sources:
                        self.sources.restart()
            elif msg.message == 0x02B1 and msg.wParam == 8 and self.sources:
                self.sources.restart()  # WTS_SESSION_UNLOCK
            elif msg.message in (0x0011, 0x0016):
                self.shelf.flush()
        return super().nativeEvent(event_type, message)

    def poll(self):
        if self.pref.privacy_dots and self.due("privacy", 2):
            self.job("privacy", monitors.privacy, self.on_privacy)
        self.poll_brightness()
        if self.audio and self.due("connections", .75):
            self.job("connections", windows.connected_bluetooth, self.on_connections)
        if not self.volume_preview and self.due("audio", 0.2):
            source = self.volume_source()
            self.job("audio", lambda: windows.audio_state(source), self.on_audio)
        if self.due("system", 3):
            self.job("system", windows.status, self.on_system)
        if self.due("headset", 5) and self.audio:
            device = self.audio["device"]
            self.job(
                "headset",
                lambda: asyncio.run(windows.headset(device)),
                lambda r, e: self.on_headset(device, r, e),
            )
        if self.media_service.changed.is_set():
            self.media_service.changed.clear()
            self.next_poll["media"] = 0
        if self.media_queue and "media" not in self.busy:
            action, arg = self.media_queue.pop(0)
            self.read_media(action, arg)
        elif self.due("media", .2 if self.media else .4):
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

    def bind_endpoint(self) -> None:
        self.unbind_endpoint()
        try:
            self.endpoint = monitors.Endpoint(self.endpoint_changed.emit)
        except (OSError, AttributeError, RuntimeError):
            self.endpoint = None

    def unbind_endpoint(self) -> None:
        if self.endpoint:
            self.endpoint.close()
            self.endpoint = None

    def endpoint_volume(self, name: str, volume: int, muted: bool) -> None:
        if self.jobs.closing or name != self.audio.get("device"):
            return
        self.audio.update(volume=volume, muted=muted)
        if self.pref.level_popups and not self.volume_drag and self.now - self.wheel_at >= 1.5:
            self.notify("Volume", view="Volume", seconds=1.5)

    def poll_brightness(self) -> None:
        # Serialize WMI reads and writes so an older poll cannot undo a drag.
        if "brightness" in self.busy or self.now < self.brightness_after:
            return
        target = self.brightness_target
        if target is None:
            if self.brightness_drag or not self.due("brightness", .6 if self.brightness is not None else 20):
                return
        else:
            self.brightness_target = None
            self.brightness_after = self.now + .05
            self.next_poll["brightness"] = self.now + .6
        screen = self.host_screen().name()

        def done(level, error):
            if self.brightness_target is None and not self.brightness_drag:
                self.on_brightness(level, error, written=target is not None)

        self.job("brightness", lambda: monitors.brightness(screen, target), done)

    def on_brightness(self, level: int | None, error, *, written=False) -> None:
        previous, self.brightness = self.brightness, level
        if level is None:
            if self.transient == "Brightness":
                self.transient = ""
                self.resolve()
            return
        if (not written and previous is not None and previous != level and self.pref.level_popups
                and self.now - self.wheel_at >= 1.5):
            self.notify("Brightness", view="Brightness", seconds=1.5)

    def set_brightness(self, value: int) -> None:
        if self.brightness is not None:
            self.brightness_target = self.brightness = max(0, min(100, value))
            self.update()

    def drag_brightness(self, x: float) -> None:
        rect = self.brightness_drag
        self.set_brightness(round(100 * (x - rect.left()) / rect.width()))

    def on_privacy(self, apps, error) -> None:
        if apps is not None:
            self.privacy = apps

    def on_connections(self, names: set[str], error) -> None:
        if error or names is None:
            return
        device = self.audio.get("device", "")
        old = self.bt_output
        active = next((name for name in names if name.casefold() in device.casefold()), "")
        if old and old not in names:
            self.bt_output = ""
            self.on_headset(device, None, None)
            if self.now - self.last_disconnect >= 2:
                self.last_disconnect = self.now
                playing = self.pref.auto_pause and self.media.get("playing")
                source = self.media.get("source")
                if playing:
                    self.media_action("pause", source)
                if not self.pref.dnd:
                    action = (lambda: self.resume_audio(source)) if playing else None
                    self.notify("Headset disconnected", old, action, view="Disconnected", seconds=4)
        if old and not active and self.now - self.output_changed_at > 2:
            self.bt_output = ""
        if active:
            self.bt_output = active
            if not self.headset:
                self.on_headset(device, (active, None), None)
                self.next_poll["headset"] = 0

    def resume_audio(self, source: str | None) -> None:
        self.transient = ""
        self.resolve()
        self.media_action("play", source)

    def on_audio(self, data, error):
        if not data:
            return
        old, self.audio = self.audio, data
        if old and old["device"] != data["device"]:
            self.spectrum_stop.set()
            self.output_delay = .15
            if self.services:
                self.bind_endpoint()
            self.output_changed_at = self.now
            self.next_poll["connections"] = 0
            self.on_headset(data["device"], None, None)
            self.next_poll["headset"] = 0
            if not self.bt_output and self.pref.bluetooth and not self.pref.dnd:
                self.notify("Audio output changed", data["device"])
        elif (old and not self.endpoint and self.now - self.wheel_at >= 1.5
              and (data["volume"], data["muted"]) != (old["volume"], old["muted"])):
            self.notify("Volume", view="Volume", seconds=1.5)

    def on_system(self, data, error):
        if not data:
            return
        old, self.system = self.system, data
        charge = data.get("charge")
        full = False
        if not charge or not charge[0] or charge[1] < 95:
            self.full_sent = False
        elif charge[1] >= 100 and not self.full_sent:
            self.full_sent = full = True
            if self.pref.battery and not self.pref.dnd:
                self.notify("Battery full, unplug", view="Charge", seconds=2)
        if not old:
            return
        if data["charge"] and old["charge"]:
            plugged, pct = data["charge"]
            was_plugged, previous = old["charge"]
            if (plugged or was_plugged) and pct > previous:
                self.battery_sent = {n for n in self.battery_sent if n >= pct}
            crossed = {n for n in (20, 10) if previous > n >= pct and not plugged}
            low = crossed - self.battery_sent
            self.battery_sent.update(crossed)
            if not full and self.pref.battery and (low or plugged != was_plugged):
                label = "Low battery" if low else "Charging" if plugged else "On battery"
                self.notify(f"{label}   {pct}%", view="Charge", seconds=2)
        if self.pref.network and not self.pref.dnd:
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
        if not data and self.bt_output and self.bt_output.casefold() in device.casefold():
            data = (self.bt_output, None)
        old, self.headset = self.headset, data
        if not data and self.transient == "Headset":
            self.transient = ""
            self.resolve()
        if not data or not self.pref.bluetooth:
            return
        name, pct = data
        low = pct is not None and pct <= 20
        crossed = old and old[1] is not None and pct is not None and any(
            old[1] > threshold >= pct for threshold in (10, 20))
        if not old or old[0] != name or crossed:
            detail = "Low battery" if low else "Connected"
            if pct is not None:
                detail += f"  ·  {pct}%"
            self.notify(name, detail, view="Headset", seconds=gadget.STAY)

    def invalidate_media(self) -> None:
        self.media_revision += 1
        self.sync_next_report = True
        self.next_poll["media"] = 0

    def media_action(self, action, arg=None):
        if action == "seek":
            self.playback.seek(arg, time.monotonic())
        self.invalidate_media()
        if action in ("previous", "next"):
            self.skip_direction = -1 if action == "previous" else 1
            self.skip_at = self.now
        self.media_queue.append((action, arg))

    def read_media(self, action="read", arg=None):
        revision = self.media_revision

        def done(data, error):
            if revision != self.media_revision:
                return
            if error:
                if action != "read" and not (action == "pause" and self.pref.dnd):
                    self.alert("Media control unavailable")
                return
            if data:
                track = (data["source"], data["title"], data["artist"])
                if not self.playback.report(
                    track, data["at"], data.get("stamp", data["at"]), data["position"],
                    data["playing"], data.get("rate", 1.), data.get("buffering", False),
                    self.sync_next_report,
                ):
                    return
            else:
                self.playback = PlaybackClock()
            self.sync_next_report = False
            old, self.media = self.media, data or {}
            # A paused session discovered at startup is not a new track event.
            stale = not old and self.timer.total and not self.media.get("playing")
            if self.media.get("playing") or old.get("playing") or (not old and self.media and not stale):
                self.paused_since = self.now
            key = lambda m: (m.get("source"), m.get("title"), m.get("artist"))
            if key(old) != key(self.media):
                self.previous_art = self.art
                self.art_changed = self.now
                self.art = QPixmap()
                if self.media.get("art"):
                    self.art.loadFromData(self.media["art"])
                self.load_lyrics()
                if self.media.get("title"):
                    self.track_notice()
            elif self.media and abs(self.media["length"] - old.get("length", 0)) > 3:
                self.load_lyrics()
            if action == "cycle" and self.media:
                self.notify("Media source", self.media["source"])
            if self.panel == "MediaBig" and not self.media:
                self.go("IdleBig")
            if self.media.get("playing") and self.due("spectrum", 6):
                self.spectrum_stop.clear()
                device = self.audio.get("device", "")
                self.job(
                    "spectrum",
                    lambda: windows.spectrum(self.spectrum_stop, self.jobs.levels.emit,
                                             lambda delay: self.jobs.latency.emit(device, delay)),
                    lambda r, e: None,
                )
            if not self.media.get("playing"):
                self.spectrum_stop.set()
                self.bands = [0.0] * 5

        self.job(
            "media", lambda: asyncio.run(self.media_service.run(action, arg)), done
        )

    def track_notice(self) -> None:
        previous, self.last_track_at = self.last_track_at, self.now
        busy = self.transient and self.transient != "Toast" and self.now < self.transient_until
        if (previous is None or self.now - previous < 1 or busy or self.ringing
                or self.pref.dnd or self.panel or self.volume_drag):
            return
        self.notify(self.media["title"], self.media["artist"], view="Toast", seconds=2)

    def set_latency(self, device: str, delay: float) -> None:
        if device == self.audio.get("device"):
            self.output_delay = delay

    def set_levels(self, levels):
        self.bands = levels

    def load_lyrics(self):
        m = self.media
        self.lines = []
        self.plain_lines = []
        self.line_index = -1
        key = (
            m.get("title"),
            m.get("artist"),
            self.pref.lyrics,
            m.get("length", 0),
        )
        self.lyric_key = key
        if self.services and self.pref.lyrics and key[0] and key[1]:

            def done(r, e):
                if self.lyric_key == key:
                    self.lines, plain = r or ([], "")
                    self.plain_lines = plain.splitlines()

            self.jobs.submit(
                lambda: lyrics.lyrics(key[0], key[1], key[3]), done
            )

    def position(self):
        m = self.media
        if self.scrubbing and self.seek_preview is not None:
            return self.seek_preview
        if self.playback.track:
            return max(0., min(m.get("length") or float("inf"), self.playback.position(self.now)))
        return min(
            m.get("length", 0),
            m.get("position", 0)
            + (max(0, self.now - m.get("at", self.now)) if m.get("playing") else 0),
        )

    def current_lyric(self):
        pos = self.position()
        if self.bt_output or self.headset:
            pos -= self.output_delay * self.media.get("rate", 1.)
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

    def seek(self):
        length = self.media.get("length", 0)
        if length > 0:
            frac = max(
                0, min(1, (self.pointer.x() - 61) / (self.target_size()[0] - 122))
            )
            self.media_action("seek", frac * length)

    def leave_collapse(self):
        if (
            not self.dropping
            and not self.underMouse()
            and not self.menu_modal
            and self.keyboard < 0
            and not (self.panel == "Place" and self.input.hasFocus())
        ):
            self.go(None)

    def leaveEvent(self, event):
        self.pointer = QPointF(-100, -100)
        if self.panel and self.view not in PANELS | {"Headset", "Disconnected"}:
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
        p.fillPath(self.surface, QColor(theme.BLACK))
        p.scale(self.sx, self.sy)
        w, h = self.target_size()
        radius = min(theme.PANEL_RADIUS, h / 2)
        path = QPainterPath()
        path.addRoundedRect(QRectF(0, 0, w, h), radius, radius)
        p.save()
        p.setClipPath(path)
        if self.panel_transition:
            t = min(1., max(0., (self.now - self.changed) / PANEL_TIME))
            p.setOpacity(1 - (1 - t) ** 3)
        elif self.panel and self.view not in PANELS and self.view not in ("Headset", "Disconnected", "TimerBig"):
            fade = min(1, (self.now - self.changed) / 0.19)
            p.setOpacity(max(0.08, fade))
            if self.menu_motion:
                p.translate((1 - fade) * 11, 0)
        c = Canvas(self, p)
        self.hits = []
        p.translate(0, -self.page_scroll)
        footer = self.level_footer()
        if footer:
            c.h -= LEVEL_FOOTER
        views.draw(self, c)
        if footer:
            views.level_popup(self, c, self.wheel_zone, h - LEVEL_FOOTER)
        elapsed = self.now - self.wheel_at
        if self.wheel_zone and self.view in WHEEL_VIEWS and self.menu_motion and 0 <= elapsed < .4:
            x = 0 if self.wheel_zone == "Brightness" else w / 2
            c.box(x, 0, w / 2, h, theme.alpha(WHITE, .08 * (1 - elapsed / .4)))
        if self.dropping:
            p.fillPath(path, theme.alpha(ACCENT, .15))
        if 0 <= self.keyboard < len(self.hits):
            rect = self.hits[self.keyboard][0].translated(0, self.page_scroll)
            c.focus_ring(rect, 17 if self.hits[self.keyboard][1] == "Back" else 15)
        elif self.view == "Place" and self.input.hasFocus() and self.place_row < 0:
            c.focus_ring(QRectF(15, 40, 290, 34), 12)
        p.restore()
        p.setBrush(Qt.NoBrush)
        p.resetTransform()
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
                inset = 20
                timer_ui.hourglass(p, x + 15 * scale, 17 * scale, 16 * scale,
                                   self.timer.remaining / max(1, self.timer.total))
                c.text(
                    x + inset * scale,
                    0,
                    (width - inset) * scale,
                    34 * scale,
                    label,
                    round(13 * scale),
                    timer_ui.AMBER,
                    True,
                    "center",
                )
                x += width * scale
        p.end()

    def contextMenuEvent(self, event):
        if self.view in PILL_VIEWS:
            event.accept()
        else:
            super().contextMenuEvent(event)

    def mousePressEvent(self, e):
        if self.ringing:
            self.dismiss_press = e.button()
            self.dismiss_timer()
            return
        if e.button() in (Qt.MiddleButton, Qt.RightButton):
            if self.view in PILL_VIEWS or self.view == "Quick" or (self.view == "Menu" and e.button() == Qt.RightButton):
                e.accept()
            else:
                e.ignore()
            return
        self.pointer = QPointF(e.position().x() / self.sx, e.position().y() / self.sy)
        if e.button() == Qt.LeftButton:
            self.held = e.globalPosition()
            self.press_at = self.now
            for r, label, _ in self.hits:
                if r.contains(self.pointer):
                    if label == "Brightness":
                        self.brightness_drag = r
                        self.drag_brightness(self.pointer.x())
                        return
                    if label in ("System volume", "Player volume"):
                        self.volume_drag = (r, self.volume_source())
                        self.drag_volume(self.pointer.x())
                        return
                    if label == "Seek":
                        self.scrubbing = True
                        self.seek_preview = self.media.get("length", 0) * max(
                            0,
                            min(
                                1,
                                (self.pointer.x() - 61) / (self.target_size()[0] - 122),
                            ),
                        )
                    if self.view == "Shelf" and label in self.icons:
                        self.drag_id = label
                    if self.view == "Look" and 137 <= self.pointer.x() <= 257 and label in ("Island size", "Top gap"):
                        self.drag_slider = "scale" if label == "Island size" else "gap"
            if (self.view in PILL_VIEWS | {"Quick"} and self.pref.quick_actions
                    and not self.scrubbing and not self.dropping):
                self.long_press.start()
            self.update()

    def mouseMoveEvent(self, e):
        if self.keyboard >= 0:
            self.keyboard = -1
            if self.view == "Menu":
                self.menu_access.setActiveAction(None)
            self.update()
        self.pointer = QPointF(e.position().x() / self.sx, e.position().y() / self.sy)
        if self.held is not None:
            delta = e.globalPosition() - self.held
            if math.hypot(delta.x(), delta.y()) > 4:
                self.long_press.stop()
            if (
                self.drag_id
                and delta.manhattanLength() > QApplication.startDragDistance()
            ):
                item_id = self.drag_id
                self.drag_id = self.held = None
                self.drag_out(item_id)
            elif self.brightness_drag:
                self.drag_brightness(self.pointer.x())
            elif self.volume_drag:
                self.drag_volume(self.pointer.x())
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
        if self.view in ("Menu", "Settings", "Look") or hovered == "Back":
            hovered = ""
        if hovered != self.toolTip():
            self.setToolTip(hovered)

    def mouseReleaseEvent(self, e):
        if self.dismiss_press == e.button():
            self.dismiss_press = None
            return
        if e.button() in (Qt.MiddleButton, Qt.RightButton):
            if self.held is not None or self.dropping or self.ringing:
                e.ignore()
                return
            target = "Quick" if e.button() == Qt.MiddleButton else "Menu"
            if self.view in PILL_VIEWS or self.view == target or self.view == "Quick":
                self.go(None if self.view == target else target)
                e.accept()
            else:
                e.ignore()
            return
        self.long_press.stop()
        start = self.held
        self.held = self.drag_slider = self.drag_id = None
        self.pull = self.lean = 0
        if self.brightness_drag:
            self.drag_brightness(e.position().x() / self.sx)
            self.brightness_drag = None
            return
        if self.volume_drag:
            source = self.volume_drag[1]
            self.drag_volume(e.position().x() / self.sx)
            if source != self.volume_source():
                self.volume_preview.pop(source, None)
            self.volume_drag = None
            self.next_poll["audio"] = 0
            return
        if self.scrubbing:
            self.scrubbing = False
            if e.button() == Qt.LeftButton and self.seek_preview is not None:
                self.media_action("seek", self.seek_preview)
            self.seek_preview = None
            return
        if self.ringing:
            self.dismiss_timer()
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
        self.long_press.stop()
        delta = e.angleDelta().y() or e.pixelDelta().y()
        if not delta or self.volume_drag or self.brightness_drag:
            e.ignore()
            return
        step = 1 if delta > 0 else -1
        if self.view in WHEEL_VIEWS and e.modifiers() & Qt.ControlModifier:
            self.media_action("cycle", -step)
        elif self.content_size()[1] > self.target_size()[1]:
            limit = self.content_size()[1] - self.target_size()[1]
            self.keyboard = -1
            self.page_scroll = max(0, min(limit, self.page_scroll - step * 40))
            self.layout_window()
            self.update()
        elif self.view == "TimerSet":
            self.minutes_by(step)
        elif self.view == "Look":
            y = self.pointer.y()
            if 36 <= y < 82:
                self.change("scale", max(85, min(130, self.pref.scale + 5 * step)))
            elif 82 <= y < 128:
                self.change("gap", max(0, min(24, self.pref.gap + 2 * step)))
        elif self.services and self.view in WHEEL_VIEWS:
            width = self.sx * self.target_size()[0]
            x = e.position().x()
            zone = "Brightness" if x < width / 2 else "Volume"
            if not 0 <= x < width or (zone == "Brightness" and self.brightness is None):
                e.ignore()
                return
            # Qt reports positive deltas for up. Keep fractional input per half.
            # Reinsert so the most recently scrolled zone owns the single popup.
            self.wheel_delta[zone] = self.wheel_delta.pop(zone, 0.) - delta
            if self.frame.interval() > 16:
                self.frame.setInterval(16)
        else:
            e.ignore()
            return
        e.accept()

    def flush_wheel(self) -> None:
        # 120 angle units per notch, two percentage points per notch.
        active = ""
        for zone, delta in self.wheel_delta.items():
            step = int(delta / 60)
            if not step:
                continue
            self.wheel_delta[zone] -= step * 60
            if zone == "Brightness":
                if self.brightness is None:
                    continue
                self.set_brightness(self.brightness + step)
            else:
                self.set_volume(step, feedback=False)
            active = zone
        if active:
            self.wheel_zone = active
            self.wheel_at = self.now
            if self.pref.level_popups:
                self.notify(active, view=active, seconds=1.5)

    def focusInEvent(self, event):
        self.next_poll["audio"] = 0
        super().focusInEvent(event)

    def volume_source(self):
        if self.panel == "MediaBig" and self.pref.app_volume:
            return self.media.get("source") or ""
        return ""

    def volume_state(self):
        source = self.volume_source()
        if source in self.volume_preview:
            return self.volume_preview[source]
        if self.panel == "MediaBig" and self.pref.app_volume:
            player = self.audio.get("player", {})
            return player if player.get("source") == source else {}
        return self.audio

    def drag_volume(self, x):
        rect, source = self.volume_drag
        if source == self.volume_source():
            self.set_volume(level=round(100 * (x - rect.left()) / rect.width()))

    def set_volume(self, step=None, *, level=None, feedback=True):
        if not self.services:
            return
        source = self.volume_source()
        if self.panel == "MediaBig" and self.pref.app_volume and not source:
            return
        state = self.volume_state()
        current = state.get("volume", 0)
        muted = state.get("muted", False)
        if level is None and step is None:
            change = ("mute", 0)
            muted = not muted
        else:
            current = max(0, min(100, current + step if level is None else level))
            change = ("step", step) if level is None else ("set", current)
            muted = muted and not current
        # Keep mute commands ordered. Collapse successive slider positions or wheel ticks.
        if self.volume_pending and self.volume_pending[-1][0] == source:
            previous = self.volume_pending[-1][1]
            if "mute" not in (previous[0], change[0]):
                self.volume_pending.pop()
                if previous[0] == change[0] == "step":
                    change = ("step", previous[1] + step)
                else:
                    change = ("set", current)
        self.volume_pending.append((source, change))
        self.volume_preview[source] = {"volume": current, "muted": muted}
        if not self.volume_timer.isActive():
            self.volume_timer.start()
        if feedback and not self.panel:
            self.notify("Volume", view="Volume", seconds=1.5)
        self.update()

    def write_volume(self):
        if not self.volume_pending or self.volume_writing:
            return
        source, change = self.volume_pending.pop(0)
        self.volume_writing = True

        def done(state, error):
            self.volume_writing = False
            dragging = self.volume_drag and self.volume_drag[1] == source
            if not dragging and not any(key == source for key, _ in self.volume_pending):
                self.volume_preview.pop(source, None)
            if error:
                self.volume_preview.pop(source, None)
                self.volume_pending = [item for item in self.volume_pending if item[0] != source]
                self.volume_drag = None
                self.alert("Volume control unavailable", "Check the active player." if source
                           else "Check the Windows output device.")
            else:
                self.on_audio(state, None)
            if self.volume_pending and not self.volume_timer.isActive():
                self.volume_timer.start()
            self.update()

        self.jobs.submit(lambda: windows.audio_state(source, change), done, audio=True)

    def keyPressEvent(self, e):
        if self.view == "Disconnected" and e.key() in (Qt.Key_Return, Qt.Key_Space) and self.message[2]:
            self.message[2]()
            return
        if self.ringing and e.key() in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space, Qt.Key_Escape):
            self.dismiss_timer()
            return
        if self.view in ("TimerBig", "Timer"):
            if e.key() == Qt.Key_Space:
                if not e.isAutoRepeat():
                    self.timer.toggle()
                    self.update()
                return
            if e.key() == Qt.Key_Escape:
                self.stop_timer()
                return
            if self.view == "Timer" and e.key() in (Qt.Key_Return, Qt.Key_Enter):
                self.open_main()
                return
            if self.view == "TimerBig" and e.key() in (Qt.Key_Tab, Qt.Key_Backtab, Qt.Key_Left, Qt.Key_Right):
                self.keyboard = 1 if self.keyboard == 0 else 0
                self.update()
                return
        if self.view == "Look" and 0 <= self.keyboard < len(self.hits) and e.key() in (Qt.Key_Left, Qt.Key_Right):
            label = self.hits[self.keyboard][1]
            step = 1 if e.key() == Qt.Key_Right else -1
            if label == "Island size":
                self.change("scale", max(85, min(130, self.pref.scale + step * 5)))
            elif label == "Top gap":
                self.change("gap", max(0, min(24, self.pref.gap + step * 2)))
            return
        if self.view == "Quick" and 0 <= self.keyboard < len(self.hits) and e.key() in (Qt.Key_Left, Qt.Key_Right):
            label = self.hits[self.keyboard][1]
            delta = 2 if e.key() == Qt.Key_Right else -2
            if label == "Brightness" and self.brightness is not None:
                self.set_brightness(self.brightness + delta)
            elif label == "System volume":
                self.set_volume(delta)
            if label in self.quick_controls.levels:
                return
        if self.view in ("MediaBig", "Volume") and not self.volume_drag:
            if e.key() in (Qt.Key_Plus, Qt.Key_Equal, Qt.Key_Right, Qt.Key_Minus, Qt.Key_Left):
                self.set_volume(-2 if e.key() in (Qt.Key_Minus, Qt.Key_Left) else 2)
                e.accept()
                return
            if e.key() == Qt.Key_M and not e.isAutoRepeat():
                self.set_volume()
                e.accept()
                return
        if e.key() == Qt.Key_Escape:
            back = {"Place": "Weather", "Settings": "Settings" if self.transition_picker else "Menu", "Look": "Settings"}
            self.go(back.get(self.panel))
        elif self.hits and (e.key() in (Qt.Key_Down, Qt.Key_Up) or
                (self.view in ("Shelf", "Quick", "Menu") and e.key() in (Qt.Key_Left, Qt.Key_Right))):
            step = 1 if e.key() in (Qt.Key_Down, Qt.Key_Right) else -1
            if self.view == "Menu":
                self.pointer = QPointF(-100, -100)
            if self.keyboard < 0:
                self.keyboard = 0 if step > 0 else len(self.hits) - 1
            else:
                self.keyboard = (self.keyboard + step) % len(self.hits)
            if self.view == "Menu":
                self.menu_access.setActiveAction(self.menu_access.actions()[self.keyboard])
            rect = self.hits[self.keyboard][0]
            height = self.target_size()[1]
            margin = 60 if self.view == "Settings" else 8
            if self.keyboard == 0:
                self.page_scroll = 0
            else:
                self.page_scroll += int(min(0, rect.top() - margin) + max(0, rect.bottom() + 16 - height))
            self.page_scroll = max(0, min(self.content_size()[1] - height, self.page_scroll))
            self.update()
        elif self.view == "Shelf" and 0 <= self.keyboard < len(self.hits) and self.hits[self.keyboard][1] in self.icons:
            item_id = self.hits[self.keyboard][1]
            if e.key() == Qt.Key_Delete:
                self.shelf.remove(item_id)
            elif e.key() in (Qt.Key_Return, Qt.Key_Enter):
                self.shelf.open(item_id)
            elif e.key() in (Qt.Key_Space, Qt.Key_C):
                self.shelf.copy(item_id)
        elif e.key() in (Qt.Key_Return, Qt.Key_Enter) and 0 <= self.keyboard < len(
            self.hits
        ):
            self.hits[self.keyboard][2]()

    def closeEvent(self, event):
        self.quick_controls.hide()
        self.unbind_endpoint()
        self.media_service.close()
        self.timer.stop()
        self.ringing = False
        self.silence()
        self.long_press.stop()
        self.frame.stop()
        self.volume_timer.stop()
        self.stop_shelf()
        self.jobs.closing = True
        self.jobs.audio.shutdown(wait=False, cancel_futures=True)
        self.spectrum_stop.set()
        self.debounce.stop()
        self.leave_timer.stop()
        super().closeEvent(event)
        self.closed.emit()

    def stop_shelf(self):
        if self.sources:
            self.sources.stop()
        self.undo_timer.stop()
        self.click_timer.stop()
        self.shelf.close()

    def shelf_changed(self, cards):
        self.cards = cards
        self.icons = {card.id: self.icons.get(card.id) for card in cards}
        self.keyboard = -1
        self.update()

    def shelf_error(self, message):
        if self.view == "Shelf":
            self.shelf_message = message
            QTimer.singleShot(3000, self.clear_shelf_message)
        else:
            self.notify("File Shelf", message)

    def clear_shelf_message(self):
        self.shelf_message = ""
        self.update()

    def show_undo(self) -> None:
        if not self.shelf.closed:
            self.undo_timer.start()
            self.update()

    def undo_clear(self) -> None:
        self.undo_timer.stop()
        self.shelf.undo_clear()
        self.update()

    def tile_image(self, card):
        if self.icons.get(card.id) is None:
            pix = QPixmap()
            if card.preview:
                pix.loadFromData(card.preview)
            self.icons[card.id] = pix
        return self.icons[card.id]

    def copy_tile(self, item_id):
        self.copy_id = item_id
        self.click_timer.start(QApplication.doubleClickInterval())

    def mouseDoubleClickEvent(self, event):
        if self.view == "Shelf" and event.button() == Qt.LeftButton:
            point = QPointF(event.position().x() / self.sx, event.position().y() / self.sy)
            for rect, label, _ in reversed(self.hits):
                if rect.contains(point) and label in self.icons:
                    self.click_timer.stop()
                    self.held = self.drag_id = None
                    self.shelf.open(label)
                    return
        super().mouseDoubleClickEvent(event)

    def drag_out(self, item_id):
        self.menu_modal = True
        try:
            self.shelf.drag(item_id)
        finally:
            self.menu_modal = False

    def highlight_drop(self, active):
        self.dropping = active
        if active:
            self.leave_timer.stop()
        self.update()

    def show_shelf(self):
        self.go("Shelf")

    def scan(self, region):
        self.go(None)
        self.capture = True
        self.hide()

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
                    logging.getLogger(__name__).exception("QR capture failed on %s", screen.name())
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
                logging.getLogger(__name__).error(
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
                QApplication.clipboard().setMimeData(text_mime(value))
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
