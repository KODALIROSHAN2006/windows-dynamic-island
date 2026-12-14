"""Opt-in real time test. Plays the Windows chime briefly."""

import os
import tempfile
import time
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from island.screens import shift
from island.theme import heat
from island.window import Island
from tests.render import capture
from timer_dev import enable


def run() -> None:
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    os.environ["QT_QPA_FONTDIR"] = r"C:\Windows\Fonts"
    app = QApplication([])
    with tempfile.TemporaryDirectory() as tmp:
        u = Island(Path(tmp), False)
        try:
            u.motion = True
            enable(u, 15)
            end = u.timer.end
            assert end
            pending = [15.0, 10.0, 7.5, 5.0, 1.0]
            last = 0.0
            gap = 0.0
            while not u.finished:
                app.processEvents()
                now = time.time()
                if last:
                    gap = max(gap, now - last)
                last = now
                assert now - end < 2
                if pending and end - now <= pending[0]:
                    at = pending.pop(0)
                    left = u.timer.left()
                    print(at, round(100 * left / 15, 2), heat(left))
                    assert abs(left - at) < 0.3
                    if at < 15:
                        capture(u, 1.5).save(f"build/timer-{at}.png")
                QTest.qWait(5)
            print(
                "finish delay ms",
                round((time.time() - end) * 1000),
                "max poll gap ms",
                round(1000 * gap),
                "pcm bytes",
                len(u.alarm.wave),
                "active",
                bool(u.alarm.buffer),
            )
            assert u.view == "Finished" and not pending and u.timer.left() == 0
            QTest.qWait(700)
            capture(u, 1.5).save("build/finished.png")
            print("shake", shift(0.03125), shift(0.09375), shift(1.53125))
            start = time.perf_counter()
            QTest.keyClick(u, Qt.Key.Key_Space)
            print("dismiss ms", round((time.perf_counter() - start) * 1000, 2))
            assert not u.finished and not u.alarm.buffer
            assert gap <= 0.25
        finally:
            u.shutdown()
        app.quit()


if __name__ == "__main__":
    run()
