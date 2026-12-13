"""Monotonic playback time shared by progress and synchronized lyrics."""

from dataclasses import dataclass

Track = tuple[str, str, str]


@dataclass
class PlaybackClock:
    track: Track | None = None
    at: float = -1.
    stamp: float = -1.
    base: float = 0.
    rate: float = 0.
    correction: float = 0.
    buffering: bool = False

    def position(self, now: float) -> float:
        elapsed = max(0., now - self.at)
        return self.base + elapsed * self.rate + self.correction * min(1., elapsed / .35)

    def report(self, track: Track, at: float, stamp: float, position: float,
               playing: bool, rate: float, buffering: bool, force: bool = False) -> bool:
        changed = self.track != track
        if at < self.at or (not changed and stamp < self.stamp and not force):
            return False
        speed = rate if playing and not buffering else 0.
        predicted = self.position(at)
        drift = position - predicted
        snap = (force or changed or speed != self.rate or buffering != self.buffering
                or not speed or abs(drift) > .15)
        self.track, self.at, self.stamp = track, at, stamp
        self.rate, self.buffering = speed, buffering
        self.base = position if snap else predicted
        self.correction = 0. if snap else drift
        return True

    def seek(self, position: float, now: float) -> None:
        self.base, self.at, self.correction = position, now, 0.
