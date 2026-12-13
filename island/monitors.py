"""Windows device activity and master volume notifications."""

import ctypes as ct
import winreg
from collections.abc import Callable
from pathlib import PureWindowsPath

from comtypes.client import CoGetObject
from pycaw.callbacks import AudioEndpointVolumeCallback
from pycaw.pycaw import AudioUtilities

CONSENT = r"Software\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore"


def active_apps(capability: str) -> tuple[str, ...]:
    names: set[str] = set()

    def scan(path: str) -> None:
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path) as root:
                for index in range(winreg.QueryInfoKey(root)[0]):
                    try:
                        name = winreg.EnumKey(root, index)
                        child = path + "\\" + name
                        if name == "NonPackaged":
                            scan(child)
                            continue
                        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, child) as key:
                            if winreg.QueryValueEx(key, "LastUsedTimeStop")[0] == 0:
                                if "#" in name:
                                    name = PureWindowsPath(name.replace("#", "\\")).stem
                                else:
                                    name = name.split("_")[0].split(".")[-1]
                                if name:
                                    names.add(name)
                    except OSError:
                        continue
        except OSError:
            pass

    scan(CONSENT + "\\" + capability)
    return tuple(sorted(names, key=str.casefold))


def privacy() -> tuple[tuple[str, ...], tuple[str, ...]]:
    return active_apps("microphone"), active_apps("webcam")


def _display_id(screen: str) -> str:
    """Map Qt's Windows display name to the WMI instance, not the first panel."""
    class Device(ct.Structure):
        _fields_ = [("cb", ct.c_uint32), ("name", ct.c_wchar * 32),
                    ("description", ct.c_wchar * 128), ("flags", ct.c_uint32),
                    ("device_id", ct.c_wchar * 128), ("key", ct.c_wchar * 128)]

    device = Device()
    device.cb = ct.sizeof(device)
    if not ct.windll.user32.EnumDisplayDevicesW(screen, 0, ct.byref(device), 1):
        return ""
    # EDD_GET_DEVICE_INTERFACE_NAME returns \\?\DISPLAY#model#instance#{guid}.
    return device.device_id.removeprefix("\\\\?\\").split("#{")[0].replace("#", "\\").casefold()


def brightness(screen: str, level: int | None = None) -> int | None:
    try:
        device = _display_id(screen)
        if not device:
            return None
        service = CoGetObject(r"winmgmts:\\.\root\WMI", dynamic=True)
        query = "SELECT * FROM WmiMonitorBrightnessMethods WHERE Active = TRUE"
        for item in service.ExecQuery(query):
            name = item.Properties_.Item("InstanceName").Value
            if name.casefold().rsplit("_", 1)[0] != device:
                continue
            if level is not None:
                args = item.Methods_.Item("WmiSetBrightness").InParameters.SpawnInstance_()
                args.Properties_.Item("Timeout").Value = 0
                args.Properties_.Item("Brightness").Value = max(0, min(100, level))
                result = item.ExecMethod_("WmiSetBrightness", args)
                if result is not None and result.Properties_.Item("ReturnValue").Value:
                    return None
            for state in service.ExecQuery("SELECT * FROM WmiMonitorBrightness WHERE Active = TRUE"):
                if state.Properties_.Item("InstanceName").Value == name:
                    value = int(state.Properties_.Item("CurrentBrightness").Value)
                    return value if 0 <= value <= 100 else None
    except (OSError, NameError, AttributeError, TypeError, ValueError):
        pass
    return None


class Endpoint(AudioEndpointVolumeCallback):
    def __init__(self, emit: Callable[[str, int, bool], None]):
        super().__init__()
        device = AudioUtilities.GetSpeakers()
        self.emit = emit
        self.name = device.FriendlyName
        self.endpoint = device.EndpointVolume
        self.endpoint.RegisterControlChangeNotify(self)

    def on_notify(self, new_volume, new_mute, event_context, channels, channel_volumes):
        self.emit(self.name, round(new_volume * 100), bool(new_mute))

    def close(self) -> None:
        if self.endpoint is not None:
            try:
                self.endpoint.UnregisterControlChangeNotify(self)
            except OSError:
                pass
            self.endpoint = None
