from __future__ import annotations

import ctypes as ct
import time
from ctypes import wintypes as wt
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageQt
from PySide6.QtCore import (
    QByteArray,
    QEvent,
    QObject,
    QPoint,
    QPointF,
    QRect,
    QRectF,
    Qt,
    QTimer,
    QUrl,
)
from PySide6.QtGui import (
    QCloseEvent,
    QColor,
    QContextMenuEvent,
    QCursor,
    QDesktopServices,
    QDragEnterEvent,
    QDragLeaveEvent,
    QDragMoveEvent,
    QDropEvent,
    QEnterEvent,
    QGuiApplication,
    QImage,
    QKeyEvent,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPaintEvent,
    QPixmap,
    QWheelEvent,
)
from PySide6.QtWidgets import QApplication, QLineEdit, QRubberBand, QWidget

from . import decoder, devices, screens
from . import platform_win as win
from . import theme as t
from .alarm import Alarm
from .components import Surface, Target
from .engine import Engine
from .model import Place, Settings, Timer
from .shelf import OWN, Item, Shelf
from .strings import LABELS as S
from .strings import OPTIONS, TITLE
from .study import Planner
from .tools import Tools

F = Qt.WindowType
BUTTON = Qt.MouseButton
KEY = Qt.Key
MAIN = {"Idle", "Media", "Timer", "IdleBig", "MediaBig", "TimerBig"}
PANELS = {"Menu", "Quick"}
FLAGS = (
    F.Tool | F.FramelessWindowHint | F.WindowStaysOnTopHint | F.NoDropShadowWindowHint
)


class Shade(QWidget):
    def __init__(self) -> None:
        super().__init__(
            None, FLAGS | F.WindowTransparentForInput | F.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.cache = QPixmap()

    def sync(self, rect: QRect) -> None:
        geo = rect.adjusted(-40, -32, 40, 48)
        if geo == self.geometry() and self.isVisible():
            return
        self.setGeometry(geo)
        mask = Image.new("L", (geo.width(), geo.height()))
        ImageDraw.Draw(mask).rounded_rectangle(
            (40, 40, self.width() - 40, self.height() - 40),
            min(28, rect.height() / 2),
            fill=115,
        )
        image = Image.new("RGBA", mask.size)
        image.putalpha(mask.filter(ImageFilter.GaussianBlur(12)))
        self.cache = QPixmap.fromImage(ImageQt.ImageQt(image))
        if not self.isVisible():
            self.show()
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        with QPainter(self) as p:
            p.drawPixmap(0, 0, self.cache)


class SelectRegion(QWidget):
    def __init__(self, host: Island) -> None:
        super().__init__(None, FLAGS)
        self.host = host
        self.band = QRubberBand(QRubberBand.Shape.Rectangle, self)
        self.setGeometry(host.screen().virtualGeometry())
        self.setWindowOpacity(0.35)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.origin = QPoint()
        self.setStyleSheet(f"background:{t.BLACK}")
        self.show()
        self.activateWindow()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() != BUTTON.LeftButton:
            self.host.cancel()
            return
        self.origin = event.position().toPoint()
        self.band.setGeometry(QRect(self.origin, self.origin))
        self.band.show()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        self.band.setGeometry(
            QRect(self.origin, event.position().toPoint()).normalized()
        )

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        rect = self.band.geometry().translated(self.pos())
        self.close()
        self.host.region = rect
        self.host.capture_delay.start()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == KEY.Key_Escape:
            self.host.cancel()


class Island(QWidget):
    def __init__(self, root: Path, live: bool = True) -> None:
        super().__init__(None, FLAGS)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setWindowTitle(TITLE)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMouseTracking(True)
        self.setAcceptDrops(True)
        from .model import profile_root

        source = root / "preferences.json"
        root = profile_root(root)
        self.path = root / "preferences.json"
        self.cfg = Settings.load(self.path if self.path.exists() else source)
        t.apply(self.cfg.light)
        self.planner = Planner(root / "planner.json")
        self.workspace: Tools | None = None
        self.focus_phase = ""
        self.reminders = QTimer(self, interval=15000)
        self.reminders.timeout.connect(self.remind)
        if live:
            self.reminders.start()
        self.engine = Engine(self.cfg, live)
        self.shelf = Shelf(root, live)
        self.shelf.changed.connect(self.refresh_cards)
        self.shelf.failed.connect(lambda: self.engine.toast("Notice", S["ShelfError"]))
        self.thumbs: dict[str, QPixmap] = {}
        self.motion = devices.animations()
        self.shade = Shade()
        self.page = ""
        self.demo = ""
        self.picker = ""
        self.view = "Idle"
        self.hits: list[Target] = []
        self.focus = -1
        self.pointer = QPointF(-100, -100)
        self.down: QPointF | None = None
        self.pressed = ""
        self.drag: Target | None = None
        self.dropping = False
        self.closed = False
        self.scanning = False
        self.selector: SelectRegion | None = None
        self.region: QRect | None = None
        self.link = ""
        self.toggle_value = float(self.cfg.dnd)
        self.minutes = 25
        self.timer = Timer()
        self.alarm = Alarm()
        self.started = 0.0
        self.finished = 0.0
        self.before = ""
        self.cover = QPixmap()
        self.art_data = b""
        self.queued_copy = ""
        self.deltas = {"Volume": 0.0, "Brightness": 0.0}
        self.input = QLineEdit(self)
        self.input.setAcceptDrops(False)
        self.input.setPlaceholderText(S["Search"])
        self.input.hide()
        self.input.textEdited.connect(self.engine.search)
        self.input.returnPressed.connect(self.first_city)
        self.input.installEventFilter(self)
        self.frame = QTimer(self, interval=16)
        self.frame.timeout.connect(self.tick)
        self.hold = QTimer(self, interval=400, singleShot=True)
        self.hold.setTimerType(Qt.TimerType.PreciseTimer)
        self.hold.timeout.connect(self.long_press)
        self.collapse = QTimer(self, interval=550, singleShot=True)
        self.collapse.timeout.connect(self.close_page)
        self.copy_delay = QTimer(
            self, interval=QApplication.doubleClickInterval(), singleShot=True
        )
        self.copy_delay.timeout.connect(
            lambda: self.shelf.transfer(self.queued_copy, self, "copy")
        )
        self.capture_delay = QTimer(self, interval=160, singleShot=True)
        self.capture_delay.timeout.connect(self.capture)
        self.size_from = (126.0, 36.0)
        self.dim = self.size_from
        self.changed = 0.0
        self.outside = False
        self.adjust()
        self.show()
        win.disable_frame(int(self.winId()))
        win.disable_frame(int(self.shade.winId()))
        self.frame.start()

    def refresh_cards(self) -> None:
        self.thumbs.clear()
        self.update()

    def thumbnail(self, item: Item) -> QPixmap:
        if item.uid not in self.thumbs:
            image = QPixmap(str(self.shelf.preview(item)))
            self.thumbs[item.uid] = image
            if image.isNull() and not item.text:

                def ready(img: QImage | None) -> None:
                    if img is not None and item.uid in self.thumbs:
                        self.thumbs[item.uid] = QPixmap.fromImage(img)

                self.engine.job(
                    "thumb" + item.uid,
                    lambda: win.shell_thumbnail(str(self.shelf.file(item))),
                    ready,
                )
        return self.thumbs[item.uid]

    def target(self) -> tuple[int, int]:
        if self.view == "Picker":
            return 352, 54 + 46 * len(OPTIONS[self.picker])
        if self.view == "Media" and self.timer.total:
            return 306, 38
        return screens.SIZES[self.view]

    def resolve(self) -> str:
        if self.finished:
            return "Finished"
        if self.demo:
            return self.demo
        notice = self.engine.notice
        if (
            notice
            and not (self.page == "Quick" and notice.kind in ("Volume", "Brightness"))
            and (
                not self.page
                or notice.kind
                in (
                    "Headset",
                    "Disconnected",
                    "Notice",
                    "Volume",
                    "Brightness",
                    "Toast",
                )
            )
        ):
            return notice.kind
        if self.page:
            return self.page
        if self.engine.media.get("title") and (
            self.engine.media.get("playing")
            or time.monotonic() - self.engine.paused_at < 30
        ):
            return "Media"
        if self.timer.total:
            return "Timer"
        return "Idle"

    def adjust(self) -> None:
        now = time.monotonic()
        name = self.resolve()
        if name != self.view:
            self.changed = now
            self.size_from = self.dim
            self.view = name
            self.hits = []
            self.hold.stop()
            self.focus = -1
            self.setAccessibleName(S.get(name, TITLE))
        w, h = self.target()
        k = min(1.0, (now - self.changed) / 0.19)
        amount = 1 - (1 - k) ** 3 if self.motion else 1.0
        a, b = self.size_from
        self.dim = (a + (w - a) * amount, b + (h - b) * amount)
        screen = QGuiApplication.primaryScreen().availableGeometry()
        factor = min(
            self.cfg.scale / 100,
            (screen.height() - self.cfg.gap - 12) / h,
            (screen.width() - 12) / w,
        )
        width, height = [round(dim * factor) for dim in self.dim]
        rect = QRect(
            screen.center().x() - width // 2, screen.top() + self.cfg.gap, width, height
        )
        if self.geometry() != rect:
            self.setGeometry(rect)
        if not self.scanning and not self.closed:
            self.shade.sync(rect)
        if name == "Place":
            self.input.setGeometry(
                round(16 * factor),
                round(47 * factor),
                round((w - 32) * factor),
                round(37 * factor),
            )
            if self.input.isHidden():
                self.input.setStyleSheet(
                    f"background:{t.CARD};color:{t.WHITE};border:none;border-radius:12px;padding:0 10px;font-size:{round(14 * factor)}px"
                )
                self.input.show()
                self.input.setFocus()
        else:
            self.input.hide()
        self.update()

    def tick(self) -> None:
        if self.closed:
            return
        now = time.monotonic()
        e = self.engine
        e.tick()
        if e.restarting:
            self.close()
            return
        if self.timer.total and self.timer.end is not None and self.timer.left() <= 0:
            self.timer.stop()
            self.before = self.page if self.page != "TimerBig" else ""
            self.finished = now
            if not self.cfg.dnd:
                self.alarm.play()
        if self.finished and now - self.finished >= 60:
            self.dismiss()
        if self.view == "MediaBig" and e.live and e.due("player", 0.4):
            e.volume(player=True)
        data = e.media.get("art", b"")
        if data != self.art_data:
            self.art_data = data
            self.cover = QPixmap()
            if data:
                self.cover.loadFromData(data)
        if self.page in PANELS:
            down = any(ct.windll.user32.GetAsyncKeyState(i) & 0x8000 for i in (1, 2, 4))
            if (
                down
                and not self.outside
                and not self.rect().contains(self.mapFromGlobal(QCursor.pos()))
            ):
                self.close_page()
            self.outside = down
        self.toggle_value += (float(self.cfg.dnd) - self.toggle_value) * (
            0.29 if self.motion else 1.0
        )
        self.adjust()
        fast = (
            self.view
            in PANELS
            | {
                "Timer",
                "TimerBig",
                "Finished",
                "Headset",
                "Media",
                "MediaBig",
                "Weather",
            }
            or now - self.changed < 0.35
            or abs(self.toggle_value - float(self.cfg.dnd)) > 0.01
        )
        interval = 16 if fast else 80
        if self.frame.interval() != interval:
            self.frame.setInterval(interval)

    def open_page(self, page: str) -> None:
        self.collapse.stop()
        self.page = page
        self.demo = ""
        self.engine.notice = None
        self.focus = -1
        if page:
            self.activateWindow()
            self.setFocus()
        if page == "Place":
            self.input.clear()
            self.engine.search("")
        if page == "Update" and self.engine.live:
            self.engine.check()
        self.adjust()

    def close_page(self) -> None:
        self.open_page("")

    def back(self) -> None:
        parent = {
            "Look": "Settings",
            "Settings": "Menu",
            "Picker": "Settings" if self.picker == "transition" else "Look",
            "Update": "Settings",
            "Place": "Weather",
            "TimerSet": "Menu",
            "Shelf": "Menu",
            "Qr": "Menu",
            "Weather": "Menu",
        }
        self.open_page(parent.get(self.page, ""))

    def save(self) -> None:
        try:
            self.cfg.save(self.path)
        except OSError:
            self.engine.toast("Notice", S["Saving"])

    def remind(self) -> None:
        if self.cfg.dnd or self.engine.notice or self.finished:
            return
        try:
            titles = self.planner.alert()
        except OSError:
            self.reminders.stop()
            self.engine.toast("Notice", "Cannot save reminders")
            return
        if titles:
            self.engine.toast(
                "Notice",
                "Reminder" if len(titles) == 1 else f"{len(titles)} reminders",
                titles[0],
                6,
            )
            if self.workspace:
                self.workspace.refresh()

    def start_timer(self, seconds: int) -> None:
        self.alarm.stop()
        self.finished = 0
        self.started = time.monotonic()
        self.timer.start(seconds)
        self.close_page()

    def dismiss(self) -> None:
        self.alarm.stop()
        self.finished = 0.0
        if self.focus_phase:
            self.focus_phase = "Break" if self.focus_phase == "Work" else "Work"
            self.start_timer(300 if self.focus_phase == "Break" else 1500)
            if not self.cfg.dnd:
                self.engine.toast("Notice", self.focus_phase)
            return
        self.open_page(self.before)
        self.before = ""

    def first_city(self) -> None:
        if self.engine.results:
            self.place(self.engine.results[0])

    def place(self, place: Place | None) -> None:
        self.cfg.place = place
        self.save()
        self.engine.forecast = {}
        self.engine.next["weather"] = 0
        self.open_page("Weather")

    def choice(self, key: str) -> str:
        if key == "progress":
            return f"{self.cfg.seek} · {self.cfg.seek_hover}"
        return str(getattr(self.cfg, key))

    def action(self, key: str) -> None:
        e = self.engine
        if self.finished:
            self.dismiss()
            return
        if key == "Back":
            self.back()
        elif key == "Tools":
            self.close_page()
            if self.workspace is None:
                self.workspace = Tools(self)
            self.workspace.present()
        elif key == "Quit":
            self.close()
        elif key == "dnd":
            self.cfg.dnd = not self.cfg.dnd
            if self.cfg.dnd:
                e.notice = None
            self.save()
        elif key == "TimerSet" and self.timer.total:
            self.open_page("TimerBig")
        elif key == "Transition" or key.startswith("pick:"):
            self.picker = "transition" if key == "Transition" else key.split(":")[1]
            self.open_page("Picker")
        elif key.startswith("choose:"):
            value = OPTIONS[self.picker][int(key.split(":")[1])]
            if self.picker == "progress":
                self.cfg.seek, self.cfg.seek_hover = value.split(" · ")
            else:
                setattr(self.cfg, self.picker, value)
            self.save()
        elif key == "Start":
            self.start_timer(self.minutes * 60)
        elif key == "Stop":
            self.focus_phase = ""
            self.timer.stop()
            self.close_page()
        elif key.startswith("minute:"):
            self.minutes = int(key.split(":")[1])
        elif key in ("Subtract", "Add"):
            self.minutes = min(99, max(1, self.minutes + (1 if key == "Add" else -1)))
        elif key == "Toggle" and self.view in ("Timer", "TimerBig"):
            self.timer.toggle()
        elif key in ("Toggle", "Previous", "Next", "Pause", "Play"):
            e.control(key.lower())
        elif key == "Resume":
            if e.paused_source == e.track:
                e.control("play")
            e.paused_source = ""
            e.notice = None
        elif key == "Open":
            win.open_source(e.media.get("source", ""), e.media.get("title", ""))
        elif key in ("Mute", "Unmute", "AppMute"):
            e.volume("mute", player=key == "AppMute")
        elif key == "Clear":
            self.shelf.submit(self.shelf.commit, ())
        elif key.startswith("remove:"):
            self.shelf.submit(self.shelf.remove, key[7:])
        elif key.startswith("tile:"):
            self.queued_copy = key[5:]
            self.copy_delay.start()
        elif key.startswith("city:"):
            n = int(key[5:])
            if n < len(e.results):
                self.place(e.results[n])
        elif key == "Automatic":
            self.place(None)
        elif key == "Location":
            QDesktopServices.openUrl(QUrl("ms-settings:privacy-location"))
        elif key == "Try":
            if self.page == "Update":
                e.check()
            else:
                e.next["weather"] = 0
        elif key == "Upgrade":
            e.install()
        elif key in ("Screen", "Region"):
            self.close_page()
            self.scanning = True
            self.shade.hide()
            self.hide()
            self.region = None
            if key == "Region":
                self.selector = SelectRegion(self)
            else:
                self.capture_delay.start()
        elif key in screens.SIZES:
            self.open_page(key)
        self.adjust()

    def cancel(self) -> None:
        if self.selector:
            self.selector.close()
            self.selector.deleteLater()
            self.selector = None
        self.scanning = False
        self.adjust()
        self.show()
        self.raise_()

    def capture(self) -> None:
        images = []
        try:
            for screen in QApplication.screens():
                geo = screen.geometry()
                area = geo.intersected(self.region) if self.region else geo
                if not area.isEmpty():
                    part = area.translated(-geo.topLeft())
                    img = screen.grabWindow(
                        0, part.left(), part.top(), part.width(), part.height()
                    ).toImage()
                    if not img.isNull():
                        images.append(img)
        finally:
            self.cancel()

        def work() -> str | None:
            for image in images:
                try:
                    if value := decoder.decode(image):
                        return str(value)
                except ImportError:
                    return None
            return ""

        def done(value: str | None) -> None:
            if value is None:
                self.engine.toast("Notice", S["Decoder"])
            elif value:
                QApplication.clipboard().setText(value)
                self.shelf.sequence = ct.windll.user32.GetClipboardSequenceNumber()
                self.link = value if QUrl(value).scheme() in ("http", "https") else ""
                self.engine.toast("Notice", S["Copied"], value)
            else:
                self.engine.toast("Notice", S["NoCode" if images else "Capture"])

        self.engine.job(
            "qr", work, done, fail=lambda: self.engine.toast("Notice", S["Decode"])
        )

    def paintEvent(self, event: QPaintEvent) -> None:
        w, h = self.target()
        with QPainter(self) as p:
            p.setRenderHints(
                QPainter.RenderHint.Antialiasing
                | QPainter.RenderHint.SmoothPixmapTransform
            )
            p.scale(self.width() / w, self.height() / h)
            path = QPainterPath()
            radius = min(t.RADIUS, h / 2)
            path.addRoundedRect(QRectF(0, 0, w, h), radius, radius)
            p.fillPath(path, QColor(t.BLACK))
            p.setClipPath(path)
            p.setOpacity(max(0.05, min(1.0, (time.monotonic() - self.changed) / 0.15)))
            c = Surface(self, p, w, h)
            screens.render(c, self.view)
            for i, active in enumerate((self.engine.microphone, self.engine.camera)):
                if active:
                    c.box(w / 2 - 6 + i * 8, 2, 5, 5, t.ON if i else t.AMBER, 3)
            if self.dropping:
                p.setOpacity(0.2)
                p.fillPath(path, QColor(t.BLUE))

    def point(self, event: QMouseEvent) -> Target | None:
        w, h = self.target()
        self.pointer = QPointF(
            event.position().x() * w / self.width(),
            event.position().y() * h / self.height(),
        )
        return next(
            (hit for hit in reversed(self.hits) if hit.rect.contains(self.pointer)),
            None,
        )

    def slide(self, target: Target, x: float, release: bool = False) -> None:
        f = min(1.0, max(0.0, (x - target.rect.left()) / target.rect.width()))
        k = target.key
        if k == "Seek":
            if release:
                self.engine.control("seek", f * (self.engine.media.get("length") or 0))
        elif k == "Brightness":
            self.engine.set_light(round(100 * f))
        elif k in ("Volume", "AppVolume"):
            self.engine.volume("set", round(100 * f), k == "AppVolume")
        else:
            if k == "scale":
                self.cfg.scale = 85 + 5 * round(9 * f)
            else:
                self.cfg.gap = round(24 * f)
            if release:
                self.save()

    def panel(self, name: str) -> None:
        self.down = None
        self.hold.stop()
        self.pressed = ""
        self.engine.notice = None
        self.open_page("" if self.view == name else name)
        self.activateWindow()
        self.setFocus()

    def long_press(self) -> None:
        if self.down is not None and self.view in MAIN | {"Quick"}:
            self.panel("Quick")

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if self.finished:
            self.dismiss()
            return
        hit = self.point(event)
        if event.button() in (
            BUTTON.RightButton,
            BUTTON.MiddleButton,
        ) and self.view in MAIN | PANELS | {"Volume", "Brightness"}:
            self.panel("Menu" if event.button() == BUTTON.RightButton else "Quick")
        elif event.button() == BUTTON.LeftButton:
            self.down = event.globalPosition()
            self.focus = -1
            self.pressed = hit.key if hit else ""
            self.drag = hit if hit and hit.slider else None
            if self.drag:
                self.slide(self.drag, self.pointer.x())
            elif self.view in MAIN or (self.view == "Quick" and not hit):
                self.hold.start()
        self.update()

    def contextMenuEvent(self, event: QContextMenuEvent) -> None:
        if self.view in MAIN | PANELS:
            event.accept()
        else:
            event.ignore()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        self.point(event)
        if self.down is not None:
            distance = (event.globalPosition() - self.down).manhattanLength()
            if distance > 4:
                self.hold.stop()
            if self.drag:
                self.slide(self.drag, self.pointer.x())
            elif (
                self.pressed.startswith("tile:")
                and distance >= QApplication.startDragDistance()
            ):
                self.copy_delay.stop()
                self.down = None
                uid = self.pressed[5:]
                self.pressed = ""
                self.shelf.transfer(uid, self, "drag")
        self.update()

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        hit = self.point(event)
        if hit and hit.key.startswith("tile:"):
            self.copy_delay.stop()
            self.down = None
            self.shelf.transfer(hit.key[5:], self, "open")
        else:
            self.mousePressEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        self.hold.stop()
        if event.button() != BUTTON.LeftButton or self.down is None:
            return
        delta = event.globalPosition() - self.down
        self.down = None
        hit = self.point(event)
        key, self.pressed = self.pressed, ""
        if self.drag:
            self.slide(self.drag, self.pointer.x(), True)
            self.drag = None
        elif self.view in MAIN and abs(delta.x()) > 40:
            self.engine.control("next" if delta.x() < 0 else "previous")
        elif hit and hit.key == key:
            self.action(key)
        elif not key:
            if self.view in MAIN:
                self.open_page("" if self.view.endswith("Big") else self.view + "Big")
            elif self.engine.notice:
                if self.engine.notice.title == S["Copied"] and self.link:
                    QDesktopServices.openUrl(QUrl(self.link))
                self.engine.notice = None
        self.update()

    def wheelEvent(self, event: QWheelEvent) -> None:
        if self.view == "TimerSet":
            if event.angleDelta().y():
                self.action("Add" if event.angleDelta().y() > 0 else "Subtract")
            return
        if self.view not in MAIN | {"Brightness", "Volume"}:
            event.ignore()
            return
        delta = event.angleDelta().y() or event.pixelDelta().y()
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            if delta:
                self.engine.control("cycle", 1 if delta < 0 else -1)
            return
        left = event.position().x() < self.width() / 2
        zone = "Brightness" if left else "Volume"
        e = self.engine
        if left and e.light is None:
            return
        self.deltas[zone] -= delta
        n = int(self.deltas[zone] / 60)
        if n:
            self.deltas[zone] -= 60 * n
            if left:
                e.set_light((e.light or 0) + n)
            else:
                e.volume("step", n)
            e.toast(zone, S[zone], stay=1.5)
        event.accept()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        k = event.key()
        if (
            not self.finished
            and k == KEY.Key_K
            and event.modifiers() == Qt.KeyboardModifier.ControlModifier
        ):
            self.action("Tools")
            if self.workspace:
                self.workspace.focus_search()
            return
        if self.finished:
            if k in (KEY.Key_Return, KEY.Key_Enter, KEY.Key_Space, KEY.Key_Escape):
                self.dismiss()
            return
        if self.view in ("Timer", "TimerBig") and k in (KEY.Key_Space, KEY.Key_Escape):
            self.action("Stop" if k == KEY.Key_Escape else "Toggle")
        elif k == KEY.Key_Escape:
            self.back()
        elif self.hits:
            if k in (KEY.Key_Left, KEY.Key_Right, KEY.Key_Down, KEY.Key_Up):
                direction = 1 if k in (KEY.Key_Right, KEY.Key_Down) else -1
                if (
                    k in (KEY.Key_Left, KEY.Key_Right)
                    and 0 <= self.focus < len(self.hits)
                    and self.hits[self.focus].slider
                ):
                    hit = self.hits[self.focus]
                    e = self.engine
                    if hit.key == "scale":
                        self.cfg.scale = max(
                            85, min(130, self.cfg.scale + direction * 5)
                        )
                        self.save()
                    elif hit.key == "gap":
                        self.cfg.gap = max(0, min(24, self.cfg.gap + direction))
                        self.save()
                    elif hit.key == "Brightness":
                        e.set_light((e.light or 0) + direction * 2)
                    elif hit.key == "Seek":
                        e.control(
                            "seek",
                            max(0, e.clock.read(time.monotonic()) + 5 * direction),
                        )
                    else:
                        e.volume("step", direction * 2, hit.key == "AppVolume")
                else:
                    self.focus = (
                        (self.focus + direction) % len(self.hits)
                        if self.focus >= 0
                        else (0 if direction > 0 else len(self.hits) - 1)
                    )
            elif k in (
                KEY.Key_Return,
                KEY.Key_Enter,
                KEY.Key_Space,
            ) and 0 <= self.focus < len(self.hits):
                hit = self.hits[self.focus]
                if not hit.slider:
                    self.action(hit.key)
            self.update()

    def eventFilter(self, obj: QObject, event: QEvent) -> bool:
        if (
            obj is self.input
            and isinstance(event, QKeyEvent)
            and event.type() == QEvent.Type.KeyPress
            and event.key() in (KEY.Key_Escape, KEY.Key_Down, KEY.Key_Up)
        ):
            self.setFocus()
            self.keyPressEvent(event)
            return True
        return super().eventFilter(obj, event)

    def leaveEvent(self, event: QEvent) -> None:
        self.pointer = QPointF(-100, -100)
        if self.view in MAIN and self.view.endswith("Big") and self.down is None:
            self.collapse.start()
        self.update()

    def enterEvent(self, event: QEnterEvent) -> None:
        self.collapse.stop()

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        data = event.mimeData()
        if not data.hasFormat(OWN) and (
            data.hasImage() or any(url.isLocalFile() for url in data.urls())
        ):
            self.dropping = True
            self.collapse.stop()
            event.setDropAction(Qt.DropAction.CopyAction)
            event.accept()
            self.update()

    def dragMoveEvent(self, event: QDragMoveEvent) -> None:
        if self.dropping:
            event.setDropAction(Qt.DropAction.CopyAction)
            event.accept()

    def dragLeaveEvent(self, event: QDragLeaveEvent) -> None:
        self.dropping = False
        self.update()

    def dropEvent(self, event: QDropEvent) -> None:
        self.dropping = False
        if self.shelf.accept(event.mimeData()):
            event.setDropAction(Qt.DropAction.CopyAction)
            event.accept()
            self.open_page("Shelf")
        self.update()

    def nativeEvent(
        self, eventType: QByteArray | bytes | bytearray | memoryview, message: int
    ) -> tuple[bool, int]:
        msg = wt.MSG.from_address(int(message))
        if hasattr(self, "shelf") and not self.closed:
            if msg.message in (17, 22) or (msg.message == 536 and msg.wParam == 4):
                self.shelf.flush()
            if msg.message == 536 and msg.wParam in (7, 18):
                self.shelf.scan()
                self.engine.next.clear()
                self.tick()
        return False, 0

    def shutdown(self) -> None:
        if self.closed:
            return
        self.closed = True
        if self.workspace:
            self.workspace.close()
        self.input.removeEventFilter(self)
        self.hide()
        for timer in self.findChildren(QTimer):
            timer.stop()
        self.alarm.stop()
        self.shelf.close()
        self.engine.close()
        if self.selector:
            self.selector.close()
        self.shade.close()

    def closeEvent(self, event: QCloseEvent) -> None:
        self.shutdown()
        event.accept()
        QApplication.quit()
