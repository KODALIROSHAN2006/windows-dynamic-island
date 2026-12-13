"""State that can be exercised without Windows or a display."""

from __future__ import annotations

import json
import math
import os
import tempfile
import time
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path


@dataclass(frozen=True)
class Place:
    name: str
    region: str
    latitude: float
    longitude: float
    id: int = 0


TRANSITIONS = ("Smooth", "Wave", "Drum")
PROGRESS = [f"{track} · {preview}" for track in ("Lyrics", "Continuous")
            for preview in ("Magnifier", "Lift", "Wave")]


class Defaults:
    """Fixed policy. These values never come from the saved profile."""
    bluetooth: bool = True
    battery: bool = True
    network: bool = True
    lyrics: bool = True
    save_text: bool = True
    weather: bool = True
    startup: bool = True
    app_volume: bool = True
    pins: bool = True
    quick_actions: bool = True
    level_popups: bool = True
    privacy_dots: bool = True
    auto_pause: bool = True
    presets: bool = True
    pomodoro: bool = True
    finish_sound: bool = True
    finish_motion: bool = True
    fullscreen: bool = False
    auto_hide: bool = False


@dataclass
class Preferences(Defaults):
    version: int = 5
    dnd: bool = False
    place: Place | None = None
    shelf: list[str] = field(default_factory=list)
    scale: int = 100
    gap: int = 8
    bars: str = "Bars"
    progress: str = "Lyrics · Magnifier"
    background: str = "Glow"
    transition: str = "Wave"

    @classmethod
    def load(cls, path: Path):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            result = cls()
            if "progress" not in data:
                track = "Continuous" if data.get("seek") == "Continuous" else "Lyrics"
                preview = data.get("seek_hover", "Magnifier")
                data["progress"] = f"{track} · {preview}"
            for item in fields(result):
                value = data.get(item.name)
                if item.name == "version":
                    continue
                if item.name == "place" and isinstance(value, dict):
                    result.place = Place(**value)
                elif type(value) is type(getattr(result, item.name)):
                    setattr(result, item.name, value)
            if result.transition not in TRANSITIONS:
                result.transition = cls.transition
            if result.progress not in PROGRESS:
                result.progress = PROGRESS[0]
            result.gap = min(24, max(0, result.gap))
            result.scale = min(130, max(85, result.scale))
            result.shelf = [
                p for p in result.shelf if isinstance(p, str) and Path(p).exists()
            ]
            if data.get("version") != result.version or data.keys() - {item.name for item in fields(result)}:
                try:
                    result.save(path)
                except OSError:
                    pass
            return result
        except (OSError, ValueError, TypeError, AttributeError):
            return cls()

    def save(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            dir=path.parent, delete=False, mode="w", encoding="utf-8"
        ) as f:
            temp = Path(f.name)
            json.dump(asdict(self), f, ensure_ascii=False, indent=2)
        try:
            os.replace(temp, path)
        finally:
            temp.unlink(missing_ok=True)


class Countdown:
    def __init__(self, clock=time.monotonic):
        self.clock = clock
        self.stop()

    def start(self, seconds):
        self.total = seconds
        self.deadline = self.clock() + seconds
        self.held = 0

    @property
    def seconds_left(self) -> float:
        return max(0., self.deadline - self.clock()) if self.deadline is not None else self.held

    @property
    def remaining(self) -> int:
        return math.ceil(self.seconds_left)

    def toggle(self):
        if not self.total:
            return
        if self.deadline is None:
            self.deadline = self.clock() + self.held
        else:
            self.held = max(0, self.deadline - self.clock())
            self.deadline = None

    def stop(self):
        self.total = self.held = 0
        self.deadline = None


class SearchState:
    """Revisions also invalidate requests on selection, clearing and navigation."""

    def __init__(self):
        self.revision = 0
        self.results = []

    def begin(self):
        self.revision += 1
        self.results = []
        return self.revision

    def accept(self, revision, results):
        if revision != self.revision:
            return False
        self.results = results
        return True


def duration(seconds):
    mins, sec = divmod(max(0, int(seconds)), 60)
    return f"{mins}:{sec:02}"
