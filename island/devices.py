from __future__ import annotations

import ctypes as ct
import re
import winreg
from dataclasses import dataclass
from functools import lru_cache
from typing import Any

from pycaw.pycaw import AudioUtilities

from .platform_win import source_owns_process


@dataclass(frozen=True)
class Audio:
    device: str = ""
    level: int = 0
    mute: bool = False
    player: bool = False


def volume(action: str = "", value: int = 0, source: str = "") -> Audio:
    speaker = AudioUtilities.GetSpeakers()
    control = speaker.EndpointVolume
    if source:
        for session in AudioUtilities.GetAllSessions():
            if source_owns_process(source, session.Process):
                control = session.SimpleAudioVolume
                break
        else:
            raise LookupError(source)
    read = control.GetMasterVolume if source else control.GetMasterVolumeLevelScalar
    write = control.SetMasterVolume if source else control.SetMasterVolumeLevelScalar
    if action == "mute":
        control.SetMute(int(not control.GetMute()), None)
    elif action in ("step", "set"):
        target = max(
            0, min(100, value + (round(read() * 100) if action == "step" else 0))
        )
        write(target / 100, None)
        if target:
            control.SetMute(0, None)
    return Audio(
        speaker.FriendlyName, round(read() * 100), bool(control.GetMute()), bool(source)
    )


@lru_cache(maxsize=1)
def wmi() -> Any:
    from comtypes.client import CreateObject

    return CreateObject("WbemScripting.SWbemLocator", dynamic=True).ConnectServer(
        ".", r"root\wmi"
    )


def brightness(level: int | None = None) -> int | None:
    try:
        service = wmi()
        if level is not None:
            for target in service.ExecQuery(
                "SELECT * FROM WmiMonitorBrightnessMethods WHERE Active=TRUE"
            ):
                params = target.Methods_.Item(
                    "WmiSetBrightness"
                ).InParameters.SpawnInstance_()
                params.Properties_.Item("Timeout").Value = 0
                params.Properties_.Item("Brightness").Value = max(0, min(100, level))
                target.ExecMethod_("WmiSetBrightness", params)
        return next(
            (
                int(item.Properties_.Item("CurrentBrightness").Value)
                for item in service.ExecQuery(
                    "SELECT * FROM WmiMonitorBrightness WHERE Active=TRUE"
                )
            ),
            None,
        )
    except Exception:
        wmi.cache_clear()
        return None


def active(capability: str) -> bool:
    path = (
        r"Software\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore"
        + "\\"
        + capability
    )

    def walk(node: str, depth: int) -> bool:
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, node) as key:
                if depth:
                    for index in range(winreg.QueryInfoKey(key)[0]):
                        if walk(node + "\\" + winreg.EnumKey(key, index), depth - 1):
                            return True
                return (
                    bool(winreg.QueryValueEx(key, "LastUsedTimeStart")[0])
                    and not winreg.QueryValueEx(key, "LastUsedTimeStop")[0]
                )
        except OSError:
            return False

    return walk(path, 2)


BATTERY = "{104EA319-6EE2-4701-BD47-8DDBF425BBE5} 2"
Headset = tuple[str, int | None]


def match(output: str, nodes: list[tuple[str, str, int | None]]) -> Headset | None:
    def clean(name: str) -> str:
        return re.sub(r"[\W_]+", "", name.casefold())

    target = clean(output)
    choices = []
    for label, identity, level in nodes:
        key = clean(label)
        if not key or key in (
            "headphones",
            "speaker",
            "speakers",
            "headset",
            "bluetooth",
        ):
            continue
        if level is None and not any(
            x in identity.upper() for x in ("BTH", "BLUETOOTH")
        ):
            continue
        if key in target or target and target in key:
            choices.append((label, level))
    return max(choices, key=lambda row: (row[1] is not None, len(row[0])), default=None)


async def headset(output: str) -> Headset | None:
    from winrt.system import unbox_uint8
    from winrt.windows.devices.enumeration import (
        DeviceInformation,
        DeviceInformationKind,
    )

    nodes = await DeviceInformation.find_all_async_with_kind_aqs_filter_and_additional_properties(
        "System.Devices.Present:=System.StructuredQueryType.Boolean#True",
        [BATTERY],
        DeviceInformationKind.DEVICE,
    )
    rows = []
    for node in nodes:
        if not node.name:
            continue
        pct = None
        if BATTERY in node.properties:
            try:
                raw = node.properties[BATTERY]
                number = raw if isinstance(raw, int) else unbox_uint8(raw)
                if 0 <= number <= 100:
                    pct = number
            except (TypeError, OSError, ValueError):
                pass
        rows.append((node.name, node.id, pct))
    return match(output, rows)


def animations() -> bool:
    value = ct.c_int(1)
    ct.windll.user32.SystemParametersInfoW(0x1042, 0, ct.byref(value), 0)
    return bool(value.value)
