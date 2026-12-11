"""Small Windows adapters. Calls that may wait run on worker threads."""

import ctypes as ct
from ctypes import wintypes as wt
from datetime import datetime, timezone
from functools import lru_cache
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import time
import winreg

import psutil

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


def fullscreen(own):
    user = ct.windll.user32
    user.GetForegroundWindow.restype = wt.HWND
    hwnd = user.GetForegroundWindow()
    if not hwnd or hwnd == own:
        return False
    cls = ct.create_unicode_buffer(64)
    user.GetClassNameW(wt.HWND(hwnd), cls, 64)
    if cls.value in {"Progman", "WorkerW", "Shell_TrayWnd"}:
        return False
    rect = wt.RECT()
    user.GetWindowRect(wt.HWND(hwnd), ct.byref(rect))

    class Monitor(ct.Structure):
        _fields_ = [
            ("size", wt.DWORD),
            ("screen", wt.RECT),
            ("work", wt.RECT),
            ("flags", wt.DWORD),
        ]

    monitor = Monitor()
    monitor.size = ct.sizeof(Monitor)
    user.MonitorFromWindow.restype = wt.HANDLE
    handle = user.MonitorFromWindow(wt.HWND(hwnd), 2)
    if not user.GetMonitorInfoW(wt.HANDLE(handle), ct.byref(monitor)):
        return False
    s = monitor.screen
    return (
        rect.left <= s.left
        and rect.top <= s.top
        and rect.right >= s.right
        and rect.bottom >= s.bottom
    )


def quiet_hours():
    state = ct.c_ulonglong(0x0D83063EA3BF1C75)
    value, stamp, size = ct.c_uint(), ct.c_uint(), ct.c_uint(4)
    result = ct.windll.ntdll.NtQueryWnfStateData(
        ct.byref(state), None, None, ct.byref(stamp), ct.byref(value), ct.byref(size)
    )
    return bool(value.value) if result == 0 and size.value == 4 else None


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
    return dict(
        network=network,
        vpn=tunnels,
        focus=quiet_hours(),
        charge=(battery.power_plugged, round(battery.percent)) if battery else None,
    )


def audio_state():
    from pycaw.pycaw import AudioUtilities

    device = AudioUtilities.GetSpeakers()
    volume = device.EndpointVolume
    return dict(
        volume=round(volume.GetMasterVolumeLevelScalar() * 100),
        muted=bool(volume.GetMute()),
        device=device.FriendlyName,
    )


@lru_cache(maxsize=32)
def source_target(source):
    from comtypes.client import CreateObject

    try:
        apps = CreateObject("Shell.Application", dynamic=True).NameSpace("shell:AppsFolder")
        entry = apps.ParseName(source)
        return str(entry.ExtendedProperty("System.Link.TargetParsingPath") or "")
    except (OSError, AttributeError):
        return ""


def source_owns_process(source, proc):
    if not source or proc is None:
        return False
    try:
        executable = proc.exe().casefold()
        if Path(executable).name == source.casefold() or executable == source.casefold():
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
                status = kernel.GetApplicationUserModelId(wt.HANDLE(handle), ct.byref(size), app_id)
                return status == 0 and app_id.value.casefold() == source.casefold()
            finally:
                kernel.CloseHandle(wt.HANDLE(handle))
    except (psutil.Error, OSError):
        pass
    return False


def adjust_volume(step, source=""):
    from pycaw.pycaw import AudioUtilities

    if source:
        for session in AudioUtilities.GetAllSessions():
            proc = session.Process
            if source_owns_process(source, proc):
                volume = session.SimpleAudioVolume
                level = min(1, max(0, volume.GetMasterVolume() + step))
                volume.SetMasterVolume(level, None)
                return round(level * 100)
    endpoint = AudioUtilities.GetSpeakers().EndpointVolume
    level = min(1, max(0, endpoint.GetMasterVolumeLevelScalar() + step))
    endpoint.SetMasterVolumeLevelScalar(level, None)
    if level > 0:
        endpoint.SetMute(0, None)
    return round(level * 100)


async def headset(output):
    from winrt.windows.devices.enumeration import (
        DeviceInformation,
        DeviceInformationKind,
    )

    prop = "{104EA319-6EE2-4701-BD47-8DDBF425BBE5} 2"
    nodes = await DeviceInformation.find_all_async_with_kind_aqs_filter_and_additional_properties(
        "System.Devices.Present:=System.StructuredQueryType.Boolean#True",
        [prop],
        DeviceInformationKind.DEVICE,
    )
    for node in nodes:
        if (
            node.name
            and node.name.casefold() in output.casefold()
            and prop in node.properties
        ):
            raw = node.properties[prop]
            from winrt.system import unbox_uint8

            value = raw if isinstance(raw, int) else unbox_uint8(raw)
            if isinstance(value, int) and 0 <= value <= 100:
                return node.name, value


class Media:
    def __init__(self):
        self.selected = ""
        self.last_active = ""
        self.art_key = None
        self.art = b""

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
            self.art_key = None
            return {}
        idx = ids.index(self.selected) if self.selected in ids else 0
        if command == "cycle":
            idx = (idx + arg) % len(ids)
        session = sessions[idx]
        self.selected = ids[idx]
        if command in ("next", "previous", "toggle"):
            method = {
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
        playing = session.get_playback_info().playback_status == 4
        t = session.get_timeline_properties()
        pos = t.position.total_seconds()
        end = t.end_time.total_seconds()
        if playing and end > 0:
            pos = min(
                end,
                pos
                + max(
                    0,
                    (datetime.now(timezone.utc) - t.last_updated_time).total_seconds(),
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
            source=self.selected,
            length=end,
            position=pos,
            at=time.monotonic(),
            art=self.art,
        )


def open_source(source, title=""):
    if not source:
        return
    user = ct.windll.user32
    found = None

    @ct.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def visit(hwnd, _):
        nonlocal found
        hwnd = wt.HWND(hwnd)
        if (user.IsWindowVisible(hwnd) and not user.GetWindow(hwnd, 4)
                and not user.GetWindowLongW(hwnd, -20) & 0x80 and user.GetWindowTextLengthW(hwnd)):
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


class Obs:
    def __init__(self):
        self.client = None
        self.events = None
        self.saved_path = ""
        self.reported_path = ""
        self.lock = threading.Lock()

    def on_record_state_changed(self, event):
        if getattr(event, "output_state", "") == "OBS_WEBSOCKET_OUTPUT_STOPPED":
            self.saved_path = getattr(event, "output_path", "")

    def run(self, action="read"):
        import obsws_python as obs

        config = (
            Path(os.environ["APPDATA"])
            / "obs-studio/plugin_config/obs-websocket/config.json"
        )
        with self.lock:
            try:
                if self.client is None:
                    data = json.loads(config.read_text(encoding="utf-8-sig"))
                    if not data.get("server_enabled", True):
                        return {}
                    options = dict(
                        host="127.0.0.1",
                        port=data.get("server_port", 4455),
                        password=data.get("server_password", "")
                        if data.get("auth_required")
                        else "",
                        timeout=2,
                    )
                    self.client = obs.ReqClient(**options)
                    self.events = obs.EventClient(**options)
                    self.events.callback.register(self.on_record_state_changed)
                saved = self.saved_path
                if action != "read":
                    reply = getattr(self.client, action + "_record")()
                    saved = getattr(reply, "output_path", None) or saved
                if saved and saved != self.reported_path:
                    self.reported_path = saved
                else:
                    saved = None
                rec = self.client.get_record_status()
                scene = (
                    self.client.get_current_program_scene().current_program_scene_name
                    if rec.output_active
                    else ""
                )
                return dict(
                    available=True,
                    active=rec.output_active,
                    paused=rec.output_paused,
                    size=rec.output_bytes,
                    seconds=rec.output_duration / 1000,
                    scene=scene,
                    saved=saved,
                )
            except Exception:
                if self.client is not None:
                    try:
                        self.client.disconnect()
                    except Exception:
                        pass
                self.client = None
                if self.events is not None:
                    try:
                        self.events.disconnect()
                    except OSError:
                        pass
                    self.events = None
                if action != "read":
                    raise
                return {}


def spectrum(stop, emit):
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


def blur_behind(hwnd, enabled):
    """Apply the desktop compositor's acrylic policy when Windows supports it."""

    class Accent(ct.Structure):
        _fields_ = [
            ("state", ct.c_int),
            ("flags", ct.c_int),
            ("tint", wt.DWORD),
            ("animation", ct.c_int),
        ]

    class Attribute(ct.Structure):
        _fields_ = [
            ("attribute", ct.c_int),
            ("data", ct.c_void_p),
            ("size", ct.c_size_t),
        ]

    policy = Accent(4 if enabled else 0, 0, 0xAA181818, 0)
    dwm = ct.windll.dwmapi.DwmSetWindowAttribute
    for attribute, value in ((2, 1), (34, 0xFFFFFFFE)):
        # Disable non-client rendering/shadow, then request DWMWA_COLOR_NONE.
        setting = wt.DWORD(value)
        dwm(wt.HWND(hwnd), attribute, ct.byref(setting), ct.sizeof(setting))
    attr = Attribute(19, ct.cast(ct.pointer(policy), ct.c_void_p), ct.sizeof(policy))
    setter = getattr(ct.windll.user32, "SetWindowCompositionAttribute", None)
    return bool(setter and setter(wt.HWND(hwnd), ct.byref(attr)))


def shell_thumbnail(path):
    from comtypes import GUID, IUnknown, COMMETHOD, HRESULT
    from PySide6.QtGui import QImage

    class ImageFactory(IUnknown):
        _iid_ = GUID("{BCC18B79-BA16-442F-80C4-8A59C30C463B}")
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

    factory = ct.POINTER(ImageFactory)()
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
