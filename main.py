from __future__ import annotations

import argparse
import ctypes as ct
import os
import sys
import tempfile
import time
from pathlib import Path

from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QApplication

from island import earbuds
from island import theme as t
from island.devices import Audio
from island.engine import Popup
from island.model import Place
from island.screens import SIZES
from island.strings import LABELS as S
from island.window import Island


def preview(u: Island, name: str, level: int = 70, device: str = "Headphones") -> None:
    now = time.monotonic()
    e = u.engine
    u.demo = name
    u.cfg.place = Place(S["Vijayawada"], S["India"], 16.50745, 80.6466, 1253184)
    e.forecast = dict(
        current=dict(
            temperature_2m=26,
            apparent_temperature=28,
            is_day=0,
            weather_code=0,
            wind_speed_10m=3,
        ),
        hourly=dict(
            time=[f"2026-01-01T{h}:00" for h in range(18, 24)],
            temperature_2m=[26, 26, 25, 25, 24, 24],
            weather_code=[0, 0, 1, 2, 2, 0],
            is_day=[0] * 6,
        ),
    )
    e.media = dict(
        title=S["NightDrive"],
        artist=S["Demosession"],
        source="Demo",
        length=213,
        playing=True,
    )
    e.clock.report("Demo", now, 75, 1)
    e.lines = [
        (65, S["Streetlightsalongtheriver"]),
        (73, S["Thecityrollsquietlyby"]),
        (82, S["Onemoremilebeforethebridge"]),
    ]
    e.bands = [0.22, 0.54, 0.83, 0.61, 0.30]
    e.headset = (device, level)
    e.output = Audio(device, 46)
    e.player = Audio(device, 46, False, True)
    u.cover = QPixmap(256, 256)
    u.cover.fill(QColor(t.DEEP))
    with QPainter(u.cover) as p:
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        for i, color in enumerate((t.SKY, t.ICE, t.WHITE)):
            p.setBrush(QColor(color))
            p.drawEllipse(20 + 32 * i, 36 + 14 * i, 184 - 54 * i, 184 - 54 * i)
        for i in range(9):
            p.fillRect(0, 142 + 14 * i, 256, 4 + i, QColor(t.DEEP))
    e.light = 64
    e.system = {"charge": (False, 64)}
    e.notice = Popup(
        name,
        S.get(name, device),
        S["Connected"] if name == "Headset" else device,
        now,
        float("inf"),
    )
    if name in ("Timer", "TimerBig"):
        u.timer.start(90)
        u.started = now
    else:
        u.timer.stop()
    u.adjust()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--timer", type=int, help=S["Startacountdowninseconds"])
    parser.add_argument("--view", choices=SIZES)
    parser.add_argument("--headset", type=int)
    parser.add_argument(
        "--gadget", choices=["Earbuds", "Headphones", "Speaker"], default="Headphones"
    )
    parser.add_argument("--finish-update", help=argparse.SUPPRESS)
    parser.add_argument("--smoke-test", action="store_true")
    dev = not getattr(sys, "frozen", False)
    if dev:
        parser.add_argument("--test-timer", type=int, choices=[15])
    args = parser.parse_args()
    if args.finish_update:
        from island.releases import finish_update

        return finish_update(args.finish_update)
    ct.windll.user32.SetProcessDpiAwarenessContext(ct.c_void_p(-4))
    if args.smoke_test:
        os.environ["QT_QPA_PLATFORM"] = "offscreen"
        os.environ["QT_QPA_FONTDIR"] = r"C:\Windows\Fonts"
    offline = bool(
        args.smoke_test
        or args.view
        or args.headset is not None
        or getattr(args, "test_timer", None)
    )
    kernel = ct.windll.kernel32
    kernel.CreateMutexW.restype = ct.c_void_p
    handle = None
    if not offline:
        handle = kernel.CreateMutexW(
            None, False, r"Local\DynamicIslandPython.SingleInstance"
        )
        if kernel.GetLastError() == 183:
            return 0
        if not handle:
            raise ct.WinError()
    app = QApplication([])
    app.setWindowIcon(QIcon(str(Path(__file__).parent / "assets/island.ico")))
    with tempfile.TemporaryDirectory() as temp:
        root = (
            Path(temp)
            if offline
            else Path(os.environ["LOCALAPPDATA"]) / "DynamicIslandPython"
        )
        u = Island(root, not offline)
        app.aboutToQuit.connect(u.shutdown)
        app.commitDataRequest.connect(lambda _: u.shelf.flush())
        try:
            if args.smoke_test:
                if earbuds.sheet().isNull():
                    return 1
                u.motion = False
                for name in SIZES:
                    preview(u, name)
                    u.changed = 0
                    u.adjust()
                    if u.grab().isNull():
                        return 1
                return 0
            if args.view or args.headset is not None:
                preview(
                    u,
                    args.view or "Headset",
                    70 if args.headset is None else max(0, min(100, args.headset)),
                    args.gadget,
                )
            if args.timer and args.timer > 0:
                u.start_timer(args.timer)
            if dev:
                from timer_dev import enable

                enable(u, args.test_timer)
            return app.exec()
        finally:
            u.shutdown()
            if handle:
                kernel.CloseHandle(ct.c_void_p(handle))


if __name__ == "__main__":
    raise SystemExit(main())
