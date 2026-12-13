import json
import os
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QMimeData, QUrl
from PySide6.QtGui import QImage
from PySide6.QtTest import QSignalSpy, QTest
from PySide6.QtWidgets import QApplication

from island.shelf import LIMIT, OWN, ShelfService
from island.shelf_sources import EXCLUDE, HISTORY, ShelfSources, allowed


class ShelfTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.folder = self.root / "Screenshots"
        self.folder.mkdir()
        self.s = ShelfService(self.root)
        self.image = QImage(350, 140, QImage.Format_RGB32)
        self.image.fill(0xffaaccee)
        self.sleep = patch("island.shelf.time.sleep").start()
        self.addCleanup(patch.stopall)
        patch("island.shelf.windows.shell_thumbnail", return_value=None).start()

    def tearDown(self):
        self.s.close()
        self.tmp.cleanup()

    def test_pin_changes_metadata_without_removing_cached_file(self):
        source = self.shot(1)
        self.s.ingest(source)
        key = self.s.list()[0].id
        self.s._pin(key)
        self.s.close()
        self.s = ShelfService(self.root)
        self.assertTrue(self.s.list()[0].pinned)
        self.s._pin(key)
        self.assertEqual(self.s._file(self.s.entries[0]).read_bytes(), source.read_bytes())

    def test_pins_survive_eviction_and_restart(self):
        for i in range(4):
            self.s.ingest(f"favorite {i}")
            self.s._pin(self.s.list()[0].id)
        pins = {card.id for card in self.s.list() if card.pinned}
        self.assertEqual(len(pins), 3)
        for i in range(15):
            self.s.ingest(f"new {i}")
        self.s.close()
        self.s = ShelfService(self.root)
        self.assertEqual(len(self.s.list()), 10)
        self.assertEqual({card.id for card in self.s.list() if card.pinned}, pins)
        self.s._pin(pins.pop())
        self.assertEqual(len(self.s.list()), 10)

    def shot(self, n):
        path = self.folder / f"shot{n}.png"
        self.image.fill(0xffaabb00 + n)
        self.assertTrue(self.image.save(str(path)))
        return path

    def test_dedupe_clipboard_and_png_both_orders(self):
        self.s.ingest(self.image)
        original = self.s.entries[0]
        path = self.folder / "Snip.png"
        self.image.save(str(path), quality=70)
        self.s.ingest(path)
        self.s.ingest(self.image)
        self.assertEqual([c.name for c in self.s.list()], ["Snip.png"])
        self.assertFalse(self.s._file(original).exists())
        self.assertFalse(self.s.entries[0].clipboard)
        self.assertEqual(QImage.fromData(self.s.list()[0].preview).width(), 256)
        path.unlink()
        self.assertTrue(self.s._file(self.s.entries[0]).exists())

    def test_duplicate_window_and_newest(self):
        first, second = self.shot(1), self.shot(2)
        with patch("island.shelf.time.time", side_effect=[1, 2, 5, 7, 99]):
            for path in (first, second, first, first, first):
                self.s.ingest(path)
        self.assertEqual([e.created for e in self.s.entries], [7, 2, 1])

    def test_cap_remove_clear_and_eviction(self):
        paths = [self.shot(i) for i in range(12)]
        self.s.ingest(paths[0])
        evicted = self.s.entries[0]
        for path in paths[1:]:
            self.s.ingest(path)
            self.assertLessEqual(len(self.s.list()), 10)
        self.assertFalse((self.s.cache / evicted.id).exists())
        self.assertEqual(len(list(self.s.cache.iterdir())), 10)
        self.assertEqual(self.s.list()[0].name, paths[-1].name)
        self.s.remove(self.s.list()[0].id)
        self.s.clear()
        self.s.close()
        self.assertFalse(self.s.list())
        self.assertFalse(list(self.s.cache.iterdir()))
        self.assertTrue(all(p.exists() for p in paths))

    def test_clear_undo_keeps_new_items_and_expires(self):
        self.s.ingest(self.shot(1))
        cached = self.s.cache / self.s.list()[0].id
        self.s._clear()
        self.assertEqual(json.loads(self.s.index.read_bytes())["items"], [])
        self.s.ingest("new capture")
        self.s._undo_clear()
        self.assertEqual(len(self.s.list()), 2)
        self.assertEqual(self.s.list()[1].id, cached.name)
        self.assertTrue(cached.exists())
        self.s._clear()
        self.s._forget_clear()
        self.s._undo_clear()
        self.assertFalse(cached.exists())
        self.assertFalse(self.s.list())

    def test_atomic_failure_recovery_missing_and_orphan(self):
        self.s.ingest(self.shot(1))
        before = self.s.index.read_bytes()
        with patch("island.shelf.os.replace", side_effect=OSError), self.assertRaises(OSError):
            self.s._clear()
        self.assertEqual(self.s.index.read_bytes(), before)
        self.assertFalse((self.root / "shelf.json.tmp").exists())
        self.s.ingest(self.shot(2))
        self.s.close()
        self.s.index.write_bytes(b"{bad")
        self.s._file(self.s.entries[0]).unlink()
        (self.s.cache / "orphan").write_bytes(b"orphan")
        self.s = ShelfService(self.root)
        self.assertEqual([c.name for c in self.s.list()], ["shot1.png"])
        self.assertEqual(len(list(self.s.cache.iterdir())), 1)
        self.assertEqual(json.loads(self.s.index.read_bytes())["version"], 1)
        self.s.close()
        for p in (self.s.index, self.s.backup):
            p.write_bytes(b"[]")
        self.s = ShelfService(self.root)
        self.assertFalse(self.s.list())

    def test_catch_up_seed_restart_and_order(self):
        now = time.time()
        for i in reversed(range(13)):
            stamp = now - (90000 if i == 12 else 100 - i)
            os.utime(self.shot(i), (stamp, stamp))
        (self.folder / "~temp.png").write_bytes(b"no")
        self.s.catch_up([self.folder])
        self.assertEqual([c.name for c in self.s.list()], [f"shot{i}.png" for i in range(11, 1, -1)])
        self.s.close()
        late = self.shot(22)
        self.s = ShelfService(self.root)
        self.assertEqual(len(self.s.list()), 10)
        self.s.catch_up([self.folder])
        self.assertEqual(self.s.list()[0].name, late.name)
        self.s._clear()
        self.s.catch_up([self.folder])
        self.assertFalse(self.s.list())

    def test_clipboard_privacy_and_own_writes(self):
        for flag, value in ((EXCLUDE, b""), (HISTORY, bytes(4)), (OWN, b"1")):
            data = QMimeData()
            data.setImageData(self.image)
            data.setData(f'application/x-qt-windows-mime;value="{flag}"' if flag != OWN else flag, value)
            self.assertFalse(allowed(data))
        text = QMimeData()
        text.setText("fixture only")
        self.assertTrue(allowed(text))
        self.assertFalse(allowed(text, save_text=False))
        image = QMimeData()
        image.setImageData(self.image)
        self.assertTrue(allowed(image))
        self.s.accept_mime(image)
        file = QMimeData()
        path = self.shot(9)
        file.setUrls([QUrl.fromLocalFile(str(path))])
        self.assertTrue(allowed(file))
        self.s.accept_mime(file)
        self.s.close()
        self.assertEqual([c.name for c in self.s.list()], [path.name, "Clipboard.png"])
        self.assertFalse(allowed(self.s._mime(path)))

    def test_concurrent_ingest_and_bad_files(self):
        large = self.root / "oversize"
        with large.open("wb") as stream:
            stream.truncate(LIMIT + 1)
        self.s.ingest(large)
        self.s.ingest(self.folder)
        paths = [self.shot(i) for i in range(7)]
        with ThreadPoolExecutor(6) as workers:
            list(workers.map(self.s.ingest, paths * 2))
        self.assertEqual(len(self.s.list()), 7)
        self.assertEqual(len(json.loads(self.s.index.read_bytes())["items"]), 7)
        self.assertEqual(len(list(self.s.cache.iterdir())), 7)

    def test_text_privacy_and_toggle(self):
        for text in ("", " \n\t", "abcdefghijklmn0123456789", "password: example",
                     "token=example", '{"api_key": "example"}',
                     "prefix\n-----BEGIN RSA PRIVATE KEY-----\nfixture"):
            self.s.ingest(text)
        self.assertFalse(self.s.list())
        data = QMimeData()
        data.setText("ordinary note")
        self.s.accept_mime(data, save_text=False)
        self.assertFalse(allowed(data, False))
        for flag in (EXCLUDE, HISTORY):
            data.setData(flag, bytes(4))
            self.assertFalse(allowed(data))
            data.removeFormat(flag)
        data.setImageData(self.image)
        self.assertTrue(allowed(data, False))
        self.s.accept_mime(data, save_text=False)
        self.s.close()
        self.assertEqual([c.name for c in self.s.list()], ["Clipboard.png"])

    def test_text_shared_history_and_round_trip(self):
        self.s.ingest(self.shot(1))
        evicted = self.s.entries[0]
        for i in range(9):
            self.s.ingest(f"note {i}")
        text = "First\nSecond\n" + "a" * 20000
        self.s.ingest(text)
        self.s.ingest(text)
        self.assertEqual(len(self.s.list()), 10)
        self.assertFalse(self.s._file(evicted).exists())
        self.assertEqual(self.s.list()[0].lines, ("First", "Second…"))
        self.s.close()
        self.s.index.write_bytes(b"broken")
        self.s = ShelfService(self.root)
        item = self.s.entries[0]
        self.assertEqual(item.kind, "clipboard-text")
        self.assertEqual(item.text, text[:20000])
        with patch("island.shelf.QApplication") as app, patch("island.shelf.QDrag") as drag:
            self.s.copy(item.id)
            data = app.clipboard.return_value.setMimeData.call_args.args[0]
            self.assertFalse(allowed(data))
            self.assertEqual(data.text(), text[:20000])
            self.s.drag(item.id)
            self.assertEqual(drag.return_value.setMimeData.call_args.args[0].text(), text[:20000])
        self.s._remove(item.id)
        self.assertNotIn(item.id, self.s.backup.read_text())

    def test_drag_exports_cached_file_without_removal(self):
        original = self.shot(7)
        self.s.ingest(original)
        original.unlink()
        card, = self.s.list()
        with patch("island.shelf.QDrag") as drag:
            self.s.drag(card.id)
            data = drag.return_value.setMimeData.call_args.args[0]
            exported = Path(data.urls()[0].toLocalFile())
            self.assertTrue(exported.is_file())
            self.assertTrue(exported.is_relative_to(self.s.cache))
            self.assertEqual(exported.name, original.name)
            self.assertEqual(self.s.list(), (card,))

    def test_native_monitor_rejects_flagged_data_before_read(self):
        with patch("island.shelf_sources.screenshot_folders", return_value=set()):
            sources = ShelfSources(self.s)
        sources.stop()
        sources.sequence = -1
        with patch("island.shelf_sources.QApplication") as app, \
                patch("island.shelf_sources.private_clipboard", return_value=True):
            clipboard = app.clipboard.return_value
            clipboard.ownsClipboard.return_value = False
            sources.capture()
            clipboard.mimeData.assert_not_called()
        self.assertFalse(self.s.list())

    def test_watcher_and_resume(self):
        with patch("island.shelf_sources.screenshot_folders", return_value={self.folder}):
            sources = ShelfSources(self.s)
            sources.clipboard.stop()
            self.addCleanup(sources.stop)
            self.s.pool.submit(lambda: None).result()
            scan = QSignalSpy(sources.debounce.timeout)
            QTest.qWait(30)
            self.shot(1)
            self.assertTrue(scan.wait(5000))
            self.s.pool.submit(lambda: None).result(timeout=5)
            self.assertEqual(len(self.s.list()), 1)
            sources.stop()
            self.shot(2)
            sources.restart()
            sources.clipboard.stop()
            self.s.pool.submit(lambda: None).result()
            self.assertEqual(self.s.list()[0].name, "shot2.png")
