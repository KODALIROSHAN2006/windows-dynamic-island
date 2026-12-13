import ctypes
import logging
import sys
import threading
from concurrent.futures import ThreadPoolExecutor

from PySide6.QtCore import QObject, Signal


class Workers(QObject):
    done = Signal(object, object, object)
    levels = Signal(object)
    latency = Signal(str, float)
    progress = Signal(int)

    def __init__(self):
        super().__init__()
        self.closing = False
        self.audio = ThreadPoolExecutor(max_workers=1, thread_name_prefix="CoreAudio")

    def submit(self, func, on_done, *, audio=False):
        def run():
            result = error = None
            initialized = (
                ctypes.windll.ole32.CoInitializeEx(None, 2 if audio else 0) in (0, 1)
                if sys.platform == "win32"
                else False
            )
            try:
                result = func()
            except Exception as exc:
                error = exc
                logging.getLogger(__name__).debug("Background operation failed", exc_info=True)
            finally:
                if initialized:
                    ctypes.windll.ole32.CoUninitialize()
            if not self.closing:
                try:
                    self.done.emit(on_done, result, error)
                except RuntimeError:
                    pass

        if audio:
            self.audio.submit(run)
        else:
            threading.Thread(target=run, daemon=True).start()
