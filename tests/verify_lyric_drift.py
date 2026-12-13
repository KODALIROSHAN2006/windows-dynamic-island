"""Developer-only 180-second synthetic LRC benchmark. Run with --realtime for wall-clock pacing."""

import csv
import math
import os
import sys
import tempfile
import time
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from PySide6.QtWidgets import QApplication

from island.lyrics import parse_lrc
from island.overlay import Island


def measure(realtime: bool) -> None:
    app = QApplication.instance() or QApplication([])
    with tempfile.TemporaryDirectory() as tmp:
        u = Island(Path(tmp) / "prefs.json", services=False)
        u.frame.stop()
        u.media = {"playing": True, "length": 180., "rate": 1.}
        u.bt_output = "Fixture"
        u.lines = parse_lrc("\n".join(f"[{s // 60:02}:{s % 60:02}.00]Line {s}" for s in range(180)))
        start = time.monotonic()
        elapsed = next_report = 0.
        last = -1
        rows = []
        peak = 0.
        while elapsed <= 180:
            u.now = start + elapsed
            if elapsed >= next_report:
                noise = .075 * math.sin(elapsed * 2.7)
                u.playback.report(("player", "track", "artist"), u.now, elapsed,
                                  elapsed + noise, True, 1., False)
                next_report = elapsed + .2 + .03 * math.sin(elapsed)
            error = u.position() - elapsed
            peak = max(peak, abs(error))
            index = u.current_lyric()[0]
            if index > last:
                rows.append((index, elapsed, 1000 * (elapsed - index - u.output_delay)))
                last = index
            if realtime:
                app.processEvents()
                time.sleep(.016)
                elapsed = time.monotonic() - start
            else:
                elapsed += .016
        u.close()
        destination = Path("build") / ("drift-live.csv" if realtime else "drift-sim.csv")
        destination.parent.mkdir(exist_ok=True)
        with destination.open("w", newline="") as log:
            writer = csv.writer(log)
            writer.writerow(["cue", "observed_seconds", "error_vs_audio_ms"])
            writer.writerows(rows)
        errors = [r[2] for r in rows]
        print(f"{len(rows)} cues, peak clock drift {peak*1000:.1f} ms, final drift {error*1000:.1f} ms, "
              f"cue error {min(errors):.1f} to {max(errors):.1f} ms, "
              f"mean absolute {sum(map(abs, errors)) / len(errors):.1f} ms")
        assert len(rows) == 180 and max(map(abs, errors)) <= 250


if __name__ == "__main__":
    measure("--realtime" in sys.argv)
