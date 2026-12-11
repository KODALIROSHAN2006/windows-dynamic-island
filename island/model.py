"""State that can be exercised without Windows or a display."""

from __future__ import annotations

import json
import math
import os
import tempfile
import time
from dataclasses import dataclass, asdict, field, fields
from pathlib import Path


@dataclass(frozen=True)
class Place:
    name: str
    region: str
    latitude: float
    longitude: float
    id: int = 0


@dataclass
class Preferences:
    place: Place | None = None
    shelf: list[str] = field(default_factory=list)
    weather: bool = True
    network: bool = True
    fullscreen: bool = True
    rim: bool = True
    app_volume: bool = True
    lyrics: bool = True
    effects: bool = True
    parting: bool = True
    cursor: str = "Off"
    sources: list[str] = field(
        default_factory=lambda: ["LRCLIB", "Deezer", "NetEase", "QQ Music", "Kugou"]
    )
    scale: int = 100
    gap: int = 8
    glass: bool = False
    bars: str = "Bars"
    seek: str = "Lyrics"
    seek_hover: str = "Magnifier"
    background: str = "Glow"
    transition: str = "Wave"
    hover: str = "Disc"
    accent: str = "Artwork"

    @classmethod
    def load(cls, path: Path):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            result = cls()
            for item in fields(result):
                value = data.get(item.name)
                if item.name == "place" and isinstance(value, dict):
                    result.place = Place(**value)
                elif type(value) is type(getattr(result, item.name)):
                    setattr(result, item.name, value)
            result.gap = min(24, max(0, result.gap))
            result.scale = min(130, max(85, result.scale))
            result.shelf = [
                p for p in result.shelf if isinstance(p, str) and Path(p).exists()
            ]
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
    def remaining(self):
        return (
            max(0, math.ceil(self.deadline - self.clock()))
            if self.deadline is not None
            else math.ceil(self.held)
        )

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
