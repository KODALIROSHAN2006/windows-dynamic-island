import ctypes
import unittest
from unittest.mock import patch

import psutil
from PySide6.QtWidgets import QApplication, QWidget

from island import windows


class MediaSourceTest(unittest.TestCase):
    def test_executable_identity_and_matching_window_title(self):
        process = psutil.Process()
        self.assertTrue(windows.source_owns_process(process.name(), process))
        self.assertFalse(windows.source_owns_process("unrelated-" + process.name(), process))
        app = QApplication.instance() or QApplication([])
        if app.platformName() != "windows":
            self.skipTest("Window selection requires the native Windows Qt platform")
        players = [QWidget(), QWidget()]
        try:
            for player, title in zip(players, ["First player", "Playing a requested track"]):
                player.setWindowTitle(title)
                player.show()
            app.processEvents()
            with patch.object(ctypes.windll.user32, "SetForegroundWindow") as activate:
                windows.open_source(process.name(), "REQUESTED TRACK")
            self.assertEqual(activate.call_args.args[0].value, int(players[1].winId()))
        finally:
            for player in players:
                player.close()
