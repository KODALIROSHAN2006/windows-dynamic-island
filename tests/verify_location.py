"""Live Windows acceptance check. Each phase starts a separate Python process."""

import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def verify(phase, path):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication

    from island import weather
    from island.overlay import Island

    app = QApplication([])
    window = Island(path, services=False)
    window.go("Place")
    if phase == "select":
        # Observe the real provider's response while exercising the normal search field.
        provider = weather.live_places
        returned = {}

        def observed(query):
            places = provider(query)
            returned[query] = places
            return places

        weather.live_places = observed
        for letter in "Mos":
            QTest.keyClicks(window.input, letter)
            query = window.input.text()
            deadline = time.monotonic() + 20
            while time.monotonic() < deadline:
                app.processEvents()
                matches = [
                    p
                    for p in window.search.results
                    if p.id == 524901 and p.name == "Moscow"
                ]
                if matches and (
                    query != "Mos"
                    or any(
                        p.id == 524901 and p.name == "Moscow"
                        for p in returned.get(query, [])
                    )
                ):
                    print(query, [p.name for p in window.search.results], flush=True)
                    break
                time.sleep(0.015)
            else:
                raise AssertionError(f"Missing English result for {query}")
        QTest.keyClick(window.input, Qt.Key_Return)
        assert window.view == "Weather" and window.pref.place.name == "Moscow"
    else:
        assert window.pref.place.id == 524901 and window.pref.place.name == "Moscow"
        assert window.search.results == [window.pref.place]
        print("Reopened location picker:", window.pref.place.name, flush=True)
    window.close()


if __name__ == "__main__":
    if len(sys.argv) == 3:
        verify(sys.argv[1], Path(sys.argv[2]))
    else:
        with tempfile.TemporaryDirectory() as directory:
            for phase in ("select", "reopen"):
                subprocess.run(
                    [
                        sys.executable,
                        __file__,
                        phase,
                        str(Path(directory) / "settings.json"),
                    ],
                    check=True,
                    timeout=75,
                )
