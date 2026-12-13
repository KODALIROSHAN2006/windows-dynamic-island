"""Preload the current Windows SystemExclamation and loop only the unfaded PCM."""

import ctypes as ct
import logging
import os
import threading
import wave
import winreg
from array import array
from ctypes.wintypes import DWORD, WORD


class Format(ct.Structure):
    _pack_ = 1
    _fields_ = [("tag", WORD), ("channels", WORD), ("rate", DWORD), ("bps", DWORD),
                ("align", WORD), ("bits", WORD), ("extra", WORD)]


class Header(ct.Structure):
    _fields_ = [("data", ct.c_void_p), ("length", DWORD), ("recorded", DWORD),
                ("user", ct.c_size_t), ("flags", DWORD), ("loops", DWORD),
                ("next", ct.c_void_p), ("reserved", ct.c_size_t)]


def fade_in(pcm: bytes, rate: int, channels: int) -> bytes:
    samples = array("h", pcm)
    frames = min(len(samples) // channels, round(.3 * rate))
    for i in range(frames * channels):
        samples[i] = round(samples[i] * (i // channels) / max(1, frames - 1))
    return samples.tobytes()


class Alarm:
    def __init__(self) -> None:
        self.handle = ct.c_void_p()
        self.pending: object | None = None
        self.lock = threading.Lock()
        self.request: bool | None = None
        self.ready = ct.c_void_p()
        self.headers: list[Header] = []
        self.buffers: list[ct.Array] = []
        self.audio = ct.windll.winmm
        try:
            path = winreg.QueryValue(winreg.HKEY_CURRENT_USER,
                                     r"AppEvents\Schemes\Apps\.Default\SystemExclamation\.Current")
            if not path:
                return  # Respect the Windows No Sounds scheme.
            with wave.open(os.path.expandvars(path), "rb") as src:
                channels, width, rate, count, _, _ = src.getparams()
                if width != 2 or not count or count > rate * 60:
                    return
                pcm = src.readframes(count)
            align = channels * width
            self.fmt = Format(1, channels, rate, rate * align, align, width * 8, 0)
            for data in (fade_in(pcm, rate, channels), pcm):
                self.buffers.append(ct.create_string_buffer(data, len(data)))
        except (OSError, EOFError, wave.Error, ValueError):
            logging.getLogger(__name__).exception("Unable to preload the Windows timer sound")

    def open_device(self) -> ct.c_void_p:
        handle = ct.c_void_p()
        if self.audio.waveOutOpen(ct.byref(handle), -1, ct.byref(self.fmt), 0, 0, 0):
            logging.getLogger(__name__).warning("Timer audio output unavailable")
        return handle

    def prepare(self) -> None:
        if not self.buffers or self.pending or self.ready.value:
            return
        token = self.pending = object()

        def warm():
            handle = self.open_device()
            with self.lock:
                if self.pending is token:
                    self.ready = handle
                    return
            if handle.value:
                self.audio.waveOutClose(handle)

        threading.Thread(target=warm, name="Timer audio warmup", daemon=True).start()

    def cancel_prepare(self) -> None:
        with self.lock:
            self.pending = None
        if self.ready.value:
            self.audio.waveOutClose(self.ready)
            self.ready = ct.c_void_p()

    def play(self, loop: bool) -> None:
        if not self.buffers:
            return
        self.request = loop
        self.prepare()
        self.collect()

    def _submit(self, loop: bool) -> None:
        with self.lock:
            self.pending = None
            handle, self.ready = self.ready, ct.c_void_p()
        self.stop()
        self.handle = handle
        for index, data in enumerate(self.buffers[:2 if loop else 1]):
            header = Header(ct.addressof(data), len(data))
            if index:
                header.flags = 4 | 8  # WHDR_BEGINLOOP | WHDR_ENDLOOP
                header.loops = 0xFFFFFFFF
            args = self.handle, ct.byref(header), ct.sizeof(header)
            if self.audio.waveOutPrepareHeader(*args):
                self.stop()
                return
            self.headers.append(header)
            if self.audio.waveOutWrite(*args):
                self.stop()
                return

    def collect(self) -> None:
        # Use the existing frame loop. Cold devices can take hundreds of ms on wake.
        if self.request is not None and self.ready.value:
            self._submit(self.request)
        if self.headers and self.headers[-1].flags & 1:  # WHDR_DONE
            self.stop()

    def stop(self) -> None:
        self.request = None
        self.cancel_prepare()
        if self.handle.value:
            self.audio.waveOutReset(self.handle)
            for header in self.headers:
                self.audio.waveOutUnprepareHeader(self.handle, ct.byref(header), ct.sizeof(header))
            self.audio.waveOutClose(self.handle)
            self.headers.clear()
            self.handle = ct.c_void_p()
