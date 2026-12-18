"""Local planner and bounded iCalendar import adapted from the supplied Study Hub."""

import json
import re
import time
from dataclasses import asdict, dataclass, replace
from datetime import datetime, timezone
from pathlib import Path

from .model import atomic

KINDS = ("Task", "Note", "Class", "Exam", "Assignment", "Reminder", "Event")


@dataclass(frozen=True)
class Entry:
    kind: str
    title: str
    due: int = 0
    done: bool = False
    alerted: bool = False

    def matches(self, query: str) -> bool:
        haystack = f"{self.kind} {self.title} {self.date}".casefold()
        return all(word in haystack for word in query.casefold().split())

    @property
    def date(self) -> str:
        return (
            datetime.fromtimestamp(self.due).strftime("%Y-%m-%d %H:%M")
            if self.due
            else ""
        )


def calendar(raw: str) -> list[Entry]:
    """Support local, UTC and all-day events. Reject unsupported timezone semantics."""
    events = []
    fields: dict[str, str] = {}
    active = False
    alarm = False
    for line in re.sub(r"\r?\n[ \t]", "", raw).splitlines():
        if line == "BEGIN:VALARM":
            alarm = True
            continue
        if line == "END:VALARM":
            alarm = False
            continue
        if alarm:
            continue
        if line == "BEGIN:VEVENT":
            active = True
            fields = {}
        elif line == "END:VEVENT" and active:
            active = False
            stamp = fields.get("DTSTART", "")
            title = (
                fields.get("SUMMARY", "")
                .replace(r"\,", ",")
                .replace(r"\n", " ")
                .strip()
            )
            if not title or not stamp:
                continue
            dt = datetime.strptime(
                stamp.removesuffix("Z"), "%Y%m%dT%H%M%S" if "T" in stamp else "%Y%m%d"
            )
            if stamp.endswith("Z"):
                dt = dt.replace(tzinfo=timezone.utc)
            events.append(Entry("Event", title[:500], int(dt.timestamp())))
        elif active:
            key, _, value = line.partition(":")
            if key.startswith("DTSTART;") and "TZID=" in key or key == "RRULE":
                raise ValueError("Unsupported calendar")
            fields[key.split(";")[0]] = value
    return events


class Planner:
    def __init__(self, path: Path):
        self.path = path
        self.entries: list[Entry] = []
        self.readonly = False
        try:
            data = json.loads(path.read_bytes())
            if data["version"] != 1:
                raise ValueError
            entries = [Entry(**row) for row in data["entries"]]
            for e in entries:
                if (
                    e.kind not in KINDS
                    or not isinstance(e.title, str)
                    or type(e.due) is not int
                    or not (0 <= e.due < 253402214400)
                    or type(e.done) is not bool
                    or type(e.alerted) is not bool
                ):
                    raise ValueError
            self.entries = entries
        except FileNotFoundError:
            pass
        except (OSError, ValueError, TypeError, KeyError):
            self.readonly = True

    def store(self, entries: list[Entry]) -> None:
        if self.readonly:
            raise OSError("Invalid planner")
        atomic(
            self.path,
            json.dumps(
                {"version": 1, "entries": [asdict(e) for e in entries]},
                ensure_ascii=False,
            ).encode(),
        )
        self.entries = entries

    def add(self, entries: list[Entry]) -> int:
        seen = {(e.kind, e.title, e.due) for e in self.entries}
        fresh = []
        for e in entries:
            key = (e.kind, e.title, e.due)
            if key not in seen:
                seen.add(key)
                fresh.append(e)
        if fresh:
            self.store(fresh + self.entries)
        return len(fresh)

    def alert(self) -> list[str]:
        now = time.time()
        due = [
            e for e in self.entries if not e.done and not e.alerted and 0 < e.due <= now
        ]
        if due:
            self.store(
                [
                    replace(e, alerted=True)
                    if not e.done and not e.alerted and 0 < e.due <= now
                    else e
                    for e in self.entries
                ]
            )
        return [e.title for e in due]
