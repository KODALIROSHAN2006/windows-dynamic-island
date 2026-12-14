from __future__ import annotations

import asyncio
import ctypes as ct
import threading
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from queue import SimpleQueue
from typing import Any

from . import devices, earbuds, releases, weather
from . import platform_win as win
from .lyrics import Catalogues, Lines
from .model import FIXED, Place, Position, Settings
from .strings import LABELS as S


@dataclass
class Popup:
    kind: str
    title: str
    detail: str
    start: float
    until: float


class Engine:
    def __init__(self, cfg: Settings, live: bool) -> None:
        self.cfg = cfg
        self.live = live
        self.pool = ThreadPoolExecutor(7)
        self.audio_pool = ThreadPoolExecutor(1)
        self.wmi = ThreadPoolExecutor(1)
        self.transport = ThreadPoolExecutor(1)
        self.pending: set[str] = set()
        self.next: dict[str, float] = {}
        self.queue: SimpleQueue[Callable[[], None]] = SimpleQueue()
        self.catalogues = Catalogues()
        self.session = win.Media()
        self.media: dict[str, Any] = {}
        self.track = ""
        self.clock = Position()
        self.paused_at = 0.0
        self.lines: Lines = []
        self.system: dict[str, Any] = {}
        self.microphone = self.camera = False
        self.output = devices.Audio()
        self.player = devices.Audio()
        self.light: int | None = None
        self.headset: devices.Headset | None = None
        self.misses = 0
        self.paused_source = ""
        self.full = False
        self.notice: Popup | None = None
        self.last_change = 0.0
        self.forecast: dict[str, Any] = {}
        self.city_revision = 0
        self.results: list[Place] = []
        self.update: dict[str, Any] = {}
        self.progress = -1
        self.restarting = False
        self.bands = [0.0] * 5
        self.stop = threading.Event()
        self.fft: threading.Thread | None = None
        self.audio_serial = 0
        self.bright_serial = 0
        self.seek_serial = 0
        self.last_light = 0.0
        self.light_request: int | None = None
        self.delay = 0.15

    def toast(self, kind: str, title: str, detail: str = "", stay: float = 3.0) -> None:
        now = time.monotonic()
        if self.cfg.dnd and kind not in ("Notice", "Focus"):
            return
        if self.notice and self.notice.until > now:
            if kind == "Toast" and self.notice.kind != "Toast":
                return
            if self.notice.kind == "Headset" and kind in (
                "Volume",
                "Brightness",
                "Audio",
            ):
                return
        self.notice = Popup(kind, title, detail, now, now + stay)

    def job(
        self,
        key: str,
        work: Callable[[], Any],
        done: Callable[[Any], None],
        pool: ThreadPoolExecutor | None = None,
        fail: Callable[[], None] | None = None,
    ) -> None:
        if key and key in self.pending:
            return
        if key:
            self.pending.add(key)

        def execute() -> None:
            com = ct.windll.ole32.CoInitializeEx(None, 0) in (0, 1)
            try:
                result = work()
            except Exception:
                callback = fail
            else:

                def deliver() -> None:
                    done(result)

                callback = deliver
            finally:
                if com:
                    ct.windll.ole32.CoUninitialize()

            def finish() -> None:
                self.pending.discard(key)
                if callback:
                    callback()

            self.queue.put(finish)

        (pool or self.pool).submit(execute)

    def due(self, key: str, interval: float) -> bool:
        now = time.monotonic()
        if key in self.pending or now < self.next.get(key, 0.0):
            return False
        self.next[key] = now + interval
        return True

    def tick(self) -> None:
        while not self.queue.empty():
            self.queue.get()()
        if self.notice and self.notice.until <= time.monotonic():
            self.notice = None
        if not self.live:
            return
        if self.due("system", 3):
            self.job(
                "system",
                lambda: (
                    win.status(),
                    devices.active("microphone"),
                    devices.active("webcam"),
                ),
                self.status,
            )
        if self.due("media", 0.35):
            self.control("read")
        if self.due("audio", 0.25):
            self.volume()
        if self.due("light", 3) and self.light_request is None:
            self.brightness()
        if (
            self.light_request is not None
            and time.monotonic() - self.last_light >= 0.05
        ):
            value = self.light_request
            self.light_request = None
            self.brightness(value)
        if self.output.device and self.due("bt", 1.5):
            device = self.output.device
            self.job(
                "bt",
                lambda: asyncio.run(devices.headset(device)),
                lambda h: self.pair(device, h),
            )
        if self.due("weather", 900):
            self.forecast_now()

    def status(self, result: tuple[dict[str, Any], bool, bool]) -> None:
        old = self.system
        self.system, self.microphone, self.camera = result
        if old and FIXED.network:
            if old["network"] != self.system["network"]:
                self.toast("Network", *self.system["network"])
            if old["vpn"] != self.system["vpn"]:
                self.toast("Network", S["VPN" if self.system["vpn"] else "VPNoff"])
        charge = self.system.get("charge")
        if not charge:
            self.full = False
            return
        power, pct = charge
        if not power or pct < 95:
            self.full = False
        if power and pct == 100 and not self.full:
            self.full = True
            self.toast("Charge", S["Full"])
        elif old.get("charge"):
            was, level = old["charge"]
            if power != was:
                self.toast("Charge", S["Power" if power else "Battery"], f"{pct}%")
            elif not power and any(level > v >= pct for v in (10, 20)):
                self.toast("Charge", S["Low"], f"{pct}%")

    def pair(self, device: str, new: devices.Headset | None) -> None:
        if self.output.device != device:
            return
        old = self.headset
        if old and not new:
            self.misses += 1
            if self.misses < 2:
                return
            self.headset = None
            if self.media.get("playing"):
                self.paused_source = self.track
                self.control("pause")
            self.toast("Disconnected", S["Disconnected"], old[0], 4)
        self.misses = 0
        self.headset = new
        if new:
            name, pct = new
            if (
                not old
                or old[0] != name
                or (
                    old[1] is not None
                    and pct is not None
                    and any(old[1] > n >= pct for n in (10, 20))
                )
            ):
                self.toast(
                    "Headset",
                    name,
                    S["Low" if pct is not None and pct <= 20 else "Connected"],
                    stay=earbuds.STAY if earbuds.matches(name) else 3.,
                )

    def volume(self, action: str = "", value: int = 0, player: bool = False) -> None:
        source = self.media.get("source", "") if player else ""
        if player and not source:
            return
        key = "player" if player else "audio"
        if action:
            self.audio_serial += 1
            current = self.player if player else self.output
            level = max(0, min(100, (current.level if action == "step" else 0) + value))
            preview = devices.Audio(
                current.device,
                current.level if action == "mute" else level,
                not current.mute if action == "mute" else current.mute and not level,
                player,
            )
            if player:
                self.player = preview
            else:
                self.output = preview
        serial = self.audio_serial

        def accept(state: devices.Audio) -> None:
            if serial != self.audio_serial:
                return
            if player:
                if source == self.media.get("source"):
                    self.player = state
                return
            old = self.output
            self.output = state
            if old.device != state.device:
                self.next["bt"] = 0
                if old.device:
                    self.toast("Audio", S["Changed"], state.device)
            elif old.device and old != state and not action:
                self.toast("Volume", S["Volume"], stay=1.5)

        def fail() -> None:
            if player:
                self.player = devices.Audio()
            self.next[key] = 0
            if action:
                self.toast("Notice", S["Audio"])

        self.job(
            "" if action else key,
            lambda: devices.volume(action, value, source),
            accept,
            self.audio_pool,
            fail,
        )

    def brightness(self, value: int | None = None) -> None:
        self.last_light = time.monotonic()
        serial = self.bright_serial

        def accept(result: int | None) -> None:
            if serial == self.bright_serial:
                self.light = result

        self.job(
            "light" if value is None else "",
            lambda: devices.brightness(value),
            accept,
            self.wmi,
        )

    def set_light(self, n: int) -> None:
        if self.light is not None:
            self.bright_serial += 1
            self.light_request = self.light = max(0, min(100, n))

    def control(self, command: str, arg: float = 0) -> None:
        if command != "read":
            self.seek_serial += 1
        serial = self.seek_serial

        def accept(report: dict[str, Any]) -> None:
            if serial != self.seek_serial:
                return
            self.apply(report, command != "read")

        self.job(
            "media" if command == "read" else "",
            lambda: asyncio.run(self.session.run(command, arg)),
            accept,
            self.transport,
            None if command == "read" else lambda: self.toast("Notice", S["Media"]),
        )

    def apply(self, m: dict[str, Any], force: bool = False) -> None:
        if not m:
            self.media = {}
            return
        if m["at"] < self.clock.stamp:
            return
        key = str((m["source"], m["artist"], m["title"]))
        self.clock.report(
            key,
            m["at"],
            m["position"],
            m.get("rate", 1.0) if m["playing"] else 0.0,
            force,
        )
        if m["playing"] or self.track != key or self.media.get("playing"):
            self.paused_at = time.monotonic()
        self.media = m
        if self.track != key:
            now = time.monotonic()
            if self.track and now - self.last_change >= 1:
                self.toast("Toast", m["title"], m["artist"], 2)
            self.last_change = now
            self.track = key
            self.lines = []
            self.player = devices.Audio()

            def accept(lines: Lines) -> None:
                if self.track == key:
                    self.lines = lines

            if self.live and m["artist"] and m["title"] and FIXED.lyrics:
                self.job(
                    "",
                    lambda: self.catalogues.search(
                        m["title"], m["artist"], m["length"]
                    ),
                    accept,
                )
        if self.live and m["playing"] and not self.fft:
            self.fft = threading.Thread(target=self.spectrum, daemon=True)
            self.fft.start()

    def spectrum(self) -> None:
        try:
            win.spectrum(self.stop, lambda levels: setattr(self, "bands", levels))
        except (OSError, RuntimeError, LookupError):
            self.bands = [0.0] * 5

    def forecast_now(self) -> None:
        place = self.cfg.place

        def accept(report: dict[str, Any]) -> None:
            if self.cfg.place == place:
                self.forecast = report
            else:
                self.next["weather"] = 0

        def fail() -> None:
            self.next["weather"] = time.monotonic() + 60
            self.forecast = {"error": True}

        self.job("weather", lambda: weather.forecast(place), accept, fail=fail)

    def search(self, text: str) -> None:
        self.city_revision += 1
        version = self.city_revision
        self.results = []
        if not text.strip():
            return

        def accept(local: list[Place]) -> None:
            if version != self.city_revision:
                return
            self.results = local

            def merge(remote: list[Place]) -> None:
                if version == self.city_revision:
                    self.results = weather.merge_places(local, remote)

            if len(text.strip()) >= 3:
                self.job("", lambda: weather.live_places(text), merge)

        self.job("", lambda: weather.local_places(text), accept)

    def check(self) -> None:
        self.update = {}
        self.job(
            "release",
            releases.latest,
            lambda r: setattr(self, "update", r or {"error": True}),
            fail=self.update_error,
        )

    def update_error(self) -> None:
        self.progress = -1
        self.update = {"error": True}

    def install(self) -> None:
        self.progress = 0
        self.job(
            "install",
            lambda: releases.install(
                self.update, lambda v: setattr(self, "progress", v)
            ),
            lambda _: setattr(self, "restarting", True),
            fail=self.update_error,
        )

    def close(self) -> None:
        self.stop.set()
        self.catalogues.close()
        for pool in (self.pool, self.transport, self.audio_pool, self.wmi):
            pool.shutdown(wait=False, cancel_futures=True)
        if self.fft:
            self.fft.join(timeout=2)
