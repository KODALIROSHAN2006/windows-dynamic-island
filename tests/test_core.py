import json
import math
import os
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from PySide6.QtCore import QEvent, QMimeData, QPoint, QPointF, QRectF, Qt, QUrl
from PySide6.QtGui import QDragEnterEvent, QDropEvent, QImage, QPainter, QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from island import art, devices, lyrics, theme, weather
from island.model import Position, Settings, Timer
from island.screens import shift
from island.shelf import Shelf, private, safe
from island.window import Island

os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["QT_QPA_FONTDIR"] = r"C:\Windows\Fonts"
app = QApplication([])


class Case(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def widget(self) -> Island:
        u = Island(self.root, False)

        def dispose() -> None:
            u.shutdown()
            u.shade.deleteLater()
            u.deleteLater()
            app.sendPostedEvents(None, QEvent.Type.DeferredDelete)

        self.addCleanup(dispose)
        u.motion = False
        return u

    def shelf(self) -> Shelf:
        s = Shelf(self.root)
        self.addCleanup(s.close)
        return s

    def test_concurrent_cap_and_repair(self) -> None:
        s = self.shelf()
        with ThreadPoolExecutor(4) as pool:
            list(pool.map(s.ingest, [f"note {i}" for i in range(18)]))
        self.assertEqual(len(s.items), 10)
        s.ingest("latest")
        s.ingest("latest")
        self.assertEqual(len(s.items), 10)
        self.assertEqual(s.items[0].text, "latest")
        s.close()
        s.index.write_bytes(b"{")
        orphan = s.base / ("f" * 32)
        orphan.mkdir()
        restored = self.shelf()
        self.assertEqual(restored.items, s.items)
        self.assertFalse(orphan.exists())
        with patch("island.model.os.replace", side_effect=OSError):
            with self.assertRaises(OSError):
                restored.commit(())
        self.assertEqual(len(restored.items), 10)

    def test_eviction_and_catchup(self) -> None:
        s = self.shelf()
        s.catch({self.root})
        s.close()
        time.sleep(0.03)
        for i in range(2):
            img = QImage(40, 40, QImage.Format.Format_RGB32)
            img.fill(i + 1)
            self.assertTrue(img.save(str(self.root / f"{i}.png")))
            time.sleep(0.03)
        s = self.shelf()
        s.catch({self.root})
        self.assertEqual([v.name for v in s.items], ["1.png", "0.png"])
        s.ingest(img)
        self.assertEqual(len(s.items), 2)
        path = s.file(s.items[0])
        for i in range(10):
            s.ingest(str(i))
        self.assertFalse(path.exists())

    def test_privacy(self) -> None:
        for key in [
            "ExcludeClipboardContentFromMonitorProcessing",
            "CanIncludeInClipboardHistory",
            "application/x-island-owned",
        ]:
            data = QMimeData()
            data.setData(key, b"\0" * 4)
            self.assertTrue(private(data))
        for value in [
            "   ",
            "token=123",
            "api_key: secret",
            "password=abc",
            "-----BEGIN PRIVATE KEY-----",
            "a1" * 14,
        ]:
            self.assertFalse(safe(value))
        self.assertEqual(len(safe("word " * 5000)), 20000)

    def test_drop(self) -> None:
        u = self.widget()
        path = self.root / "sample.txt"
        path.write_text("sample")
        mime = QMimeData()
        mime.setUrls([QUrl.fromLocalFile(str(path))])
        enter = QDragEnterEvent(
            QPoint(20, 15),
            Qt.DropAction.CopyAction,
            mime,
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier,
        )
        app.sendEvent(u, enter)
        self.assertTrue(enter.isAccepted())
        drop = QDropEvent(
            QPointF(20, 15),
            Qt.DropAction.CopyAction,
            mime,
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier,
        )
        app.sendEvent(u, drop)
        self.assertTrue(drop.isAccepted())
        u.shelf.close()
        path.unlink()
        self.assertEqual(u.shelf.file(u.shelf.items[0]).read_text(), "sample")

    def test_clock(self) -> None:
        pos = Position()
        peak = 0.0
        for n in range(11251):
            stamp = n * 0.016
            if n % 22 == 0:
                pos.report("a", stamp, stamp + 0.08 * math.sin(stamp), 1.0)
            peak = max(peak, abs(stamp - pos.read(stamp)))
        self.assertLess(peak + 0.15, 0.25)
        pos.report("a", 181, 12, 0)
        self.assertEqual(pos.read(200), 12)
        pos.report("a", 201, 90, 1)
        pos.report("a", 200, 999, 1)
        self.assertEqual(pos.read(202), 91)
        pos.report("b", 203, 0, 1)
        self.assertEqual(pos.read(204), 1)
        self.assertEqual(lyrics.parse("[offset:100]\n[00:01.00]line"), [(0.9, "line")])

    def test_location_migration(self) -> None:
        path = self.root / "settings.json"
        path.write_text(json.dumps(dict(scale=120, rim=True, accent="Artwork")))
        cfg = Settings.load(path)
        for q in ("M", "Mo", "Mos"):
            cities = weather.local_places(q)
            self.assertTrue(cities and all(weather.latin(c.name) for c in cities))
        cfg.place = next(c for c in cities if c.name == "Moscow")
        cfg.save(path)
        self.assertNotIn("rim", json.loads(path.read_bytes()))
        self.assertEqual(Settings.load(path), cfg)

    def test_paired(self) -> None:
        u = self.widget()
        e = u.engine
        e.output = devices.Audio("Headphones (Test Buds)", 50)
        device = e.output.device
        e.pair(device, devices.match(device, [("Test Buds", "BTH", None)]))
        self.assertEqual(u.resolve(), "Headset")
        from island import earbuds

        assert e.notice
        self.assertAlmostEqual(e.notice.until - e.notice.start, 3.6)
        self.assertEqual(
            (earbuds.sheet().width(), earbuds.sheet().height()), (1296, 1008)
        )
        self.assertEqual(earbuds.sway(0, -140, 0.9, 11, 1.25), -140)
        self.assertAlmostEqual(earbuds.sway(0.98, -140, 0.9, 11, 1.25), 0)
        self.assertEqual(art.pose(0), (12.0, 26.0))
        self.assertAlmostEqual(art.pose(3)[0], 32, places=5)
        e.notice = None
        e.pair(device, ("Test Buds", 70))
        self.assertIsNone(e.notice)
        e.media = {"playing": True}
        with patch.object(e, "control") as command:
            e.pair(device, None)
            e.pair(device, None)
            command.assert_called_once_with("pause")
        self.assertEqual(u.resolve(), "Disconnected")
        e.notice = None
        u.cfg.dnd = True
        e.pair(device, ("Test Buds", 70))
        self.assertIsNone(e.notice)
        self.assertIsNotNone(e.headset)

    def test_gestures(self) -> None:
        u = self.widget()
        QTest.mouseClick(u, Qt.MouseButton.RightButton)
        self.assertEqual(u.view, "Menu")
        QTest.mouseClick(u, Qt.MouseButton.MiddleButton)
        self.assertEqual(u.view, "Quick")
        QTest.keyClick(u, Qt.Key.Key_Escape)
        self.assertEqual(u.view, "Idle")
        QTest.mousePress(u, Qt.MouseButton.LeftButton)
        QTest.qWait(455)
        QTest.mouseRelease(u, Qt.MouseButton.LeftButton)
        self.assertEqual(u.view, "Quick")
        u.close_page()
        u.engine.light = 50

        def wheel(x: int) -> None:
            event = QWheelEvent(
                QPointF(x, 12),
                QPointF(x, 12),
                QPoint(),
                QPoint(0, -120),
                Qt.MouseButton.NoButton,
                Qt.KeyboardModifier.NoModifier,
                Qt.ScrollPhase.ScrollUpdate,
                False,
            )
            app.sendEvent(u, event)

        wheel(15)
        self.assertEqual(u.engine.light, 52)
        with patch.object(u.engine, "volume") as volume:
            wheel(u.width() - 10)
            u.open_page("Shelf")
            wheel(320)
            volume.assert_called_once_with("step", 2)

    def test_ring(self) -> None:
        for f in (1.0, 0.5, 0.1, 0.0):
            image = QImage(320, 320, QImage.Format.Format_ARGB32)
            image.fill(0)
            with QPainter(image) as p:
                art.ring(p, QRectF(0, 0, 320, 320), f, theme.AMBER)
            count = sum(
                image.pixelColor(
                    round(160 + 140 * math.sin(i * math.tau / 360)),
                    round(160 - 140 * math.cos(i * math.tau / 360)),
                ).alpha()
                > 0
                for i in range(360)
            )
            self.assertAlmostEqual(count / 360, f, delta=0.04)
        self.assertEqual(shift(0.03125), 6)
        self.assertEqual(shift(0.09375), -6)
        self.assertEqual(theme.heat(0), theme.HOT.lower())
        timer = Timer()
        timer.start(15)
        timer.toggle()
        a = timer.left()
        time.sleep(0.02)
        self.assertEqual(timer.left(), a)
        timer.toggle()
        self.assertAlmostEqual(timer.left(), a, delta=0.02)

    def test_alarm_cleanup(self) -> None:
        u = self.widget()
        u.cfg.dnd = True
        with patch.object(u.alarm, "play") as play:
            for i in range(10):
                u.start_timer(15)
                u.timer.end = time.time() - 1
                u.tick()
                self.assertEqual(u.view, "Finished")
                if i == 0:
                    u.finished -= 61
                    u.tick()
                elif i == 1:
                    QTest.mouseClick(u, Qt.MouseButton.LeftButton)
                else:
                    QTest.keyClick(
                        u,
                        [Qt.Key.Key_Return, Qt.Key.Key_Space, Qt.Key.Key_Escape][i % 3],
                    )
                self.assertFalse(u.finished or u.timer.total or u.alarm.buffer)
            play.assert_not_called()

    def test_lyric_sources(self) -> None:
        from threading import Barrier

        barrier = Barrier(6)

        def search(source: str, *args: object) -> lyrics.Lines:
            barrier.wait(timeout=3)
            if source == "Deezer":
                raise TimeoutError
            return [(2.0, "line")] if source == "LRCLIB" else []

        catalogue = lyrics.Catalogues()
        self.addCleanup(catalogue.close)
        with patch.object(lyrics, "lookup", side_effect=search) as mock:
            for _ in range(2):
                self.assertEqual(catalogue.search("A", "B", 180), [(2.0, "line")])
            self.assertEqual(mock.call_count, 6)
        with patch.object(
            lyrics,
            "request",
            return_value=[
                dict(
                    trackName="A",
                    artistName="B",
                    duration=184,
                    syncedLyrics="[00:02]line",
                )
            ],
        ):
            self.assertEqual(lyrics.lookup("LRCLIB", "A", "B", 180), [])
            self.assertEqual(lyrics.lookup("LRCLIB", "A", "B", 181), [(2.0, "line")])

    def test_battery(self) -> None:
        e = self.widget().engine
        for plugged, level, alert in [
            (False, 21, False),
            (False, 20, True),
            (False, 19, False),
            (False, 10, True),
            (True, 10, True),
            (True, 100, True),
            (True, 100, False),
            (False, 100, True),
        ]:
            e.notice = None
            e.status(
                (
                    dict(charge=(plugged, level), network=("", ""), vpn=False),
                    False,
                    False,
                )
            )
            self.assertEqual(e.notice is not None, alert)

    def test_volume(self) -> None:
        with patch("island.devices.AudioUtilities.GetSpeakers") as speakers:
            ctrl = speakers.return_value.EndpointVolume
            ctrl.GetMasterVolumeLevelScalar.return_value = 0.99
            ctrl.GetMute.return_value = False
            devices.volume("step", 2)
            ctrl.SetMasterVolumeLevelScalar.assert_called_once_with(1.0, None)
            devices.volume("mute")
            ctrl.SetMute.assert_called_with(1, None)
            ctrl.GetMute.return_value = True
            devices.volume("mute")
            ctrl.SetMute.assert_called_with(0, None)
            self.assertEqual(ctrl.SetMasterVolumeLevelScalar.call_count, 1)
            devices.volume("set", -3)
            ctrl.SetMasterVolumeLevelScalar.assert_called_with(0.0, None)

    def test_update_feed(self) -> None:
        from island import releases

        with (
            patch.dict(os.environ, {"ISLAND_RELEASE_REPO": "owner/project"}),
            patch.object(releases, "fetch") as fetch,
        ):
            fetch.return_value = {"tag_name": "v1.0.0"}
            self.assertTrue(releases.latest()["current"])
            fetch.return_value = {
                "tag_name": "v1.2.2",
                "assets": [{"name": releases.ASSET, "digest": "sha256:" + "a" * 64}],
            }
            self.assertEqual(releases.latest()["tag_name"], "1.2.2")
            fetch.return_value = {
                "tag_name": "v1.2.2",
                "assets": [{"name": releases.ASSET}],
            }
            with self.assertRaises(ValueError):
                releases.latest()

    def test_qr(self) -> None:
        import numpy as np
        import zxingcpp

        from island.decoder import decode

        code = zxingcpp.create_barcode("sample", zxingcpp.BarcodeFormat.QRCode)
        pixels = np.asarray(zxingcpp.write_barcode_to_image(code, scale=5))
        h, w = pixels.shape
        image = QImage(
            pixels.tobytes(), w, h, w, QImage.Format.Format_Grayscale8
        ).copy()
        self.assertEqual(decode(image), "sample")
        image.fill(0)
        self.assertFalse(decode(image))

    def test_stale_city(self) -> None:
        from island.model import Place

        u = self.widget()
        e = u.engine
        with patch.object(e, "job") as queue:
            e.search("M")
            first = queue.call_args.args[2]
            e.search("Mos")
            last = queue.call_args.args[2]
            city = Place("Moscow", "Russia", 55.75, 37.62)
            last([city])
            first([])
            self.assertEqual(e.results, [city])
            u.first_city()
            self.assertEqual(Settings.load(u.path).place, city)

    def test_menu_navigation(self) -> None:
        u = self.widget()
        u.panel("Menu")
        u.grab()
        self.assertEqual(
            [hit.key for hit in u.hits],
            ["TimerSet", "Shelf", "Weather", "Qr", "Tools", "Settings", "Quit"],
        )
        for _ in range(6):
            QTest.keyClick(u, Qt.Key.Key_Down)
        QTest.keyClick(u, Qt.Key.Key_Return)
        self.assertEqual(u.view, "Settings")
        u.action("Look")
        QTest.keyClick(u, Qt.Key.Key_Escape)
        self.assertEqual(u.view, "Settings")
        u.action("Transition")
        u.action("choose:0")
        self.assertEqual(u.cfg.transition, "Smooth")
        self.assertEqual(u.view, "Picker")
        QTest.keyClick(u, Qt.Key.Key_Escape)
        self.assertEqual(u.view, "Settings")

    def test_workspace(self) -> None:
        u = self.widget()
        u.action("Tools")
        panel = u.workspace
        assert panel is not None
        panel.title.setText("Practice")
        panel.add()
        panel.query.setText("practice")
        self.assertEqual(panel.results.count(), 1)
        panel.results.setCurrentRow(0)
        panel.activate()
        self.assertTrue(u.planner.entries[0].done)
        panel.light.setChecked(True)
        self.assertTrue(Settings.load(u.path).light)
        panel.light.setChecked(False)
        panel.tabs.setCurrentIndex(3)
        panel.sample()
        self.assertIn("CPU", panel.stats.text())
        panel.pomodoro()
        self.assertFalse(panel.monitor.isActive())
        self.assertEqual(u.timer.total, 1500)
        u.dismiss()
        self.assertEqual(u.timer.total, 300)
        u.action("Stop")
        self.assertFalse(u.focus_phase)
