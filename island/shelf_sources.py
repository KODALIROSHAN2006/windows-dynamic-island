"""Windows sources for ShelfService. Clipboard access stays on the GUI thread."""

import ctypes as ct
import os
import winreg
from pathlib import Path
from uuid import UUID

from PySide6.QtCore import QFileSystemWatcher, QObject, QTimer
from PySide6.QtWidgets import QApplication

from .shelf import OWN, ShelfService

EXCLUDE = "ExcludeClipboardContentFromMonitorProcessing"
HISTORY = "CanIncludeInClipboardHistory"
SCREENSHOTS = "B7BEDE81-DF94-4682-A7D8-57A52620B86F"
PICTURES = "33E28130-4E1E-4676-835A-98395C3BC3BB"


def known_folder(guid):
    result = ct.c_wchar_p()
    if ct.windll.shell32.SHGetKnownFolderPath(UUID(guid).bytes_le, 0x4000, None, ct.byref(result)) == 0:
        try:
            return Path(result.value)
        finally:
            ct.windll.ole32.CoTaskMemFree(result)
    return None


def screenshot_folders():
    folders = set()
    screenshots = known_folder(SCREENSHOTS)
    if screenshots:
        folders.add(screenshots)
    pictures = known_folder(PICTURES)
    if pictures:
        folders.add(pictures / "Screenshots")
    for variable in ("OneDrive", "OneDriveConsumer", "OneDriveCommercial"):
        if os.environ.get(variable):
            folders.add(Path(os.environ[variable]) / "Pictures" / "Screenshots")
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as key:
            value, _ = winreg.QueryValueEx(key, "{" + SCREENSHOTS + "}")
            folders.add(Path(os.path.expandvars(value)))
    except OSError:
        pass
    return {p.resolve() for p in folders if p.is_dir()}


def private_clipboard():
    user = ct.windll.user32
    if user.IsClipboardFormatAvailable(user.RegisterClipboardFormatW(EXCLUDE)):
        return True
    fmt = user.RegisterClipboardFormatW(HISTORY)
    if not user.IsClipboardFormatAvailable(fmt):
        return False
    if not user.OpenClipboard(None):
        return True
    try:
        kernel = ct.windll.kernel32
        user.GetClipboardData.restype = ct.c_void_p
        handle = ct.c_void_p(user.GetClipboardData(fmt))
        if not handle or kernel.GlobalSize(handle) < 4:
            return True
        kernel.GlobalLock.restype = ct.c_void_p
        address = kernel.GlobalLock(handle)
        if not address:
            return True
        try:
            return ct.c_uint32.from_address(address).value != 1
        finally:
            kernel.GlobalUnlock(handle)
    finally:
        user.CloseClipboard()


def allowed(data, save_text=True):
    # Also honor flags exposed through Qt's Windows MIME bridge.
    for fmt in data.formats():
        if fmt == OWN or EXCLUDE.lower() in fmt.lower():
            return False
        if HISTORY.lower() in fmt.lower() and bytes(data.data(fmt)) != b"\x01\x00\x00\x00":
            return False
    return data.hasImage() or data.hasUrls() or (save_text and data.hasText())


class ShelfSources(QObject):
    def __init__(self, service: ShelfService, save_text=True):
        super().__init__(service)
        self.service = service
        self.save_text = save_text
        self.watcher = QFileSystemWatcher(self)
        self.debounce = QTimer(self, singleShot=True, interval=350)
        self.debounce.timeout.connect(self.scan)
        self.watcher.directoryChanged.connect(lambda _: self.debounce.start())
        self.refresh = QTimer(self, interval=60000)
        self.refresh.timeout.connect(self.scan)
        self.refresh.start()
        self.hwnd = 0
        self.sequence = ct.windll.user32.GetClipboardSequenceNumber()
        self.clipboard = QTimer(self, interval=800)
        self.clipboard.timeout.connect(self.capture)
        self.clipboard.start()
        self.scan()

    def register(self, hwnd):
        if self.hwnd != hwnd:
            if self.hwnd:
                ct.windll.wtsapi32.WTSUnRegisterSessionNotification(ct.c_void_p(self.hwnd))
            self.hwnd = hwnd
            if hwnd:
                ct.windll.wtsapi32.WTSRegisterSessionNotification(ct.c_void_p(hwnd), 0)

    def capture(self):
        user = ct.windll.user32
        sequence = user.GetClipboardSequenceNumber()
        if sequence == self.sequence:
            return
        self.sequence = sequence
        clipboard = QApplication.clipboard()
        if clipboard.ownsClipboard() or private_clipboard():
            return
        data = clipboard.mimeData()
        if data and allowed(data, self.save_text) and sequence == user.GetClipboardSequenceNumber():
            self.service.accept_mime(data, save_text=self.save_text)

    def scan(self):
        folders = screenshot_folders()
        watched = set(self.watcher.directories())
        for folder in folders:
            if str(folder) not in watched:
                self.watcher.addPath(str(folder))
        self.service.scan(folders)

    def restart(self):
        if self.watcher.directories():
            self.watcher.removePaths(self.watcher.directories())
        self.clipboard.start()
        self.refresh.start()
        self.scan()

    def stop(self):
        self.register(0)
        self.clipboard.stop()
        self.debounce.stop()
        self.refresh.stop()
        if self.watcher.directories():
            self.watcher.removePaths(self.watcher.directories())
