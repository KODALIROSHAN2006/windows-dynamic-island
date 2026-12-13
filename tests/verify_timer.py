"""15-second native timer QA. Plays the actual Windows alarm briefly."""

import os
import sys
import tempfile
import time
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from island import timer_ui
from island.alarm import Alarm
from island.overlay import Island


def verify() -> None:
    app = QApplication.instance() or QApplication([])
    frames: list[tuple[float, float]] = []
    original = timer_ui.ring

    def sample(painter, box, fraction, seconds, opacity):
        frames.append((time.monotonic(), fraction))
        original(painter, box, fraction, seconds, opacity)

    with tempfile.TemporaryDirectory() as tmp, patch.object(timer_ui, "ring", sample):
        u = Island(Path(tmp) / "settings.json", services=False)
        u.alarm = Alarm()
        u.menu_motion = True
        try:
            u.start_timer(15)
            start = u.timer_started
            while not u.ringing and time.monotonic() - start < 18:
                app.processEvents()
                QTest.qWait(8)
            assert u.ringing and u.message[0] == "Time’s up"
            frames.append((time.monotonic(), 0.))
            values = [min(frames, key=lambda v: abs(v[0] - start - t))[1] for t in (0, 7.5, 15)]
            print("Ring fractions", values)
            assert all(abs(a - b) <= .02 for a, b in zip(values, (1., .5, 0.), strict=True))
            colors = [timer_ui.ring_color(t).name() for t in (10, 5, 1)]
            print("Colors", colors)
            assert colors == ["#fbbf24", "#fd8c2b", "#ff6431"]
            for burst in (0., 1.5, 3.):
                assert abs(timer_ui.shake_offset(burst + 1/32) - 6) < .001
                assert abs(timer_ui.shake_offset(burst + 3/32) + 6) < .001
                assert timer_ui.shake_offset(burst + .6) == 0
            for _ in range(100):
                if u.alarm.headers:
                    break
                QTest.qWait(10)
            assert len(u.alarm.headers) == 2 and u.alarm.headers[-1].loops > 1
            print("Loop submitted after", round((time.monotonic() - start - 15) * 1000), "ms")
            QTest.qWait(550)
            QTest.keyClick(u, Qt.Key_Escape)
            assert not u.ringing and not u.alarm.headers and not u.alarm.handle.value
        finally:
            u.close()


if __name__ == "__main__":
    verify()
