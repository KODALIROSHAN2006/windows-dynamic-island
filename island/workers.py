import ctypes
import logging
import sys
import threading
from PySide6.QtCore import QObject, Signal


class Workers(QObject):
    done = Signal(object, object, object)
    levels = Signal(object)
    progress = Signal(int)

    def __init__(self):
        super().__init__()
        self.closing = False

    def submit(self, func, on_done):
        def run():
            result = error = None
            initialized = (
                ctypes.windll.ole32.CoInitializeEx(None, 0) in (0, 1)
                if sys.platform == "win32"
                else False
            )
            try:
                result = func()
            except Exception as exc:
                error = exc
                logging.debug("Background operation failed", exc_info=True)
            finally:
                if initialized:
                    ctypes.windll.ole32.CoUninitialize()
            if not self.closing:
                try:
                    self.done.emit(on_done, result, error)
                except RuntimeError:
                    pass

        threading.Thread(target=run, daemon=True).start()
