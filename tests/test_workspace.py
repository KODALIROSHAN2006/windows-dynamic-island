import json
import os
import tempfile
import unittest
from email.message import Message
from io import BytesIO
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

from island import gemini
from island.model import Settings, profile_root
from island.study import Entry, Planner, calendar


class WorkspaceTests(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def test_profiles(self) -> None:
        self.assertEqual(profile_root(self.root), self.root)
        p = self.root / "preferences.json"
        p.write_text(json.dumps(dict(version=5, progress="Continuous \u00b7 Lift")))
        self.assertNotEqual(profile_root(self.root), self.root)
        self.assertEqual(Settings.load(p).seek_hover, "Lift")
        p.unlink()
        (self.root / "shelf.json").write_text('{"mtime_ns":1234}')
        self.assertNotEqual(profile_root(self.root), self.root)

    def test_import(self) -> None:
        events = calendar(
            "BEGIN:VEVENT\nSUMMARY:Read\n ing\nDTSTART:20260101T000000Z\nEND:VEVENT"
        )
        self.assertEqual(events, [Entry("Event", "Reading", 1767225600)])
        with self.assertRaises(ValueError):
            calendar("BEGIN:VEVENT\nDTSTART;TZID=Unknown:20250101T010000\nEND:VEVENT")

    def test_alert(self) -> None:
        p = self.root / "planner.json"
        plan = Planner(p)
        item = Entry("Assignment", "Read book", 1)
        self.assertTrue(item.matches("BOOK assign"))
        self.assertEqual(plan.add([item, item]), 1)
        self.assertEqual(Planner(p).alert(), ["Read book"])
        self.assertEqual(Planner(p).alert(), [])
        p.write_bytes(b"{")
        with self.assertRaises(OSError):
            Planner(p).add([item])
        self.assertEqual(p.read_bytes(), b"{")

    def test_gemini(self) -> None:
        with (
            patch.dict(
                os.environ,
                {"GEMINI_API_KEY": "test-only", "GEMINI_MODEL": "gemini-test"},
            ),
            patch.object(gemini, "build_opener") as build,
            patch("island.gemini.time.sleep"),
        ):
            send = build.return_value.open
            send.side_effect = [
                TimeoutError(),
                BytesIO(b'{"candidates":[{"content":{"parts":[{"text":"answer"}]}}]}'),
            ]
            self.assertEqual(gemini.ask("question"), "answer")
            self.assertEqual(send.call_count, 2)
            req = send.call_args.args[0]
            self.assertNotIn("test-only", req.full_url)
            self.assertEqual(req.host, "generativelanguage.googleapis.com")
            self.assertEqual(
                json.loads(req.data), {"contents": [{"parts": [{"text": "question"}]}]}
            )
            send.side_effect = HTTPError(req.full_url, 403, "denied", Message(), None)
            self.assertIn("403", gemini.ask("question"))
            self.assertEqual(send.call_count, 3)
            os.environ["GEMINI_API_KEY"] = ""
            self.assertIn("GEMINI_API_KEY", gemini.ask("question"))
            self.assertEqual(send.call_count, 3)
