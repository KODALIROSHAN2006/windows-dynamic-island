"""Windows GUI entry point and offline packaging smoke test."""

import argparse
import ctypes
import logging
import os
import sys
import tempfile
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(
        description="Dynamic Island for Windows · Python edition"
    )
    parser.add_argument("--timer", type=int, help="Start a countdown in seconds")
    parser.add_argument(
        "--view", help="Pin an offline reference view, for example MediaBig or Weather"
    )
    parser.add_argument(
        "--headset", type=int, help="Show an offline headset charge preview"
    )
    parser.add_argument(
        "--gadget", choices=["Earbuds", "Headphones", "Speaker"], default="Headphones"
    )
    parser.add_argument(
        "--smoke-test",
        action="store_true",
        help="Exercise the packaged GUI offscreen and exit",
    )
    parser.add_argument("--finish-update", help=argparse.SUPPRESS)
    if not getattr(sys, "frozen", False):
        import timer_dev
        timer_dev.configure(parser)
    args = parser.parse_args()
    if args.finish_update:
        from island.releases import finish_update

        return finish_update(args.finish_update)
    if args.smoke_test:
        os.environ["QT_QPA_PLATFORM"] = "offscreen"
    # Set the native context before Qt creates any windows or queries screen geometry.
    set_dpi = getattr(ctypes.windll.user32, "SetProcessDpiAwarenessContext", None)
    if set_dpi:
        set_dpi(ctypes.c_void_p(-4))  # PER_MONITOR_AWARE_V2
    from PySide6.QtCore import QLocale
    from PySide6.QtGui import QFont
    from PySide6.QtWidgets import QApplication

    from island.overlay import SIZES, Island

    QLocale.setDefault(QLocale(QLocale.English, QLocale.UnitedStates))
    app = QApplication(sys.argv[:1])
    app.setApplicationName("Dynamic Island Python")
    app.setFont(QFont("Segoe UI", 10))
    if args.smoke_test:
        from importlib import import_module

        from island.demo import configure
        from island.weather import local_places

        for module in (
            "numpy",
            "zxingcpp",
            "pyaudiowpatch",
            "pycaw.pycaw",
            "winrt.windows.media.control",
            "winrt.windows.devices.geolocation",
        ):
            import_module(module)

        with tempfile.TemporaryDirectory() as tmp:
            u = Island(Path(tmp) / "preferences.json", services=False)
            u.frame.stop()
            configure(u, "MediaBig")
            paint_errors = []
            previous_hook = sys.excepthook
            sys.excepthook = lambda typ, exc, tb: paint_errors.append(exc)
            for name in SIZES:
                u.switch(name)
                u.visual_w, u.visual_h = u.target_size()
                u.layout_window()
                if u.grab().isNull():
                    raise RuntimeError("Unable to paint " + name)
            sys.excepthook = previous_hook
            if paint_errors:
                raise RuntimeError("Qt paint callback failed") from paint_errors[0]
            if not any(p.name == "Moscow" for p in local_places("Mos")):
                return 1
            u.close()
        return 0
    if args.view or args.headset is not None:
        from island.demo import configure

        view = args.view or "Headset"
        if view not in SIZES:
            parser.error("Choose a view from " + ", ".join(SIZES))
        with tempfile.TemporaryDirectory() as tmp:
            u = Island(Path(tmp) / "preferences.json", services=False)
            configure(
                u,
                view,
                max(0, min(100, args.headset if args.headset is not None else 70)),
                args.gadget,
            )
            u.closed.connect(app.quit)
            return app.exec()
    kernel = ctypes.windll.kernel32
    kernel.CreateMutexW.restype = ctypes.c_void_p
    handle = kernel.CreateMutexW(
        None, False, "Local\\DynamicIslandPython.SingleInstance"
    )
    if kernel.GetLastError() == 183:
        kernel.CloseHandle(ctypes.c_void_p(handle))
        return 0
    try:
        u = Island(
            Path(os.environ["LOCALAPPDATA"])
            / "DynamicIslandPython"
            / "preferences.json"
        )
        u.closed.connect(app.quit)
        if not getattr(sys, "frozen", False):
            timer_dev.install(u)
        if args.timer and args.timer > 0:
            u.start_timer(args.timer)
        return app.exec()
    finally:
        if handle:
            kernel.CloseHandle(ctypes.c_void_p(handle))


if __name__ == "__main__":
    logging.basicConfig(
        filename=Path(tempfile.gettempdir()) / "DynamicIslandPython.log",
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )
    try:
        sys.exit(main())
    except Exception:
        logging.getLogger(__name__).exception("Application error")
        if sys.stderr:
            raise
        sys.exit(1)
