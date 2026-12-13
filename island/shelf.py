"""Single-writer shelf. The view receives immutable cards, never filesystem paths."""

from __future__ import annotations

import ctypes as ct
import hashlib
import json
import logging
import os
import re
import shutil
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from uuid import uuid4

from PySide6.QtCore import QEvent, QMimeData, QObject, Qt, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices, QDrag, QImage, QPixmap
from PySide6.QtWidgets import QApplication

from . import windows

LIMIT = 50 * 1024 * 1024
IMAGES = {".png", ".jpg", ".jpeg", ".bmp", ".gif", ".webp", ".tif", ".tiff"}
OWN = "application/x-dynamic-island-shelf"
TEXT = "clipboard-text"
SECRET = re.compile(
    r"-----BEGIN [^-\r\n]*PRIVATE KEY-----|"
    r"\b(?:password|passwd|pwd|(?:access[_ -]?|refresh[_ -]?|auth[_ -]?)?token|"
    r"api[_ -]?key|client[_ -]?secret|authorization)\b['\"]?\s*(?:[:=]|\s+\S)|"
    r"\bbearer\s+\S+", re.IGNORECASE
)


def safe_text(text: str) -> str:
    token = text.strip()
    if not token or SECRET.search(text):
        return ""
    if (len(token) >= 20 and not re.search(r"\s", token)
            and any(c.isalpha() for c in token) and any(c.isdigit() for c in token)):
        return ""
    return text[:20000] if text[:20000].strip() else ""


def text_mime(text):
    data = QMimeData()
    data.setText(text)
    data.setData(OWN, b"1")
    return data


@dataclass(frozen=True)
class Card:
    id: str
    name: str
    preview: bytes
    lines: tuple[str, ...] = ()
    pinned: bool = False


@dataclass(frozen=True)
class Entry:
    id: str
    name: str
    digest: str
    pixels: str
    created: float
    clipboard: bool
    kind: str = "file"
    text: str = ""
    pinned: bool = False

    def valid(self):
        return (
            isinstance(self.pinned, bool)
            and self.kind in ("file", TEXT)
            and (self.kind != TEXT or (self.text and safe_text(self.text) == self.text))
            and re.fullmatch("[a-f0-9]{32}", self.id)
            and self.name not in ("", ".", "..")
            and Path(self.name).name == self.name
            and ":" not in self.name
            and re.fullmatch("[a-f0-9]{64}", self.digest)
            and isinstance(self.pixels, str)
            and isinstance(self.created, (float, int))
            and isinstance(self.clipboard, bool)
        )


def atomic(path: Path, data: bytes):
    temp = path.with_suffix(path.suffix + ".tmp")
    try:
        with temp.open("wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


class ShelfService(QObject):
    changed = Signal(tuple)
    error = Signal(str)
    highlight = Signal(bool)
    dropped = Signal()
    cleared = Signal()

    def __init__(self, root: Path):
        super().__init__()
        self.cache = root / "shelf-cache"
        self.cache.mkdir(parents=True, exist_ok=True)
        self.index = root / "shelf.json"
        self.backup = root / "shelf.json.bak"
        self.lock = threading.RLock()
        self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="Shelf")
        self.closed = False
        self.dragging = False
        self.entries: tuple[Entry, ...] = ()
        self.cards: tuple[Card, ...] = ()
        self._cleared: tuple[Entry, ...] = ()
        self.watermark = 0
        self._restore()

    def _file(self, item: Entry):
        return self.cache / item.id / "file" / item.name

    @staticmethod
    def _limited(entries):
        pins = [item for item in entries if item.pinned][:3]
        recent = [item for item in entries if not item.pinned][:10 - len(pins)]
        return tuple(item for item in entries if item in pins or item in recent)

    def _restore(self):
        for path in (self.index, self.backup):
            try:
                obj = json.loads(path.read_bytes())
                if obj["version"] != 1 or not isinstance(obj["items"], list):
                    continue
                entries = [Entry(**entry) for entry in obj["items"]]
                if not all(entry.valid() for entry in entries):
                    continue
                self.watermark = max(0, int(obj["mtime_ns"]))
                self.entries = self._limited([e for e in entries if e.kind == TEXT or self._file(e).is_file()])
                break
            except (ValueError, KeyError, TypeError, OSError, OverflowError):
                continue
        self._publish()
        if self.index.exists() or self.backup.exists():
            self.flush()
        keep = {e.id for e in self.entries}
        for path in self.cache.iterdir():
            if path.name not in keep:
                self._discard(path)

    def _discard(self, path):
        try:
            if path.is_symlink() or path.is_file():
                path.unlink(missing_ok=True)
            elif path.exists():
                shutil.rmtree(path)
        except OSError:
            logging.getLogger(__name__).warning("Shelf cleanup deferred until restart")

    def _persist(self, entries, watermark):
        payload = json.dumps({"version": 1, "mtime_ns": watermark,
                                  "items": [asdict(e) for e in entries]}).encode()
        atomic(self.index, payload)
        try:
            atomic(self.backup, payload)
        except OSError:
            self.error.emit("Could not update the shelf backup")

    def _publish(self):
        cards = []
        for entry in self.entries:
            if entry.kind == TEXT:
                lines = entry.text.splitlines()
                if len(lines) > 2:
                    lines[1] += "…"
                cards.append(Card(entry.id, entry.name, b"", tuple(lines[:2]), entry.pinned))
                continue
            try:
                preview = (self.cache / entry.id / "preview.png").read_bytes()
            except OSError:
                preview = b""
            cards.append(Card(entry.id, entry.name, preview, pinned=entry.pinned))
        self.cards = tuple(cards)
        self.changed.emit(self.cards)

    def _commit(self, entries):
        entries = self._limited(entries)
        previous = self.entries
        self._persist(entries, self.watermark)
        self.entries = entries
        retained = {entry.id for entry in entries}
        for item in previous:
            if item.id not in retained:
                self._discard(self.cache / item.id)
        self._publish()

    @Slot(result=tuple)
    def list(self) -> tuple[Card, ...]:
        return self.cards

    def _queue(self, work, *args):
        def run():
            initialized = ct.windll.ole32.CoInitializeEx(None, 0) in (0, 1)
            try:
                work(*args)
            except Exception as error:  # noqa: BLE001 - isolate each job without logging clipboard data
                logging.getLogger(__name__).error("Shelf operation failed (%s)", type(error).__name__)
                self.error.emit("Could not update the shelf")
            finally:
                if initialized:
                    ct.windll.ole32.CoUninitialize()

        if not self.closed:
            self.pool.submit(run)

    @Slot()
    def flush(self):
        with self.lock:
            try:
                self._persist(self.entries, self.watermark)
            except OSError:
                self.error.emit("Could not save the shelf")

    @Slot()
    def close(self):
        if not self.closed:
            self.closed = True
            self.pool.shutdown(wait=True)
            self._forget_clear()
            self.flush()

    def _remove(self, item_id: str):
        with self.lock:
            self._commit(tuple(e for e in self.entries if e.id != item_id))

    @Slot(str)
    def remove(self, item_id: str):
        if item_id:
            self._queue(self._remove, item_id)

    @Slot(str)
    def pin(self, item_id: str):
        self._queue(self._pin, item_id)

    def _pin(self, item_id: str):
        with self.lock:
            item = next((e for e in self.entries if e.id == item_id), None)
            if not item:
                return
            if not item.pinned and sum(e.pinned for e in self.entries) >= 3:
                self.error.emit("Unpin an item first · 3 pins maximum")
                return
            updated = replace(item, pinned=not item.pinned)
            self._commit(tuple(updated if e.id == item_id else e for e in self.entries))

    @Slot()
    def clear(self) -> None:
        self._queue(self._clear)

    def _clear(self) -> None:
        with self.lock:
            if not self.entries:
                return
            # Persist the clear immediately. Only this process can undo it.
            self._persist((), self.watermark)
            self._forget_clear()
            self._cleared, self.entries = self.entries, ()
            self._publish()
            self.cleared.emit()

    @Slot()
    def undo_clear(self) -> None:
        self._queue(self._undo_clear)

    def _undo_clear(self) -> None:
        with self.lock:
            if not self._cleared:
                return
            # New captures take priority, even over previously pinned cards.
            recent = {e.digest for e in self.entries}
            room = 10 - len(self.entries)
            pins = sum(e.pinned for e in self.entries)
            restored: list[Entry] = []
            for item in self._cleared:
                if len(restored) == room:
                    break
                if item.digest not in recent:
                    if item.pinned and pins == 3:
                        item = replace(item, pinned=False)
                    pins += item.pinned
                    restored.append(item)
            self._commit((*self.entries, *restored))
            self._forget_clear()

    @Slot()
    def expire_clear(self) -> None:
        self._queue(self._forget_clear)

    def _forget_clear(self) -> None:
        with self.lock:
            keep = {e.id for e in self.entries}
            for item in self._cleared:
                if item.id not in keep:
                    self._discard(self.cache / item.id)
            self._cleared = ()

    def import_files(self, paths):
        for path in paths:
            self._queue(self.ingest, Path(path))

    def eventFilter(self, target, event):
        # Own the native transfer here. No file paths pass through the view.
        kind = event.type()
        if kind == QEvent.Type.DragEnter:
            data = event.mimeData()
            if (event.source() is self or data.hasFormat(OWN)
                    or not event.possibleActions() & Qt.DropAction.CopyAction
                    or not (data.hasImage() or any(url.isLocalFile() for url in data.urls()))):
                event.ignore()
                return True
            self.dragging = True
            self.highlight.emit(True)
        elif not self.dragging:
            return False
        elif kind in (QEvent.Type.DragLeave, QEvent.Type.Drop):
            self.dragging = False
            self.highlight.emit(False)
            if kind == QEvent.Type.DragLeave:
                event.accept()
                return True
            self.accept_mime(event.mimeData())
            self.dropped.emit()
        elif kind != QEvent.Type.DragMove:
            return False
        event.setDropAction(Qt.DropAction.CopyAction)
        event.accept()
        return True

    def accept_mime(self, data: QMimeData, *, save_text=False):
        if data.hasFormat(OWN):
            return
        files = [url.toLocalFile() for url in data.urls() if url.isLocalFile()] if data.hasUrls() else []
        if files:
            self.import_files(files)
        elif data.hasImage():
            image = data.imageData()
            if isinstance(image, QPixmap):
                image = image.toImage()
            if isinstance(image, QImage) and not image.isNull():
                self._queue(self.ingest, image.copy())
        elif save_text and data.hasText():
            text = safe_text(data.text())
            if text:
                self._queue(self.ingest, text)

    def _text(self, item_id):
        return next((e.text for e in self.entries if e.id == item_id and e.kind == TEXT), "")

    def _path(self, item_id):
        for entry in self.entries:
            if entry.id == item_id:
                path = self._file(entry)
                if path.is_file():
                    return path
                self.remove(item_id)
        self.error.emit("File no longer available")
        return None

    def _mime(self, path):
        data = QMimeData()
        data.setUrls([QUrl.fromLocalFile(str(path))])
        data.setData(OWN, b"1")
        return data

    @Slot(str)
    def copy(self, item_id: str):
        text = self._text(item_id)
        if text:
            QApplication.clipboard().setMimeData(text_mime(text))
            return
        path = self._path(item_id)
        if path:
            data = self._mime(path)
            if path.suffix.lower() in IMAGES:
                image = QImage(str(path))
                if not image.isNull():
                    data.setImageData(image)
            QApplication.clipboard().setMimeData(data)

    @Slot(str)
    def open(self, item_id: str):
        if self._text(item_id):
            self.copy(item_id)
            return
        path = self._path(item_id)
        if path and not QDesktopServices.openUrl(QUrl.fromLocalFile(str(path))):
            self.error.emit("Could not open file")

    @Slot(str)
    def drag(self, item_id: str):
        text = self._text(item_id)
        path = None if text else self._path(item_id)
        if text or path:
            drag = QDrag(self)
            drag.setMimeData(text_mime(text) if text else self._mime(path))
            drag.exec(Qt.DropAction.CopyAction)

    def _stable(self, path):
        for _ in range(20):
            before = path.stat()
            if before.st_size > LIMIT:
                raise ValueError("File exceeds 50 MB")
            time.sleep(0.5)
            after = path.stat()
            if (before.st_size, before.st_mtime_ns) == (after.st_size, after.st_mtime_ns):
                return after
        raise ValueError("File is still changing")

    def _pixels(self, image):
        if image.isNull():
            return ""
        # DIB and PNG can encode the same snip with different metadata/alpha.
        rgb = image.convertToFormat(QImage.Format_RGB32)
        digest = hashlib.sha256(f"{rgb.width()}x{rgb.height()}:".encode())
        digest.update(rgb.constBits())
        return digest.hexdigest()

    def _duplicate(self, digest, now, pixels="", clipboard=False):
        return next((e for i, e in enumerate(self.entries)
                     if (i == 0 or now - e.created <= 5)
                     and (digest == e.digest or (pixels and pixels == e.pixels
                          and clipboard != e.clipboard))), None)

    def ingest(self, source: Path | QImage | str, screenshot=False):
        with self.lock:
            if isinstance(source, str):
                text = safe_text(source)
                if not text:
                    return
                digest = hashlib.sha256(text.encode("utf-8", "surrogatepass")).hexdigest()
                now = time.time()
                if not self._duplicate(digest, now):
                    entry = Entry(uuid4().hex, "Text", digest, "", now, True, TEXT, text)
                    self._commit((entry, *self.entries))
                return
            folder = self.cache / uuid4().hex
            try:
                clipboard = isinstance(source, QImage)
                if isinstance(source, QImage):
                    folder.mkdir()
                    path = folder / "clipboard.png"
                    if not source.save(str(path)):
                        raise ValueError("Could not encode clipboard image")
                else:
                    path = source.resolve(strict=True)
                    if path.is_relative_to(self.cache.resolve()):
                        return
                if not path.is_file() or not os.access(path, os.R_OK):
                    raise ValueError("Choose a readable file")
                stat = self._stable(path)
                with path.open("rb") as stream:
                    digest = hashlib.file_digest(stream, "sha256").hexdigest()
                image = QImage(str(path)) if path.suffix.lower() in IMAGES else QImage()
                if screenshot and image.isNull():
                    raise ValueError("Unreadable screenshot")
                pixels = self._pixels(image)
                now = time.time()
                duplicate = self._duplicate(digest, now, pixels, clipboard)
                if duplicate and not (duplicate.clipboard and not clipboard):
                    return
                name = "Clipboard.png" if clipboard else path.name
                entry = Entry(folder.name, name, digest, pixels, now, clipboard)
                dest = self._file(entry)
                dest.parent.mkdir(parents=True)
                temp = folder / "incoming.tmp"
                copied = hashlib.sha256()
                with path.open("rb") as src, temp.open("wb") as dst:
                    while chunk := src.read(1024 * 1024):
                        if dst.tell() + len(chunk) > LIMIT:
                            raise ValueError("File exceeds 50 MB")
                        copied.update(chunk)
                        dst.write(chunk)
                    dst.flush()
                    os.fsync(dst.fileno())
                if copied.hexdigest() != digest or path.stat().st_mtime_ns != stat.st_mtime_ns:
                    raise ValueError("File changed during copy")
                os.replace(temp, dest)
                if clipboard:
                    path.unlink()
                try:
                    if image.isNull():
                        image = windows.shell_thumbnail(str(dest))
                    if image and not image.isNull():
                        image.scaled(256, 256, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation).save(
                            str(folder / "preview.png")
                        )
                except Exception:
                    logging.getLogger(__name__).debug("Using fallback file tile", exc_info=True)
                remaining = tuple(e for e in self.entries if e != duplicate)
                if duplicate and duplicate.pinned:
                    entry = replace(entry, pinned=True)
                self._commit((entry, *remaining))
            except ValueError as exc:
                self.error.emit(str(exc))
            except Exception:
                logging.getLogger(__name__).exception("Shelf import failed")
                self.error.emit("Could not add file to shelf")
            finally:
                if not any(e.id == folder.name for e in self.entries):
                    self._discard(folder)

    def catch_up(self, folders):
        if not folders:
            return
        files = {}
        started = time.time_ns()
        cutoff = self.watermark or started - 86_400_000_000_000
        for folder in folders:
            try:
                for path in folder.iterdir():
                    if (path.suffix.lower() not in IMAGES or path.name.startswith((".", "~"))
                            or path.stem.lower().endswith((".tmp", ".part", ".partial"))):
                        continue
                    try:
                        stamp = path.stat().st_mtime_ns
                        if cutoff < stamp <= started and path.is_file():
                            files[path] = stamp
                    except OSError:
                        continue
            except OSError:
                continue
        ordered = sorted(files, key=lambda path: (files[path], path.name))
        if not self.watermark:
            ordered = ordered[-10:]
        for path in ordered:
            self.ingest(path, screenshot=True)
        with self.lock:
            if files or not self.watermark:
                self.watermark = max(files.values(), default=started)
                self.flush()

    def scan(self, folders):
        self._queue(self.catch_up, folders)
