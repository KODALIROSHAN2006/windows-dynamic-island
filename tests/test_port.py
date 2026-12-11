import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from PySide6.QtCore import QLocale, QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QImage

from island import lyrics, qr, releases, weather
from island.model import Countdown, Place, Preferences
from island.overlay import Island, SIZES

MOSCOW = Place("Moscow", "Russia", 55.75, 37.62, 524901)


class CoreTests(unittest.TestCase):
    def test_countdown_pause_resume_expire(self):
        t = [0.0]
        timer = Countdown(lambda: t[0])
        timer.start(60)
        t[0] = 2.3
        timer.toggle()
        t[0] = 15
        self.assertEqual(timer.remaining, 58)
        timer.toggle()
        t[0] = 73
        self.assertEqual(timer.remaining, 0)

    def test_prefix_index_first_three_keystrokes(self):
        for query in ["M", "Mo", "Mos"]:
            names = [p.name for p in weather.local_places(query)]
            self.assertIn("Moscow", names)
            self.assertTrue(
                all(weather.folded(n).startswith(query.lower()) for n in names)
            )

    def test_provider_language_and_region(self):
        row = dict(
            id=524901,
            name="Москва",
            admin1="Moscow",
            country="Russia",
            latitude=55.75,
            longitude=37.62,
        )
        with patch.object(weather, "fetch", return_value={"results": [row]}) as ask:
            self.assertEqual(weather.live_places("Mos"), [MOSCOW])
            self.assertEqual(ask.call_args.args[1]["language"], "en")
            self.assertEqual(ask.call_args.args[1]["name"], "Mos")

    def test_latin_fallback_and_names(self):
        self.assertEqual(
            weather.display_name({"name": "鎌倉", "asciiname": "Kamakura"}), "Kamakura"
        )
        self.assertEqual(
            weather.display_name(
                {"name": "鎌倉", "alternatenames": ["鎌倉市", "Kamakura"]}
            ),
            "Kamakura",
        )
        self.assertEqual(weather.display_name({"name": "鎌倉"}), "鎌倉")
        self.assertEqual(weather.display_name({"name": "São Tomé"}), "São Tomé")

    def test_provider_coordinates_win_for_same_id(self):
        native = Place("Москва", "Russia", 55.755, 37.617, MOSCOW.id)
        merged = weather.merge_places([MOSCOW], [native])[0]
        self.assertEqual((merged.name, merged.longitude), ("Moscow", native.longitude))
        other = Place("Moscow", "Idaho, United States", 46.73, -117, 5601538)
        self.assertEqual(
            weather.merge_places([MOSCOW], [MOSCOW, other]), [MOSCOW, other]
        )

    def test_native_search_key_returns_english_display_name(self):
        with patch.object(
            weather, "city_index", return_value={"м": [("москва", MOSCOW)]}
        ):
            self.assertEqual(weather.local_places("Мос"), [MOSCOW])

    def test_saved_names_and_paths(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "prefs.json"
            file = Path(folder) / "Демо.txt"
            file.touch()
            p = Preferences(place=MOSCOW, shelf=[str(file)], scale=115)
            p.save(path)
            self.assertEqual(Preferences.load(path), p)
            file.unlink()
            self.assertEqual(Preferences.load(path).shelf, [])

    def test_invalid_settings_recover(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "prefs.json"
            path.write_text("{")
            self.assertEqual(Preferences.load(path), Preferences())

    def test_lrc_multiple_timestamps_and_unicode(self):
        self.assertEqual(
            lyrics.parse_lrc("[00:01.50][00:08.00]L’été\n[00:14.20]星"),
            [(1.5, "L’été"), (8.0, "L’été"), (14.2, "星")],
        )

    def test_update_feed_separation_and_digest(self):
        with patch.dict(os.environ, {"ISLAND_RELEASE_REPO": ""}):
            self.assertEqual(releases.latest(), {})
        with patch.dict(
            os.environ, {"ISLAND_RELEASE_REPO": "mihailkotovski/DynamicIsland"}
        ):
            with self.assertRaises(ValueError):
                releases.latest()
        with patch.dict(os.environ, {"ISLAND_RELEASE_REPO": "test/port"}):
            with patch.object(
                releases, "fetch", return_value={"tag_name": "v2.0.0", "assets": []}
            ):
                with self.assertRaises(ValueError):
                    releases.latest()

    def test_qr_decoder_roundtrip(self):
        import zxingcpp
        from PIL import Image
        from PIL.ImageQt import ImageQt

        code = zxingcpp.create_barcode(
            "https://example.org/demo", zxingcpp.BarcodeFormat.QRCode
        )
        img = Image.fromarray(
            __import__("numpy").asarray(zxingcpp.write_barcode_to_image(code, scale=5))
        )
        self.assertEqual(
            qr.decode(QImage(ImageQt(img.convert("RGBA")))), "https://example.org/demo"
        )

    def test_qr_retry_preserves_padded_rows(self):
        image = QImage(31, 17, QImage.Format_RGB888)
        image.fill(Qt.white)
        with patch("zxingcpp.read_barcodes", return_value=[]) as scan:
            self.assertEqual(qr.decode(image), "")
        self.assertEqual([call.args[0].shape for call in scan.call_args_list],
                         [(17, 31, 3), (34, 62)])


class OverlayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        QLocale.setDefault(QLocale(QLocale.English))

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "prefs.json"
        self.u = Island(self.path, services=False)
        self.u.frame.stop()
        self.settle()

    def tearDown(self):
        self.u.close()
        self.tmp.cleanup()

    def settle(self):
        self.u.now = time.monotonic()
        self.u.changed = self.u.now - 1
        self.u.visual_w, self.u.visual_h = self.u.target_size()
        self.u.layout_window()
        self.app.processEvents()
        self.u.repaint()

    def click(self, x, y, button=Qt.LeftButton):
        self.settle()
        QTest.mouseClick(
            self.u, button, pos=QPoint(round(x * self.u.sx), round(y * self.u.sy))
        )
        self.settle()

    def hit(self, label):
        self.settle()
        target = next(r for r, name, _ in self.u.hits if name == label)
        self.click(target.center().x(), target.center().y())

    def wait_for(self, condition):
        end = time.monotonic() + 7
        while time.monotonic() < end:
            self.app.processEvents()
            if condition():
                return
            time.sleep(0.01)
        self.fail("Timed out waiting for GUI operation")

    def test_click_expand_close_and_context_menu(self):
        self.click(59, 17)
        self.assertEqual(self.u.view, "IdleBig")
        self.click(112, 50)
        self.assertEqual(self.u.view, "Idle")
        self.click(59, 17, Qt.RightButton)
        self.assertEqual(self.u.view, "Menu")
        self.hit("Settings")
        self.hit("Network notifications")
        self.assertFalse(Preferences.load(self.path).network)
        self.click(110, 10, Qt.RightButton)
        self.assertEqual(self.u.view, "Menu")
        self.click(110, 10, Qt.RightButton)
        self.assertEqual(self.u.view, "Idle")

    def test_timer_setup_presets_pause_stop_and_alarm(self):
        self.u.go("TimerSet")
        self.hit("5 min")
        self.hit("Start")
        self.assertEqual(self.u.view, "Timer")
        self.click(60, 17)
        self.hit("Pause or resume timer")
        self.assertIsNone(self.u.timer.deadline)
        self.hit("Stop timer")
        self.assertEqual(self.u.view, "Idle")
        self.u.start_timer(0.01)
        time.sleep(0.03)
        self.u.tick()
        self.assertTrue(self.u.ringing)
        self.assertEqual(self.u.view, "Notice")
        self.click(100, 30)
        self.assertFalse(self.u.ringing)

    def test_file_shelf_bubble_remove_preserves_original(self):
        path = Path(self.tmp.name) / "Résumé.txt"
        path.touch()
        self.u.add_files([str(path), str(path)])
        self.assertEqual(self.u.pref.shelf, [str(path)])
        self.u.go(None)
        self.settle()
        self.assertEqual(self.u.bubble_hits[0][1], "Shelf")
        self.click(146, 17)
        self.assertEqual(self.u.view, "Shelf")
        self.hit("Remove " + path.name)
        self.assertTrue(path.exists())
        self.assertFalse(self.u.pref.shelf)

    def test_actual_entry_race_select_and_restart(self):
        # Delay the first remote response until after the later response was painted.
        started = threading.Event()
        release = threading.Event()

        def provider(query):
            if query == "Mo":
                started.set()
                release.wait(5)
                return [Place("Earlier result", "", 0, 0, -1)]
            return [MOSCOW]

        with patch.object(weather, "live_places", side_effect=provider):
            self.u.go("Place")
            QTest.keyClicks(self.u.input, "M")
            self.wait_for(
                lambda: MOSCOW.name in [p.name for p in self.u.search.results]
            )
            QTest.keyClicks(self.u.input, "o")
            self.wait_for(started.is_set)
            self.assertIn("Moscow", [p.name for p in self.u.search.results])
            QTest.keyClicks(self.u.input, "s")
            self.wait_for(lambda: MOSCOW in self.u.search.results)
            rev = self.u.search.revision
            with patch.object(
                self.u.search, "accept", wraps=self.u.search.accept
            ) as accept:
                release.set()
                self.wait_for(
                    lambda: any(call.args[0] < rev for call in accept.call_args_list)
                )
            self.assertNotIn("Earlier result", [p.name for p in self.u.search.results])
            self.assertEqual(self.u.input.text(), "Mos")
            self.hit("Moscow, Russia")
            self.assertEqual(self.u.view, "Weather")
        self.u.close()
        self.u = Island(self.path, services=False)
        self.u.frame.stop()
        self.u.go("Place")
        self.assertEqual(self.u.pref.place, MOSCOW)
        self.assertEqual(self.u.search.results, [MOSCOW])

    def test_typing_clear_and_navigation_invalidate(self):
        self.u.go("Place")
        self.u.input.setText("Mün")
        rev = self.u.search.revision
        self.u.input.clear()
        self.assertFalse(self.u.search.accept(rev, [MOSCOW]))
        self.u.go("Weather")
        self.assertFalse(self.u.search.accept(rev + 1, [MOSCOW]))

    def test_appearance_and_lyric_settings(self):
        self.u.go("Look")
        self.hit("Equalizer")
        self.assertEqual(self.u.pref.bars, "Dots")
        self.hit("Violet")
        self.assertEqual(Preferences.load(self.path).accent, "Violet")
        self.u.go("Lyrics")
        self.hit("At the cursor")
        self.assertEqual(self.u.pref.cursor, "Column")
        for source in list(self.u.pref.sources):
            self.hit(source)
        self.assertEqual(len(self.u.pref.sources), 1)

    def test_appearance_expands_for_tiles_and_keeps_accent_clickable(self):
        self.u.go("Look")
        height = self.u.target_size()[1]
        self.hit("Player background")
        self.assertEqual(self.u.target_size()[1], height + 61)
        self.hit("Violet")
        self.assertEqual(Preferences.load(self.path).accent, "Violet")
        self.u.go("Settings")
        self.hit("Lyrics")
        self.assertFalse(Preferences.load(self.path).lyrics)
        self.hit("Lyric settings")
        self.assertEqual(self.u.view, "Lyrics")

    def test_all_reference_states_paint(self):
        self.u.media = dict(
            title="Song",
            artist="Artist",
            source="App",
            playing=True,
            length=180,
            at=self.u.now,
            position=25,
        )
        self.u.lines = [(0, "First"), (20, "Second"), (40, "Third")]
        self.u.obs = dict(
            available=True,
            active=True,
            size=1200,
            seconds=30,
            paused=False,
            scene="Scene",
        )
        self.u.timer.start(90)
        self.u.report = {
            "current": {
                "temperature_2m": 5,
                "weather_code": 3,
                "wind_speed_10m": 2,
                "apparent_temperature": 3,
            },
            "hourly": {
                "time": ["2026-01-01T10:00"] * 6,
                "temperature_2m": [5] * 6,
                "weather_code": [3] * 6,
            },
        }
        for mode in SIZES:
            with self.subTest(mode=mode):
                self.u.switch(mode)
                self.settle()
                self.assertFalse(self.u.grab().isNull())

    def test_interactive_english_copy_and_proper_names(self):
        from island.paint import Canvas

        def rendered():
            strings = []
            draw = Canvas.text

            def observe(canvas, x, y, w, h, value, *args, **kwargs):
                strings.append(str(value))
                return draw(canvas, x, y, w, h, value, *args, **kwargs)

            with patch.object(Canvas, "text", observe):
                self.settle()
                self.u.grab()
            return strings

        self.u.go("Menu")
        self.assertIn("Screen QR code", rendered())
        self.hit("Weather")
        self.assertIn("Choose a city", rendered())
        self.hit("Choose a city")
        self.assertEqual(self.u.input.placeholderText(), "Search for a city")
        self.u.place_msg = "No matching places"
        self.assertIn("No matching places", rendered())
        self.u.go(None)
        base = dict(charge=(False, 80), focus=False, network=("Offline", ""), vpn=())
        self.u.on_system(base, None)
        self.u.on_system(dict(base, charge=(True, 80)), None)
        self.assertTrue(any("Charging" in s for s in rendered()))
        self.u.on_system(dict(base, focus=True), None)
        self.assertTrue(any("Do Not Disturb on" in s for s in rendered()))
        self.u.on_system(dict(base, network=("Wi-Fi", "Кафе")), None)
        self.assertIn("Кафе", rendered())
        self.u.on_system(dict(base, vpn=("Réseau privé",)), None)
        self.assertIn("VPN connected", rendered())
        self.assertIn("Réseau privé", rendered())
        self.u.on_system(base, None)
        self.assertIn("VPN disconnected", rendered())
        self.u.alert("Volume control unavailable")
        self.assertIn("Volume control unavailable", rendered())

    def test_media_priority_secondary_bubbles_and_notices(self):
        from PySide6.QtCore import QPointF

        for split, connected in ((0.82, True), (1.0, False)):
            shape, bubble = self.u.shell_outline(118, 34, 1, 76 * split, split)
            between = QPointF((118 + bubble.left()) / 2, 17)
            self.assertEqual(shape.contains(between), connected)
        self.u.timer.start(300)
        self.u.media = {"title": "Live session", "playing": True}
        self.u.obs = {"active": True, "seconds": 12}
        self.u.resolve()
        self.assertEqual(self.u.view, "Media")
        self.assertEqual(
            [p[1] for p in self.u.bubble_parts()], ["RecordBig", "TimerBig"]
        )
        self.u.on_audio(dict(device="USB", volume=30, muted=False), None)
        self.u.on_audio(dict(device="USB", volume=40, muted=False), None)
        self.assertEqual(self.u.view, "Volume")
        self.u.on_headset("USB", ("My headphones", 19), None)
        self.assertEqual(self.u.view, "Headset")
        self.assertIn("Low battery", self.u.message[1])

    def test_qr_cancel_and_middle_click(self):
        self.u.go("Qr")
        self.u.region_finished(None)
        self.assertFalse(self.u.capture)
        self.u.go(None)
        self.click(52, 17, Qt.MiddleButton)
        self.assertGreater(self.u.hidden_until, self.u.now + 4)


if __name__ == "__main__":
    unittest.main()
