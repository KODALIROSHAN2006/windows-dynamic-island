import os
import unittest
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from island import weather_icons, windows


class WeatherTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_icons_and_sun_times(self):
        report = {"daily": {"time": ["2026-12-12"], "sunrise": ["2026-12-12T07:30"],
                            "sunset": ["2026-12-12T17:30"]}}
        for hour, expected in (("07:29", True), ("07:30", False), ("17:30", True)):
            self.assertEqual(weather_icons.night(report, "2026-12-12T" + hour), expected)
        self.assertFalse(weather_icons.night({}, "2026-12-12T06:00"))
        self.assertTrue(weather_icons.night({}, "2026-12-12T18:00"))
        self.assertEqual(weather_icons.icon_for(0, True), "moon")
        self.assertEqual(weather_icons.icon_for(2, True), "partly-night")
        for code, icon in [(0, "sun"), (2, "partly"), (3, "cloud"), (61, "rain"),
                           (65, "heavy"), (95, "storm"), (71, "snow"), (45, "fog"),
                           ("wind", "wind"), ("heavy_rain", "heavy"), (None, "cloud")]:
            self.assertEqual(weather_icons.icon_for(code, False), icon)
        for key in weather_icons.ART:
            self.assertTrue(weather_icons.renderer(key).isValid())


class VolumeTests(unittest.TestCase):
    def setUp(self):
        self.api = patch.object(windows, "AudioUtilities").start()
        self.addCleanup(patch.stopall)
        self.master = self.api.GetSpeakers.return_value.EndpointVolume
        self.master.GetMasterVolumeLevelScalar.return_value = 0.78
        self.master.GetMute.return_value = False
        self.session = Mock()
        self.session.GetMasterVolume.return_value = 0.36
        self.session.GetMute.return_value = True
        self.api.GetAllSessions.return_value = [Mock(SimpleAudioVolume=self.session)]
        patch.object(windows, "source_owns_process", return_value=True).start()

    def test_player_readback_and_mute(self):
        state = windows.audio_state("player", ("step", 2))
        self.session.SetMasterVolume.assert_called_once_with(0.38, None)
        self.assertEqual(state["player"]["volume"], 36)
        self.assertEqual(state["volume"], 78)
        self.master.SetMasterVolumeLevelScalar.assert_not_called()
        self.session.reset_mock()
        windows.audio_state("player", ("mute", 0))
        self.session.SetMute.assert_called_once_with(0, None)
        self.session.SetMasterVolume.assert_not_called()

    def test_missing_player_never_adjusts_master(self):
        self.api.GetAllSessions.return_value = []
        with self.assertRaises(OSError):
            windows.audio_state("player", ("set", 90))
        self.master.SetMasterVolumeLevelScalar.assert_not_called()

    def test_clamp_and_mute_without_changing_level(self):
        for target, result in ((-10, 0), (120, 1)):
            windows.audio_state("", ("set", target))
            self.master.SetMasterVolumeLevelScalar.assert_called_with(result, None)
        self.master.reset_mock()
        windows.audio_state("", ("mute", 0))
        self.master.SetMute.assert_called_once_with(1, None)
        self.master.SetMasterVolumeLevelScalar.assert_not_called()
