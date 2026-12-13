"""Small Windows adapters. Calls that may wait run on worker threads."""

import ctypes as ct
import subprocess
import sys
import threading
import time
import winreg
from ctypes import wintypes as wt
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path

import psutil
from pycaw.pycaw import AudioUtilities

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_NAME = "DynamicIslandPython"


def startup_enabled():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            return bool(winreg.QueryValueEx(key, RUN_NAME)[0])
    except OSError:
        return False


def set_startup(enabled):
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
        if enabled:
            args = (
                [sys.executable]
                if getattr(sys, "frozen", False)
                else [
                    str(Path(sys.executable).with_name("pythonw.exe")),
                    str(Path(__file__).resolve().parents[1] / "main.py"),
                ]
            )
            winreg.SetValueEx(
                key, RUN_NAME, 0, winreg.REG_SZ, subprocess.list2cmdline(args)
            )
        elif startup_enabled():
            winreg.DeleteValue(key, RUN_NAME)


def status():
    from winrt.windows.networking.connectivity import NetworkInformation

    profile = NetworkInformation.get_internet_connection_profile()
    network = (
        (
            "Wi-Fi"
            if profile.is_wlan_connection_profile
            else "Mobile"
            if profile.is_wwan_connection_profile
            else "Ethernet",
            profile.profile_name,
        )
        if profile
        else ("Offline", "")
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
    return {
        "network": network,
        "vpn": tunnels,
        "charge": (battery.power_plugged, int(battery.percent)) if battery else None,
    }


def audio_state(source="", change=None):
    device = AudioUtilities.GetSpeakers()
    endpoint = device.EndpointVolume
    session_volume = None
    if source:
        for session in AudioUtilities.GetAllSessions():
            try:
                if source_owns_process(source, session.Process):
                    session_volume = session.SimpleAudioVolume
                    break
            except (psutil.Error, OSError):
                continue

    if change is not None:
        control = session_volume if source else endpoint
        if control is None:
            raise OSError("Player audio session unavailable")
        action, value = change
        if action == "mute":
            control.SetMute(int(not control.GetMute()), None)
        else:
            if action == "step":
                current = control.GetMasterVolume() if source else control.GetMasterVolumeLevelScalar()
                value += round(current * 100)
            level = max(0, min(100, value)) / 100
            if source:
                control.SetMasterVolume(level, None)
            else:
                control.SetMasterVolumeLevelScalar(level, None)
            if level > 0:
                control.SetMute(0, None)

    state = {
        "volume": round(endpoint.GetMasterVolumeLevelScalar() * 100),
        "muted": bool(endpoint.GetMute()),
        "device": device.FriendlyName,
        "form_factor": device.properties.get("{1DA5D803-D492-4EDD-8C23-E0C0FFEE7F0E} 0"),
    }
    if session_volume is not None:
        state["player"] = {
            "source": source,
            "volume": round(session_volume.GetMasterVolume() * 100),
            "muted": bool(session_volume.GetMute()),
        }
    return state


@lru_cache(maxsize=32)
def source_target(source):
    from comtypes.client import CreateObject

    try:
        apps = CreateObject("Shell.Application", dynamic=True).NameSpace(
            "shell:AppsFolder"
        )
        entry = apps.ParseName(source)
        return str(entry.ExtendedProperty("System.Link.TargetParsingPath") or "")
    except (OSError, AttributeError):
        return ""


def source_owns_process(source, proc):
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


def connected_bluetooth() -> set[str]:
    """Read connected classic Bluetooth devices without initiating an inquiry."""
    class Search(ct.Structure):
        _fields_ = [("size", wt.DWORD), ("authenticated", wt.BOOL), ("remembered", wt.BOOL),
                    ("unknown", wt.BOOL), ("connected", wt.BOOL), ("inquiry", wt.BOOL),
                    ("timeout", wt.BYTE), ("radio", wt.HANDLE)]

    class Info(ct.Structure):
        _fields_ = [("size", wt.DWORD), ("address", ct.c_uint64), ("device_class", wt.DWORD),
                    ("connected", wt.BOOL), ("remembered", wt.BOOL), ("authenticated", wt.BOOL),
                    ("times", wt.WORD * 16), ("name", wt.WCHAR * 248)]

    api = ct.windll["bthprops.cpl"]
    api.BluetoothFindFirstDevice.restype = wt.HANDLE
    query, device = Search(ct.sizeof(Search), 0, 0, 0, 1), Info(ct.sizeof(Info))
    handle = api.BluetoothFindFirstDevice(ct.byref(query), ct.byref(device))
    names: set[str] = set()
    if handle:
        try:
            while True:
                if device.connected and device.name:
                    names.add(device.name)
                if not api.BluetoothFindNextDevice(wt.HANDLE(handle), ct.byref(device)):
                    break
        finally:
            api.BluetoothFindDeviceClose(wt.HANDLE(handle))
    return names


async def headset(output: str):
    from winrt.system import unbox_guid, unbox_uint8
    from winrt.windows.devices.enumeration import (
        DeviceInformation,
        DeviceInformationKind,
    )

    prop = "{104EA319-6EE2-4701-BD47-8DDBF425BBE5} 2"
    container = "System.Devices.ContainerId"
    nodes = await DeviceInformation.find_all_async_with_kind_aqs_filter_and_additional_properties(
        "System.Devices.Present:=System.StructuredQueryType.Boolean#True",
        [prop, container],
        DeviceInformationKind.DEVICE,
    )
    # The playback endpoint and the hands-free battery service are sibling nodes.
    def device_id(node):
        raw = node.properties.get(container)
        if raw is not None:
            try:
                return unbox_guid(raw)
            except (TypeError, OSError):
                return None

    output_ids = {
        device_id(node) for node in nodes if node.name.casefold() == output.casefold()
    } - {None}
    for node in nodes:
        raw = node.properties.get(prop)
        if raw is None or not node.name:
            continue
        name = node.name.removesuffix(" Hands-Free AG")
        if output_ids:
            if device_id(node) not in output_ids:
                continue
        elif not name or name.casefold() not in output.casefold():
            continue
        try:
            value = raw if isinstance(raw, int) else unbox_uint8(raw)
        except (TypeError, OSError):
            continue
        if isinstance(value, int) and 0 <= value <= 100:
            return name, value


class Media:
    def __init__(self):
        self.selected = ""
        self.last_active = ""
        self.art_key = None
        self.art = b""
        self.changed = threading.Event()
        self._lock = threading.Lock()
        self._closed = False
        self._source = ""
        self._subscriptions = []

    def _watch(self, session=None) -> None:
        # WinRT callbacks only signal the existing Qt poll loop, never touch widgets.
        with self._lock:
            source = session.source_app_user_model_id if session else ""
            if source == self._source and not self._closed:
                return
            for remove, token in self._subscriptions:
                try:
                    remove(token)
                except (OSError, RuntimeError):
                    pass
            self._subscriptions.clear()
            self._source = source
            if not session or self._closed:
                return
            changed = self.changed
            for name in ("timeline_properties", "playback_info", "media_properties"):
                try:
                    remove = getattr(session, f"remove_{name}_changed")
                    token = getattr(session, f"add_{name}_changed")(lambda *_: changed.set())
                    self._subscriptions.append((remove, token))
                except (AttributeError, OSError, RuntimeError):
                    pass  # Polling still works for players without events.

    def close(self) -> None:
        self._closed = True
        self._watch()

    async def run(self, command="read", arg=None):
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
            self._watch()
            self.art_key = None
            return {}
        idx = ids.index(self.selected) if self.selected in ids else 0
        if command == "cycle":
            idx = (idx + arg) % len(ids)
        session = sessions[idx]
        self.selected = ids[idx]
        if command in ("pause", "play") and arg and arg not in ids:
            return {}
        if command in ("pause", "play") and arg:
            session = sessions[ids.index(arg)]
            self.selected = arg
        self._watch(session)
        if command in ("next", "previous", "toggle", "pause", "play"):
            method = {
                "next": "try_skip_next_async",
                "previous": "try_skip_previous_async",
                "toggle": "try_toggle_play_pause_async",
                "pause": "try_pause_async",
                "play": "try_play_async",
            }[command]
            if not await getattr(session, method)():
                raise RuntimeError("Control unavailable")
        elif command == "seek" and not await session.try_change_playback_position_async(int(arg * 10_000_000)):
            raise RuntimeError("Seeking unavailable")
        props = await session.try_get_media_properties_async()
        info = session.get_playback_info()
        playing = info.playback_status == 4
        rate = info.playback_rate
        rate = 1. if rate is None else float(rate)
        timeline = session.get_timeline_properties()
        sampled = time.monotonic()
        stamp = timeline.last_updated_time
        pos = timeline.position.total_seconds()
        end = timeline.end_time.total_seconds()
        if command == "seek":
            pos = arg
        elif playing and end > 0 and stamp.year > 1970:
            age = (datetime.now(UTC) - stamp).total_seconds()
            pos = min(end, pos + max(0., age) * rate)
        key = (self.selected, props.title, props.artist, props.album_title)
        if key != self.art_key:
            self.art = b""
            if props.thumbnail:
                try:
                    stream = await props.thumbnail.open_read_async()
                    with DataReader(stream) as reader:
                        size = await reader.load_async(min(stream.size, 4_000_000))
                        buf = bytearray(size)
                        reader.read_bytes(buf)
                        self.art = bytes(buf)
                except (OSError, RuntimeError):
                    # A disappearing thumbnail must not interrupt timeline reports.
                    pass
            self.art_key = key
        return {
            "title": props.title,
            "artist": props.artist,
            "playing": playing,
            "source": self.selected,
            "length": end,
            "position": pos,
            "at": sampled,
            "stamp": stamp.timestamp() if stamp.year > 1970 else sampled,
            "rate": rate,
            "buffering": info.playback_status == 2,
            "art": self.art,
        }


def open_source(source, title=""):
    if not source:
        return
    user = ct.windll.user32
    found = None

    @ct.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def visit(hwnd, _):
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

    user.EnumWindows(visit, 0)
    if found is None:
        subprocess.Popen(["explorer.exe", "shell:AppsFolder\\" + source])
    else:
        if user.IsIconic(found):
            user.ShowWindow(found, 9)
        user.SetForegroundWindow(found)


def spectrum(stop, emit, latency=None):
    """Read only the default output loopback stream and discard each block after FFT."""
    import numpy as np
    import pyaudiowpatch as pa

    with pa.PyAudio() as audio:
        device = audio.get_default_wasapi_loopback()
        if latency:
            # Share the existing WASAPI context. Opening another PortAudio
            # context during endpoint changes can race native initialization.
            try:
                host = audio.get_host_api_info_by_type(pa.paWASAPI)
                output = audio.get_device_info_by_index(host["defaultOutputDevice"])
                estimate = float(output.get("defaultHighOutputLatency") or 0)
                if 0 < estimate < 1:
                    latency(estimate)
            except (KeyError, ValueError, TypeError, OSError, RuntimeError):
                pass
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


def disable_frame(hwnd):
    dwm = ct.windll.dwmapi.DwmSetWindowAttribute
    for attribute, value in ((2, 1), (34, 0xFFFFFFFE)):
        # Disable non-client rendering/shadow, then request DWMWA_COLOR_NONE.
        setting = wt.DWORD(value)
        dwm(wt.HWND(hwnd), attribute, ct.byref(setting), ct.sizeof(setting))


def mouse_down() -> bool:
    return any(ct.windll.user32.GetAsyncKeyState(button) & 0x8000 for button in (1, 2, 4))


def animations_enabled():
    enabled = wt.BOOL(True)
    ct.windll.user32.SystemParametersInfoW(0x1042, 0, ct.byref(enabled), 0)
    return bool(enabled.value)


def shell_thumbnail(path):
    from comtypes import COMMETHOD, GUID, HRESULT, IUnknown
    from PySide6.QtGui import QImage

    class ImageFactory(IUnknown):
        _iid_ = GUID("{BCC18B79-BA16-442F-80C4-8A59C30C463B}")
        _methods_ = [  # noqa: RUF012 - comtypes consumes the class-level vtable
            COMMETHOD(
                [],
                HRESULT,
                "GetImage",
                (["in"], wt.SIZE, "size"),
                (["in"], wt.DWORD, "flags"),
                (["out"], ct.POINTER(wt.HBITMAP), "bitmap"),
            )
        ]

    factory = ct.POINTER(ImageFactory)()
    hr = ct.windll.shell32.SHCreateItemFromParsingName(
        ct.c_wchar_p(path), None, ct.byref(ImageFactory._iid_), ct.byref(factory)
    )
    if hr:
        return None
    bitmap = factory.GetImage(wt.SIZE(256, 256), 0)
    try:
        image = QImage.fromHBITMAP(bitmap)
        return image.copy()
    finally:
        ct.windll.gdi32.DeleteObject(wt.HBITMAP(bitmap))
