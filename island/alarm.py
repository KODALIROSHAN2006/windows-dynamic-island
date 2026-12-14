from __future__ import annotations

import ctypes as ct
import io
import os
import wave
import winreg
import winsound

import numpy as np


class Alarm:
    def __init__(self) -> None:
        self.buffer: ct.Array[ct.c_char] | None = None
        self.wave = b""
        try:
            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"AppEvents\Schemes\Apps\.Default\SystemExclamation\.Current",
            ) as key:
                filename = os.path.expandvars(winreg.QueryValue(key, None))
            with wave.open(filename, "rb") as w:
                rate = w.getframerate()
                count = w.getnchannels()
                if w.getsampwidth() != 2:
                    return
                pcm = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").reshape(
                    -1, count
                )
            # A quiet lead-in to the first chime, followed by full-volume repeats.
            start = pcm.copy()
            samples = min(len(start), round(rate * 0.3))
            start[:samples] = (
                start[:samples] * np.linspace(0, 1, samples)[:, None]
            ).astype("<i2")
            data = io.BytesIO()
            with wave.open(data, "wb") as out:
                out.setparams((count, 2, rate, 0, "NONE", ""))
                out.writeframes(start.tobytes() + pcm.tobytes() * 2)
            self.wave = data.getvalue()
        except (OSError, wave.Error, EOFError):
            pass

    def play(self) -> bool:
        self.stop()
        if self.wave:
            self.buffer = ct.create_string_buffer(self.wave)
            flags = winsound.SND_MEMORY | winsound.SND_LOOP | winsound.SND_ASYNC
            return bool(ct.windll.winmm.PlaySoundW(self.buffer, None, flags))
        try:
            winsound.PlaySound(
                "SystemExclamation",
                winsound.SND_ALIAS | winsound.SND_LOOP | winsound.SND_ASYNC,
            )
            return True
        except RuntimeError:
            return False

    def stop(self) -> None:
        ct.windll.winmm.PlaySoundW(None, None, 0)
        self.buffer = None
