import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from PySide6.QtCore import QLocale, QPoint, Qt
from PySide6.QtGui import QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from island import lyrics, qr, releases, weather
from island.model import Countdown, Place, Preferences
from island.overlay import SIZES, Island

MOSCOW = Place("Moscow", "Russia", 55.75, 37.62, 524901)


class CoreTests(unittest.TestCase):
    def test_retired_preferences_are_dropped_without_resetting_scale(self):
        import json

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "prefs.json"
            path.write_text('{"rim":true,"accent":"Violet","scale":115}')
            prefs = Preferences.load(path)
            self.assertEqual(prefs.scale, 115)
            self.assertFalse(prefs.dnd)
            self.assertFalse({"rim", "accent"} & json.loads(path.read_text()).keys())

    def test_timer_fade_is_stereo_and_only_changes_first_300ms(self):
        from array import array

        from island.alarm import fade_in

        source = array("h", [12000, -12000] * 1000)
        faded = array("h", fade_in(source.tobytes(), 1000, 2))
        self.assertEqual(list(faded[:2]), [0, 0])
        self.assertEqual(faded[598:], source[598:])
        self.assertAlmostEqual(faded[300], 6000, delta=25)
        self.assertEqual(faded[300], -faded[301])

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
        row = {
            "id": 524901,
            "name": "Москва",
            "admin1": "Moscow",
            "country": "Russia",
            "latitude": 55.75,
            "longitude": 37.62,
        }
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
        ), self.assertRaises(ValueError):
            releases.latest()
        with (
            patch.dict(os.environ, {"ISLAND_RELEASE_REPO": "test/port"}),
            patch.object(releases, "fetch", return_value={"tag_name": "v2.0.0", "assets": []}),
            self.assertRaises(ValueError),
        ):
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

    def test_full_charge_rearm_and_dnd(self):
        u = self.u
        u.pref.network = False
        with patch.object(u, "notify") as notify:
            for state in [None, (True, 98), (True, 100), (True, 99), (True, 100),
                          (True, 94), (True, 100), (False, 100), (True, 100)]:
                u.on_system({"charge": state}, None)
            self.assertEqual(sum(c.args[0] == "Battery full, unplug" for c in notify.call_args_list), 3)
            u.pref.dnd = True
            u.on_system({"charge": (True, 94)}, None)
            notify.reset_mock()
            u.on_system({"charge": (True, 100)}, None)
            notify.assert_not_called()

    def test_track_notice_priority_and_timeout(self):
        u = self.u
        u.media = {"title": "First", "artist": "Artist", "playing": True}
        u.track_notice()
        self.assertFalse(u.transient)
        u.now += 1.1
        u.media["title"] = "Second"
        u.track_notice()
        self.assertEqual(u.view, "Toast")
        deadline = u.transient_until
        self.assertAlmostEqual(deadline - u.now, 2.)
        u.now += .5
        u.media["title"] = "Third"
        u.track_notice()
        self.assertEqual(u.transient_until, deadline)
        u.now += 1.1
        u.notify("Priority")
        u.track_notice()
        self.assertEqual(u.view, "Notice")
        u.now += 4
        u.pref.dnd = True
        u.track_notice()
        self.assertEqual(u.transient, "Notice")

    def test_bluetooth_lyrics_only_delay(self):
        u = self.u
        u.lines = [(2., "First"), (4., "Second")]
        u.media = {"length": 180., "position": 2.05, "rate": 1.}
        self.assertEqual(u.current_lyric()[0], 0)
        u.bt_output = "Headset"
        self.assertEqual(u.current_lyric()[0], -1)
        self.assertEqual(u.position(), 2.05)
        u.media["position"] = 2.16
        self.assertEqual(u.current_lyric()[0], 0)

    def test_battery_alerts_rearm_after_charging(self):
        self.u.pref.network = False
        with patch.object(self.u, "notify") as notify:
            for plugged, pct in [(False, 23), (False, 20), (False, 21), (False, 20),
                                 (False, 10), (True, 10), (True, 28), (False, 28), (False, 19)]:
                self.u.on_system({"charge": (plugged, pct)}, None)
            self.assertEqual([call.args[0].split()[0] for call in notify.call_args_list],
                             ["Low", "Low", "Charging", "On", "Low"])

    def test_pomodoro_and_regular_timer(self):
        self.u.start_timer(1500, True)
        self.u.finish_timer()
        self.assertEqual(self.u.phase, "Break")
        self.u.finish_timer()
        self.assertEqual(self.u.phase, "Focus")
        self.u.stop_timer()
        self.u.start_timer(60)
        self.u.finish_timer()
        self.assertTrue(self.u.ringing)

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

    def test_clock_weather_and_battery(self):
        from unittest.mock import Mock

        from PySide6.QtCore import QTime

        from island import views

        self.u.go("IdleBig")
        self.u.pref.place = MOSCOW
        self.u.system = {"charge": (True, 47)}
        self.u.report = {"current": {"weather_code": 61, "temperature_2m": 12}}
        for hour, label in [(0, "12:29 AM"), (12, "12:29 PM"), (14, "2:29 PM")]:
            canvas = Mock()
            with patch.object(views, "QTime") as clock:
                clock.currentTime.return_value = QTime(hour, 29)
                views.clock(self.u, canvas)
            labels = [call.args[4] for call in canvas.text.call_args_list]
            canvas.clock_time.assert_called_once_with(*label.split(), 59)
            canvas.bluetooth_status.assert_called_once_with(224, 101, None)
            self.assertIn("Moscow", labels)
            canvas.battery.assert_called_once_with(224, 65, (True, 47))
            canvas.weather_line.assert_called_once_with(263, 21, "12°", "rain")

        self.u.system = {}
        canvas = Mock()
        views.clock(self.u, canvas)
        canvas.battery.assert_not_called()

    def test_fixed_defaults_and_four_settings_rows(self):
        import json
        self.path.write_text(json.dumps({"version": 2, "save_text": False, "dnd": True,
                                         "display": "old", "fullscreen": True, "hotkeys": True}))
        pref = Preferences.load(self.path)
        self.assertTrue(pref.save_text and pref.dnd)
        self.assertFalse(pref.fullscreen)
        self.assertNotIn("hotkeys", json.loads(self.path.read_text()))
        self.assertNotIn("display", json.loads(self.path.read_text()))
        self.u.go("Settings")
        self.settle()
        self.u.grab()
        self.assertEqual([label for _, label, _ in self.u.hits],
                         ["Back", "Do Not Disturb", "Appearance", "Lyric transition", "Software update"])

    def wheel(self, fraction, delta, pixel=0):
        from PySide6.QtCore import QPointF
        from PySide6.QtGui import QWheelEvent

        x = fraction * self.u.sx * self.u.target_size()[0]
        event = QWheelEvent(QPointF(x, 10), QPointF(x, 10), QPoint(0, pixel),
                            QPoint(0, delta), Qt.NoButton, Qt.NoModifier, Qt.NoScrollPhase, False)
        self.u.wheelEvent(event)
        return event.isAccepted()

    def test_wheel_zones_frame_coalescing_and_timeout(self):
        u = self.u
        u.services = True
        u.brightness = 99
        u.audio = {"device": "USB", "volume": 1, "muted": False}
        for _ in range(4):
            self.assertTrue(self.wheel(.49, -30))
            self.assertTrue(self.wheel(.50, 30))
        self.assertFalse(u.volume_pending)
        self.assertIsNone(u.brightness_target)
        u.flush_wheel()
        self.assertEqual(u.brightness_target, 100)
        self.assertEqual(u.volume_state()["volume"], 0)
        self.assertEqual(u.volume_pending, [("", ("step", -2))])
        self.assertEqual(u.view, "Volume")
        self.settle()
        self.wheel(.25, 0, 120)
        u.flush_wheel()
        self.assertEqual(u.brightness_target, 98)
        self.assertEqual(u.view, "Brightness")
        u.now += 1.51
        u.resolve()
        self.assertEqual(u.view, "Idle")

    def test_wheel_exclusions_and_quick_brightness(self):
        u = self.u
        u.services = True
        self.assertFalse(self.wheel(.1, -120))
        for page in ("Menu", "Settings", "Shelf", "Weather", "Quick"):
            u.go(page)
            self.settle()
            self.assertFalse(self.wheel(.8, -120))
        self.assertNotIn("Brightness", [h[1] for h in u.hits])
        u.brightness = 55
        self.settle()
        u.grab()
        rect = next(h[0] for h in u.hits if h[1] == "Brightness")
        self.click(rect.center().x(), rect.center().y())
        self.assertAlmostEqual(u.brightness_target, 50, delta=1)
        self.assertFalse(u.volume_pending)
        u.go("IdleBig")
        u.pref.dnd = True
        self.settle()
        self.wheel(.25, -120)
        u.flush_wheel()
        self.assertEqual(u.view, "IdleBig")
        self.assertFalse(u.transient)
        self.assertAlmostEqual(u.brightness_target, 52, delta=1)

    def test_expanded_feedback_is_single_and_temporary(self):
        u = self.u
        u.go("IdleBig")
        self.settle()
        u.services = True
        u.brightness = 60
        u.audio = {"device": "USB", "volume": 53, "muted": False}
        normal = u.content_size()
        self.wheel(.25, 120)
        u.flush_wheel()
        self.assertEqual(u.brightness, 58)
        u.grab()
        expanded = u.content_size()
        self.assertGreater(expanded[1], normal[1])
        u.now += .2
        self.wheel(.75, -120)
        u.flush_wheel()
        self.assertEqual(u.volume_state()["volume"], 55)
        self.assertEqual(u.transient, "Volume")
        self.assertEqual(u.content_size(), expanded)
        u.grab()
        u.now += 1.51
        self.assertEqual(u.content_size(), normal)

    def test_brightness_serialization_throttle_and_readback(self):
        u = self.u
        u.brightness = 50
        with patch.object(u.jobs, "submit") as submit:
            u.set_brightness(52)
            u.poll_brightness()
            first = submit.call_args.args[1]
            u.set_brightness(54)
            u.poll_brightness()
            first(51, None)
            self.assertEqual(u.brightness, 54)
            u.now += .04
            u.poll_brightness()
            self.assertEqual(submit.call_count, 1)
            u.now += .02
            u.poll_brightness()
            self.assertEqual(submit.call_count, 2)
            submit.call_args.args[1](53, None)
            self.assertEqual(u.brightness, 53)

    def test_volume_fractional_ticks_keyboard_and_preview(self):
        self.u.media = {"source": "fixture"}
        self.u.go("MediaBig")
        self.u.audio = {"device": "USB", "volume": 70, "muted": False,
                            "player": {"source": "fixture", "volume": 30, "muted": False}}
        self.u.services = True
        for delta in (-30, -30, 0, -30, -30):
            self.wheel(.75, delta)
        self.u.flush_wheel()
        self.assertEqual(self.u.volume_state()["volume"], 32)
        QTest.keyClick(self.u, Qt.Key_Right)
        self.assertEqual(self.u.volume_pending, [("fixture", ("step", 4))])
        self.u.set_volume(level=45)
        self.u.set_volume(level=58)
        self.assertEqual(self.u.volume_pending, [("fixture", ("set", 58))])
        self.u.on_audio({"device": "USB", "volume": 70, "muted": False}, None)
        self.assertEqual(self.u.volume_state()["volume"], 58)
        with patch.object(self.u.jobs, "submit") as submit:
            self.u.write_volume()
            submit.call_args.args[1]({"device": "USB", "volume": 70, "muted": False,
                                         "player": {"source": "fixture", "volume": 57, "muted": False}}, None)
        self.assertEqual(self.u.volume_state()["volume"], 57)
        self.u.pref.app_volume = False
        self.assertEqual(self.u.volume_state()["volume"], 70)

    def test_clock_device_icons(self):
        from island.gadget import status_model

        self.assertEqual(status_model("OnePlus Nord Buds 3r", 3), "Earbuds")
        self.assertEqual(status_model("AirPods Pro", None), "Earbuds")
        self.assertEqual(status_model("Wireless", 5), "Headphones")
        self.assertEqual(status_model("JBL", 1), "Speaker")
        self.assertIsNone(status_model("Unknown", None))

    def test_replacing_headset_replays_original_motion(self):
        self.u.audio = {"device": "USB"}
        self.u.on_headset("USB", ("Earbuds", 82), None)
        self.u.go(None)
        self.u.on_headset("USB", ("Headphones", 80), None)
        self.assertEqual(self.u.view, "Headset")
        self.assertEqual(self.u.message[0], "Headphones")

    def test_expanded_pairing_disconnect_and_dnd(self):
        self.u.audio = {"device": "Buds"}
        self.u.go("IdleBig")
        self.u.on_headset("Buds", ("Buds", 70), None)
        self.assertEqual(self.u.view, "Headset")
        self.u.now += 3.55
        self.u.resolve()
        self.assertEqual(self.u.view, "Headset")
        self.u.now += 0.11
        self.u.resolve()
        self.assertEqual(self.u.view, "IdleBig")
        self.assertEqual(self.u.headset, ("Buds", 70))
        self.u.on_headset("Buds", None, None)
        self.assertIsNone(self.u.headset)
        self.u.pref.dnd = True
        self.u.on_headset("Buds", ("Buds", 70), None)
        self.assertEqual(self.u.view, "IdleBig")
        self.assertEqual(self.u.headset, ("Buds", 70))

    def test_original_pairing_keyframes(self):
        from unittest.mock import Mock

        from island import gadget

        self.assertEqual(gadget.STAY, 3.6)
        for age, frame, y in ((.08, 1, -2), (.98, 71, None), (2.23, 76, None)):
            painter = Mock()
            painter.opacity.return_value = 1.0
            gadget.draw_device(painter, Mock(), age, False)
            self.assertEqual(painter.drawPixmap.call_args_list[0].args[2], gadget.frame_rect(frame))
            if y is not None:
                self.assertAlmostEqual(painter.translate.call_args.args[1], y)
            painter.rotate.assert_not_called()
        painter = Mock()
        painter.opacity.return_value = 1.0
        gadget.draw_device(painter, Mock(), .98 + .7 / 6, True)
        self.assertAlmostEqual(painter.rotate.call_args.args[0], -13)
        painter.reset_mock()
        gadget.draw_device(painter, Mock(), None, True)
        painter.rotate.assert_not_called()
        self.assertEqual(painter.drawPixmap.call_args.args[2], gadget.frame_rect(71))

    def test_headset_replacement_restarts_but_battery_update_does_not(self):
        u = self.u
        u.audio = {"device": "Bluetooth"}
        u.on_headset("Bluetooth", ("Buds", None), None)
        start = u.changed
        u.now += .5
        u.on_headset("Bluetooth", ("Buds", 70), None)
        self.assertEqual(u.changed, start)
        u.on_headset("Bluetooth", ("Other Buds", 60), None)
        self.assertEqual(u.changed, u.now)
        self.assertAlmostEqual(u.transient_until - u.now, 3.6)

    def test_pairing_animation_and_clock_battery(self):
        from unittest.mock import Mock

        from island import views

        self.u.audio = {"device": "Headphones"}
        self.u.on_headset("Headphones", ("Headphones", 70), None)
        self.assertEqual(self.u.view, "Headset")
        self.assertIn("Connected", self.u.message[1])
        self.u.visual_w, self.u.visual_h = self.u.target_size()
        self.u.layout_window()
        # CI may have Windows animations disabled and no private sprite sheets.
        self.u.menu_motion = True
        first = self.u.grab().toImage()
        self.u.now += 0.35
        self.assertNotEqual(first, self.u.grab().toImage())
        self.u.menu_motion = False
        stationary = self.u.grab().toImage()
        self.u.now += 0.35
        self.assertEqual(stationary, self.u.grab().toImage())
        self.u.go("IdleBig")
        self.u.pref.dnd = True
        canvas = Mock()
        views.clock(self.u, canvas)
        canvas.bluetooth_status.assert_called_once_with(224, 101, ("Headphones", 70))
        self.assertNotIn("☾", canvas.text.call_args_list[0].args[4])
        self.u.on_headset("Headphones", None, None)
        self.assertIsNone(self.u.headset)

    def test_panel_shadow_and_row_clearance(self):
        from island import theme
        from island.shadow import MARGIN, render_shadow

        self.u.go("Menu")
        self.settle()
        self.u.grab()
        self.assertTrue(self.u.mask().isEmpty())
        self.assertTrue(self.u.shade.windowFlags() & Qt.WindowType.WindowTransparentForInput)
        for rect, _, _ in self.u.hits:
            self.assertEqual(rect.left(), theme.INSET)
            self.assertEqual(rect.right(), self.u.target_size()[0] - theme.INSET)
        for ratio in (1, 1.5):
            image = render_shadow(self.u.surface, self.u.shade.width(), self.u.shade.height(), ratio)
            x = image.width() // 2
            top = round(MARGIN * ratio)
            self.assertEqual(image.pixelColor(x, image.height() // 2).alpha(), 0)
            self.assertEqual(image.pixelColor(0, 0).alpha(), 0)
            above = image.pixelColor(x, top - 4)
            below = image.pixelColor(x, image.height() - top + 4)
            self.assertLess(0, above.alpha())
            self.assertLess(above.alpha(), below.alpha())
            self.assertLessEqual(below.alpha(), 115)
            self.assertEqual(below.getRgb()[:3], (0, 0, 0))
        self.u.hide()
        self.assertFalse(self.u.shade.isVisible())

    def test_menu_icons_at_all_scales_and_reduced_motion(self):
        from PySide6.QtCore import QAbstractAnimation

        from island.menu_icon import artwork

        with patch("island.windows.animations_enabled", return_value=False):
            self.u.go("Menu")
        for name in self.u.menu_icons:
            self.assertTrue(artwork(name).isValid())
        for scale in range(85, 131, 5):
            self.u.pref.scale = scale
            self.settle()
            self.u.grab()
            self.assertEqual([label for _, label, _ in self.u.hits], [
                "Timer", "File Shelf", "Weather", "Screen QR Code",
                "Settings", "Quit Island",
            ])
            for i, (rect, _, _) in enumerate(self.u.hits):
                self.assertEqual(rect.y(), 46 + i * 46)
                self.assertEqual(rect.height(), 44)
        self.u.pointer = self.u.hits[1][0].center()
        self.u.grab()
        anim = self.u.menu_icons["shelf"].animation
        self.assertEqual(anim.duration(), 150)
        self.assertEqual(anim.state(), QAbstractAnimation.Stopped)
        self.assertEqual(anim.currentValue(), 1.0)
        QTest.keyClick(self.u, Qt.Key_Down)
        self.u.grab()
        self.assertEqual(anim.currentValue(), 0.0)
        self.assertTrue(self.u.menu_icons["timer"].active)

    def test_drop_on_pill_through_qt(self):
        from PySide6.QtCore import QMimeData, QPointF, QUrl
        from PySide6.QtGui import QDragEnterEvent, QDragMoveEvent, QDropEvent

        item = self.path.parent / "drop.txt"
        item.write_text("test file")
        mime = QMimeData()
        mime.setUrls([QUrl.fromLocalFile(str(item))])
        self.settle()
        for kind in (QDragEnterEvent, QDragMoveEvent, QDropEvent):
            point = QPoint(40, 15)
            event = kind(QPointF(point) if kind is QDropEvent else point,
                         Qt.CopyAction | Qt.MoveAction, mime, Qt.LeftButton, Qt.NoModifier)
            self.app.sendEvent(self.u, event)
            self.assertTrue(event.isAccepted())
            self.assertEqual(event.dropAction(), Qt.CopyAction)
            self.assertEqual(self.u.dropping, kind is not QDropEvent)
        self.wait_for(lambda: bool(self.u.cards))
        self.assertEqual(self.u.view, "Shelf")
        self.assertEqual(self.u.cards[0].name, item.name)
        self.assertTrue(item.exists())

    def test_shelf_header_actions(self):
        self.u.go("Shelf")
        self.settle()
        self.u.grab()
        self.assertEqual(len(self.u.hits), 1)
        self.u.shelf.ingest("sample")
        self.u.grab()
        clear = next(r for r, label, _ in self.u.hits if label == "Clear all")
        self.assertEqual(clear.right(), self.u.content_size()[0] - 18)
        self.hit("Clear all")
        self.wait_for(lambda: not self.u.cards and self.u.undo_timer.isActive())
        self.hit("Undo clear")
        self.wait_for(lambda: len(self.u.cards) == 1)
        self.hit("Clear all")
        self.wait_for(lambda: not self.u.cards)

    def test_level_notifications_replace_and_obey_dnd(self):
        u = self.u
        u.audio = {"device": "Speakers", "volume": 40, "muted": False}
        u.on_brightness(None, None)
        u.on_brightness(45, None)
        self.assertEqual(u.view, "Idle")
        u.on_brightness(47, None)
        self.assertEqual(u.view, "Brightness")
        u.endpoint_volume("Speakers", 42, False)
        self.assertEqual(u.view, "Volume")
        self.assertAlmostEqual(u.transient_until - u.now, 1.5)
        u.now += 1.51
        u.resolve()
        self.assertEqual(u.view, "Idle")
        u.pref.dnd = True
        u.endpoint_volume("Speakers", 44, False)
        u.on_brightness(51, None)
        self.assertEqual(u.view, "Idle")
        self.assertEqual(u.audio["volume"], 44)

    def test_disconnect_pause_resume_and_debounce(self):
        u = self.u
        u.audio = {"device": "Headphones (Studio Buds)"}
        u.media = {"playing": True, "source": "player"}
        u.on_connections({"Studio Buds"}, None)
        self.assertEqual(u.view, "Headset")
        u.on_connections(set(), None)
        self.assertEqual(u.view, "Disconnected")
        self.assertEqual(u.media_queue, [("pause", "player")])
        self.hit("Resume")
        self.assertEqual(u.media_queue[-1], ("play", "player"))
        u.on_connections({"Studio Buds"}, None)
        u.on_connections(set(), None)
        self.assertEqual(len(u.media_queue), 2)
        u.now += 3
        u.pref.dnd = True
        u.go(None)
        u.on_connections({"Studio Buds"}, None)
        u.on_connections(set(), None)
        self.assertEqual(u.media_queue[-1], ("pause", "player"))
        self.assertNotEqual(u.view, "Disconnected")

    def test_privacy_is_ephemeral(self):
        u = self.u
        u.go("IdleBig")
        height = u.target_size()[1]
        u.on_privacy((("Recorder",), ("Camera",)), None)
        self.assertEqual(u.target_size()[1], height + 24)
        self.settle()
        u.save()
        self.assertNotIn("Recorder", self.path.read_text())
        u.on_privacy(((), ()), None)
        self.assertEqual(u.target_size()[1], height)

    def test_context_menu_navigation(self):
        self.click(59, 17, Qt.RightButton)
        self.assertEqual(self.u.view, "Menu")
        self.hit("Settings")
        self.hit("Do Not Disturb")
        self.assertTrue(Preferences.load(self.path).dnd)
        QTest.keyClick(self.u, Qt.Key_Escape)
        self.assertEqual(self.u.view, "Menu")
        self.click(110, 10, Qt.RightButton)
        self.assertEqual(self.u.view, "Idle")

    def test_deadline_ring_pause_restart_and_wake(self):
        u = self.u
        clock = [0.]
        u.timer.clock = lambda: clock[0]
        u.alarm = Mock()
        u.start_timer(60)
        clock[0] = 30.25
        self.assertEqual(u.timer.seconds_left, 29.75)
        self.assertEqual(u.timer.remaining, 30)
        u.timer.toggle()
        clock[0] += 120
        u.check_timer(resumed=True)
        self.assertEqual(u.timer.seconds_left, 29.75)
        u.timer.toggle()
        clock[0] += 90
        u.check_timer(resumed=True)
        u.check_timer(resumed=True)
        u.alarm.play.assert_called_once_with(loop=False)
        self.assertTrue(u.ringing)
        u.start_timer(60)
        self.assertEqual(u.timer.seconds_left, 60)
        self.assertFalse(u.ringing)
        u.alarm.reset_mock()
        u.menu_motion = False
        clock[0] += 62
        u.check_timer()
        u.alarm.play.assert_called_once_with(loop=True)
        u.now += 60
        u.check_timer()
        self.assertFalse(u.ringing)
        u.alarm.stop.assert_called_once()
        u.pref.dnd = True
        u.start_timer(10)
        u.alarm.reset_mock()
        clock[0] += 15
        u.check_timer()
        self.assertTrue(u.ringing)
        u.alarm.play.assert_not_called()
        self.click(20, 20)
        self.assertFalse(u.ringing)
        u.alarm.stop.assert_called_once()

    def test_timer_keys_finish_and_restore(self):
        u = self.u
        u.start_timer(7199)
        u.go("TimerBig")
        self.settle()
        QTest.keyClick(u, Qt.Key_Space)
        self.assertIsNone(u.timer.deadline)
        QTest.keyClick(u, Qt.Key_Space)
        self.assertIsNotNone(u.timer.deadline)
        QTest.keyClick(u, Qt.Key_Escape)
        self.assertFalse(u.timer.total)
        for key in (Qt.Key_Return, Qt.Key_Space, Qt.Key_Escape):
            u.start_timer(90)
            u.go("Settings")
            u.finish_timer()
            self.assertTrue(u.ringing)
            QTest.keyClick(u, key)
            self.assertFalse(u.ringing)
            self.assertEqual(u.view, "Settings")
        u.start_timer(5)
        u.finish_timer()
        u.last_ring -= 61
        u.tick()
        self.assertFalse(u.ringing)
        u.pref.dnd = True
        u.start_timer(5)
        u.finish_timer()
        self.assertTrue(u.ringing)
        self.assertEqual(u.view, "Notice")
        u.dismiss_timer()
        self.assertEqual(u.view, "Idle")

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

    def test_file_shelf_no_badge_remove_preserves_original(self):
        path = Path(self.tmp.name) / "Résumé.txt"
        path.touch()
        from PySide6.QtCore import QMimeData, QUrl
        from PySide6.QtGui import QDragEnterEvent, QDragMoveEvent, QDropEvent

        mime = QMimeData()
        mime.setUrls([QUrl.fromLocalFile(str(path))])
        for cls in (QDragEnterEvent, QDragMoveEvent, QDropEvent):
            event = cls(QPoint(45, 16), Qt.CopyAction | Qt.MoveAction, mime,
                        Qt.LeftButton, Qt.NoModifier)
            self.app.sendEvent(self.u, event)
            self.assertTrue(event.isAccepted())
            self.assertEqual(event.dropAction(), Qt.CopyAction)
        self.wait_for(lambda: len(self.u.cards) == 1)
        self.assertEqual(self.u.cards[0].name, path.name)
        self.assertNotEqual(self.u.shelf._path(self.u.cards[0].id), path)
        self.u.go(None)
        self.settle()
        self.assertFalse(self.u.bubble_hits)
        self.u.go("Shelf")
        self.assertEqual(self.u.view, "Shelf")
        self.hit("Remove " + path.name)
        self.assertTrue(path.exists())
        self.wait_for(lambda: not self.u.cards)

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

    def test_appearance_and_transition_picker(self):
        self.u.go("Settings")
        self.hit("Appearance")
        self.assertEqual(self.u.view, "Look")
        self.hit("Back")
        self.assertEqual(self.u.view, "Settings")
        self.hit("Appearance")
        QTest.keyClick(self.u, Qt.Key_Escape)
        self.assertEqual(self.u.view, "Settings")
        QTest.keyClick(self.u, Qt.Key_Escape)
        self.assertEqual(self.u.view, "Menu")
        self.hit("Settings")
        self.hit("Appearance")
        self.hit("Equalizer")
        self.assertEqual(self.u.pref.bars, "Dots")
        self.assertNotIn("Accent color", [label for _, label, _ in self.u.hits])
        self.hit("Back")
        self.hit("Lyric transition")
        self.assertEqual([h[1] for h in self.u.hits], ["Back", "Smooth", "Wave", "Drum"])
        for style in ("Drum", "Smooth", "Wave"):
            self.hit(style)
            self.assertEqual(self.u.pref.transition, style)
            self.assertEqual(Preferences.load(self.path).transition, style)
        QTest.keyClick(self.u, Qt.Key_Escape)
        self.assertFalse(self.u.transition_picker)
        self.assertEqual(self.u.view, "Settings")

    def test_transition_migration(self):
        import json

        obsolete = {"parting": True, "effects": False, "cursor": "Line", "sources": ["Deezer"]}
        self.path.write_text(json.dumps({"version": 3, "transition": "Drum", **obsolete}))
        self.assertEqual(Preferences.load(self.path).transition, "Drum")
        saved = json.loads(self.path.read_text())
        self.assertEqual(saved["version"], 5)
        self.assertFalse(obsolete.keys() & saved.keys())

    def test_appearance_expands_for_tiles_and_hides_palette(self):
        self.u.go("Look")
        height = self.u.target_size()[1]
        self.hit("Player background")
        self.assertEqual(self.u.target_size()[1], height + 61)
        self.assertNotIn("Accent color", [label for _, label, _ in self.u.hits])
        self.u.go("Settings")
        self.hit("Do Not Disturb")
        self.assertTrue(Preferences.load(self.path).dnd)
        self.hit("Lyric transition")
        self.hit("Back")
        self.assertEqual(self.u.view, "Settings")
        self.assertFalse(self.u.transition_picker)

    def test_all_reference_states_paint(self):
        self.u.media = {
            "title": "Song",
            "artist": "Artist",
            "source": "App",
            "playing": True,
            "length": 180,
            "at": self.u.now,
            "position": 25,
        }
        self.u.lines = [(0, "First"), (20, "Second"), (40, "Third")]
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
        self.assertIn("Screen QR Code", rendered())
        self.hit("Weather")
        self.assertIn("Choose a city", rendered())
        self.hit("Choose a city")
        self.assertEqual(self.u.input.placeholderText(), "Search for a city")
        self.u.place_msg = "No matching places"
        self.assertIn("No matching places", rendered())
        self.u.go(None)
        base = {"charge": (False, 80), "focus": False, "network": ("Offline", ""), "vpn": ()}
        self.u.on_system(base, None)
        self.u.on_system(dict(base, charge=(True, 80)), None)
        self.assertTrue(any("Charging" in s for s in rendered()))
        self.u.on_system(dict(base, focus=True), None)
        self.assertFalse(self.u.pref.dnd)
        self.assertFalse(any("Do Not Disturb on" in s for s in rendered()))
        self.u.go("Settings")
        self.hit("Do Not Disturb")
        self.assertTrue(Preferences.load(self.path).dnd)
        self.hit("Do Not Disturb")
        self.u.go(None)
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
        self.u.resolve()
        self.assertEqual(self.u.view, "Media")
        self.assertEqual(
            [p[1] for p in self.u.bubble_parts()], ["TimerBig"]
        )
        self.u.on_audio({"device": "USB", "volume": 30, "muted": False}, None)
        self.u.on_audio({"device": "USB", "volume": 40, "muted": False}, None)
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
        self.assertEqual(self.u.view, "Quick")
        self.assertFalse(self.u.media_queue)
        self.click(52, 17, Qt.MiddleButton)
        self.assertEqual(self.u.view, "Idle")

    def test_quick_controls_and_outside_click(self):
        from unittest.mock import patch

        u = self.u
        u.audio = {"volume": 68, "muted": False}
        u.go("IdleBig")
        self.click(60, 15, Qt.MiddleButton)
        self.assertEqual(u.view, "Quick")
        self.assertTrue(u.quick_controls.levels["Brightness"].isHidden())
        with patch.object(u, "media_action") as action:
            for label in ("Previous", "Play", "Next"):
                self.hit(label)
                self.assertEqual(u.view, "Quick")
            self.assertEqual([call.args[0] for call in action.call_args_list], ["previous", "toggle", "next"])
        u.media["playing"] = True
        u.audio["muted"] = True
        self.settle()
        self.assertEqual(u.quick_controls.buttons[1].accessibleName(), "Pause")
        self.assertEqual(u.quick_controls.buttons[3].accessibleName(), "Unmute")
        u.keyboard = 4
        QTest.keyClick(u, Qt.Key_Return)
        self.assertTrue(u.pref.dnd)
        self.assertEqual(u.view, "Quick")
        QTest.keyClick(u, Qt.Key_Escape)
        self.assertNotEqual(u.view, "Quick")
        for panel in ("Quick", "Menu"):
            u.go(panel)
            self.settle()
            u.outside_down = False
            with patch("island.windows.mouse_down", return_value=True), patch("island.overlay.QCursor") as cursor:
                cursor.pos.return_value = u.mapToGlobal(QPoint(-20, -20))
                u.check_outside_click()
            self.assertFalse(u.panel)

    def test_quick_gestures(self):
        u = self.u
        self.settle()
        point = QPoint(59, 17)
        QTest.mousePress(u, Qt.LeftButton, Qt.NoModifier, point)
        QTest.qWait(435)
        QTest.mouseRelease(u, Qt.LeftButton, Qt.NoModifier, point)
        self.assertEqual(u.view, "Quick")
        self.settle()
        QTest.keyClick(u, Qt.Key_Right)
        self.assertEqual(u.keyboard, 0)
        self.hit("DND off")
        self.assertTrue(u.pref.dnd)
        self.assertEqual(u.view, "Quick")
        self.hit("Menu")
        self.assertEqual(u.view, "Menu")
        QTest.keyClick(u, Qt.Key_Escape)
        self.settle()
        QTest.mousePress(u, Qt.LeftButton, Qt.NoModifier, point)
        QTest.mouseMove(u, point + QPoint(5, 0))
        self.assertFalse(u.long_press.isActive())
        QTest.mouseRelease(u, Qt.LeftButton, Qt.NoModifier, point)
        u.go("Shelf")
        self.click(59, 17, Qt.MiddleButton)
        self.click(59, 17, Qt.RightButton)
        self.assertEqual(u.view, "Shelf")


if __name__ == "__main__":
    unittest.main()
