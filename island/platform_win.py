"""Small Windows adapters. Calls that may wait run on worker threads."""

import ctypes as ct
import subprocess
import time
from collections.abc import Callable
from ctypes import wintypes as wt
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path
from threading import Event
from typing import Any

import psutil

from .strings import LABELS as S


def status() -> dict[str, Any]:
    from winrt.windows.networking.connectivity import NetworkInformation

    profile = NetworkInformation.get_internet_connection_profile()
    network = (
        (
            S["WiFi"]
            if profile.is_wlan_connection_profile
            else S["Mobile"]
            if profile.is_wwan_connection_profile
            else S["Ethernet"],
            profile.profile_name,
        )
        if profile
        else (S["Offline"], "")
    )
    tunnels = tuple(
        name
        for name, info in psutil.net_if_stats().items()
        if info.isup
        and any(
            word in name.casefold()
            for word in ("vpn", "wireguard", "openvpn", "tap-", "wintun")
        )
    )
    battery = psutil.sensors_battery()
    return dict(
        network=network,
        vpn=tunnels,
        charge=(battery.power_plugged, round(battery.percent)) if battery else None,
    )


@lru_cache(maxsize=32)
def source_target(source: str) -> str:
    from comtypes.client import CreateObject

    try:
        apps = CreateObject("Shell.Application", dynamic=True).NameSpace(
            "shell:AppsFolder"
        )
        entry = apps.ParseName(source)
        return str(entry.ExtendedProperty("System.Link.TargetParsingPath") or "")
    except (OSError, AttributeError):
        return ""


def source_owns_process(source: str, proc: Any) -> bool:
    if not source or proc is None:
        return False
    try:
        executable = proc.exe().casefold()
        if (
            Path(executable).name == source.casefold()
            or executable == source.casefold()
        ):
            return True
        target = source_target(source)
        if target and target.casefold() == executable:
            return True
        kernel = ct.windll.kernel32
        kernel.OpenProcess.restype = wt.HANDLE
        handle = kernel.OpenProcess(0x1000, False, proc.pid)
        if handle:
            try:
                app_id = ct.create_unicode_buffer(1024)
                size = wt.UINT(len(app_id))
                status = kernel.GetApplicationUserModelId(
                    wt.HANDLE(handle), ct.byref(size), app_id
                )
                return status == 0 and app_id.value.casefold() == source.casefold()
            finally:
                kernel.CloseHandle(wt.HANDLE(handle))
    except (psutil.Error, OSError):
        pass
    return False


class Media:
    def __init__(self) -> None:
        self.selected = ""
        self.last_active = ""
        self.art_key: tuple[str, ...] | None = None
        self.art = b""

    async def run(self, command: str = "read", arg: float = 0) -> dict[str, Any]:
        from winrt.windows.media.control import (
            GlobalSystemMediaTransportControlsSessionManager as Manager,
        )
        from winrt.windows.storage.streams import DataReader

        manager = await Manager.request_async()
        sessions = list(manager.get_sessions())
        ids = [s.source_app_user_model_id for s in sessions]
        current = manager.get_current_session()
        active = current.source_app_user_model_id if current else ""
        if active != self.last_active or self.selected not in ids:
            self.selected = active
        self.last_active = active
        if not ids:
            self.art_key = None
            return {}
        idx = ids.index(self.selected) if self.selected in ids else 0
        if command == "cycle":
            idx = (idx + int(arg)) % len(ids)
        session = sessions[idx]
        self.selected = ids[idx]
        if command in ("next", "previous", "toggle", "pause", "play"):
            method = {
                "pause": "try_pause_async",
                "play": "try_play_async",
                "next": "try_skip_next_async",
                "previous": "try_skip_previous_async",
                "toggle": "try_toggle_play_pause_async",
            }[command]
            if not await getattr(session, method)():
                raise RuntimeError("Control unavailable")
        elif command == "seek":
            if not await session.try_change_playback_position_async(
                int(arg * 10_000_000)
            ):
                raise RuntimeError("Seeking unavailable")
        props = await session.try_get_media_properties_async()
        if props is None:
            return {}
        info = session.get_playback_info()
        playing = info.playback_status == 4
        rate = float(info.playback_rate if info.playback_rate is not None else 1.0)
        t = session.get_timeline_properties()
        pos = t.position.total_seconds()
        end = t.end_time.total_seconds()
        if playing and end > 0:
            pos = min(
                end,
                pos
                + rate
                * max(
                    0,
                    (datetime.now(UTC) - t.last_updated_time).total_seconds(),
                ),
            )
        key = (self.selected, props.title, props.artist, props.album_title)
        if key != self.art_key:
            self.art = b""
            if props.thumbnail:
                stream = await props.thumbnail.open_read_async()
                size = min(stream.size, 4_000_000)
                reader = DataReader(stream)
                await reader.load_async(size)
                buf = bytearray(size)
                reader.read_bytes(buf)
                self.art = bytes(buf)
            self.art_key = key
        return dict(
            title=props.title,
            artist=props.artist,
            playing=playing,
            rate=rate,
            source=self.selected,
            length=end,
            position=pos,
            at=time.monotonic(),
            art=self.art,
        )


def open_source(source: str, title: str = "") -> None:
    if not source:
        return
    user = ct.windll.user32
    found = None

    def visit(hwnd: Any, _: Any) -> bool:
        nonlocal found
        hwnd = wt.HWND(hwnd)
        if (
            user.IsWindowVisible(hwnd)
            and not user.GetWindow(hwnd, 4)
            and not user.GetWindowLongW(hwnd, -20) & 0x80
            and user.GetWindowTextLengthW(hwnd)
        ):
            pid = wt.DWORD()
            user.GetWindowThreadProcessId(hwnd, ct.byref(pid))
            try:
                matches = source_owns_process(source, psutil.Process(pid.value))
            except psutil.Error:
                matches = False
            if matches:
                caption = ct.create_unicode_buffer(user.GetWindowTextLengthW(hwnd) + 1)
                user.GetWindowTextW(hwnd, caption, len(caption))
                if title and title.casefold() in caption.value.casefold():
                    found = hwnd
                    return False
                if found is None:
                    found = hwnd
        return True

    user.EnumWindows(ct.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)(visit), 0)
    if found is None:
        subprocess.Popen(["explorer.exe", "shell:AppsFolder\\" + source])
    else:
        if user.IsIconic(found):
            user.ShowWindow(found, 9)
        user.SetForegroundWindow(found)


def spectrum(stop: Event, emit: Callable[[list[float]], None]) -> None:
    """Read only the default output loopback stream and discard each block after FFT."""
    import numpy as np
    import pyaudiowpatch as pa

    with pa.PyAudio() as audio:
        device = audio.get_default_wasapi_loopback()
        rate = int(device["defaultSampleRate"])
        channels = device["maxInputChannels"]
        with audio.open(
            format=pa.paInt16,
            channels=channels,
            rate=rate,
            input=True,
            input_device_index=device["index"],
            frames_per_buffer=2048,
        ) as stream:
            freqs = np.fft.rfftfreq(2048, 1 / rate)
            bands = [
                np.where((freqs >= a) & (freqs < b))[0]
                for a, b in zip(
                    [40, 180, 480, 1300, 4500], [180, 480, 1300, 4500, 15000]
                )
            ]
            while not stop.is_set():
                if stream.get_read_available() < 2048:
                    stop.wait(0.015)
                    continue
                block = np.frombuffer(
                    stream.read(2048, exception_on_overflow=False), dtype=np.int16
                )
                mono = block.reshape(-1, channels).mean(axis=1) / 32768
                bins = np.abs(np.fft.rfft(mono * np.hanning(len(mono)))) / 512
                emit([min(1.0, float(np.sqrt(bins[b].max(initial=0)))) for b in bands])


def disable_frame(hwnd: int) -> None:
    dwm = ct.windll.dwmapi.DwmSetWindowAttribute
    for attribute, value in ((2, 1), (34, 0xFFFFFFFE)):
        # Disable non-client rendering/shadow, then request DWMWA_COLOR_NONE.
        setting = wt.DWORD(value)
        dwm(wt.HWND(hwnd), attribute, ct.byref(setting), ct.sizeof(setting))


def shell_thumbnail(path: str) -> Any:
    from comtypes import COMMETHOD, GUID, HRESULT, IUnknown
    from PySide6.QtGui import QImage

    class ImageFactory(IUnknown):
        _iid_ = GUID("{BCC18B79-BA16-442F-80C4-8A59C30C463B}")  # type: ignore[no-untyped-call]
        _methods_ = [
            COMMETHOD(
                [],
                HRESULT,
                "GetImage",
                (["in"], wt.SIZE, "size"),
                (["in"], wt.DWORD, "flags"),
                (["out"], ct.POINTER(wt.HBITMAP), "bitmap"),
            )
        ]

    factory: Any = ct.POINTER(ImageFactory)()
    hr = ct.windll.shell32.SHCreateItemFromParsingName(
        ct.c_wchar_p(path), None, ct.byref(ImageFactory._iid_), ct.byref(factory)
    )
    if hr:
        return None
    bitmap = factory.GetImage(wt.SIZE(112, 112), 0)
    try:
        image = QImage.fromHBITMAP(bitmap)
        return image.copy()
    finally:
        ct.windll.gdi32.DeleteObject(wt.HBITMAP(bitmap))
