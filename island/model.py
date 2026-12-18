from __future__ import annotations

import json
import os
import time
from dataclasses import asdict, dataclass, fields
from pathlib import Path


@dataclass(frozen=True)
class Place:
    name: str
    region: str
    latitude: float
    longitude: float
    id: int = 0


@dataclass(frozen=True)
class Policy:
    weather: bool = True
    network: bool = True
    app_volume: bool = True
    lyrics: bool = True
    effects: bool = True
    fullscreen: bool = False
    auto_hide: bool = False
    pointer_effects: bool = False


FIXED = Policy()


def profile_root(root: Path) -> Path:
    """Keep development profiles and incompatible shelf caches intact."""
    separate = root / "windows-island"
    if separate.exists():
        return separate
    try:
        prefs = root / "preferences.json"
        if prefs.exists() and json.loads(prefs.read_bytes()).get("version", 2) != 2:
            return separate
        for name in ("shelf.json", "shelf.json.bak"):
            index = root / name
            if index.exists():
                data = json.loads(index.read_bytes())
                if data.get("version") != 1 or "mtime" not in data:
                    return separate
    except (OSError, ValueError, AttributeError):
        return separate
    return root


def atomic(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    with tmp.open("wb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(tmp, path)


@dataclass
class Settings:
    scale: int = 100
    gap: int = 8
    bars: str = "Bars"
    seek: str = "Lyrics"
    seek_hover: str = "Magnifier"
    transition: str = "Wave"
    background: str = "Glow"
    light: bool = False
    dnd: bool = False
    place: Place | None = None

    @classmethod
    def load(cls, path: Path) -> Settings:
        cfg = cls()
        try:
            data = json.loads(path.read_bytes())
            if not isinstance(data, dict):
                return cfg
            if isinstance(data.get("progress"), str):
                parts = data["progress"].split(" · ")
                if (
                    len(parts) == 2
                    and parts[0] in ("Continuous", "Lyrics")
                    and parts[1] in ("Magnifier", "Lift", "Wave")
                ):
                    data["seek"], data["seek_hover"] = parts
            for f in fields(cls):
                value = data.get(f.name)
                if f.name == "place" and isinstance(value, dict):
                    cfg.place = Place(**value)
                elif type(value) is type(getattr(cfg, f.name)):
                    setattr(cfg, f.name, value)
        except (OSError, TypeError, ValueError, AttributeError):
            pass
        cfg.scale = max(85, min(130, cfg.scale))
        cfg.gap = max(0, min(24, cfg.gap))
        return cfg

    def save(self, path: Path) -> None:
        atomic(
            path, json.dumps(dict(asdict(self), version=2), ensure_ascii=False).encode()
        )


@dataclass
class Timer:
    total: float = 0.0
    end: float | None = None
    held: float = 0.0

    def start(self, seconds: float) -> None:
        self.held = self.total = seconds
        self.end = time.time() + seconds

    def left(self) -> float:
        return self.held if self.end is None else max(0.0, self.end - time.time())

    def toggle(self) -> None:
        if self.end is None:
            self.end = time.time() + self.held
        else:
            self.held = self.left()
            self.end = None

    def stop(self) -> None:
        self.end = None
        self.held = self.total = 0.0


@dataclass
class Position:
    anchor: float = 0.0
    stamp: float = 0.0
    rate: float = 0.0
    key: str = ""
    correction: float = 0.0

    def read(self, now: float) -> float:
        dt = max(0.0, now - self.stamp)
        return max(
            0.0, self.anchor + dt * self.rate + self.correction * min(1.0, dt / 0.4)
        )

    def report(
        self, key: str, stamp: float, value: float, rate: float, force: bool = False
    ) -> None:
        if stamp < self.stamp:
            return
        predicted = self.read(stamp)
        delta = value - predicted
        snap = (
            force
            or self.key != key
            or self.rate != rate
            or not rate
            or abs(delta) > 0.15
        )
        self.anchor = value if snap else predicted
        self.correction = 0.0 if snap else delta
        self.stamp, self.rate, self.key = stamp, rate, key
