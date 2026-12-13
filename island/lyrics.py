"""Synchronized lyric catalogues. Displayed text keeps its source language."""

import base64
import html
import json
import logging
import re
from concurrent.futures import Future, ThreadPoolExecutor
from difflib import SequenceMatcher
from functools import lru_cache
from queue import Empty, SimpleQueue
from time import monotonic
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from . import __version__

SOURCES = ("LRCLIB", "Deezer", "NetEase", "QQ Music", "Kugou", "Paxsenix")


LOOKUP_TIMEOUT = 4.0
_PROVIDERS = ThreadPoolExecutor(max_workers=2 * len(SOURCES), thread_name_prefix="lyrics")


def parse_lrc(raw: str) -> list[tuple[float, str]]:
    # Positive LRC offsets advance the lyrics relative to playback.
    tag = re.search(r"\[offset:\s*([+-]?\d+)\s*\]", raw or "", re.IGNORECASE)
    offset = int(tag[1]) / 1000 if tag else 0.
    result: list[tuple[float, str]] = []
    for line in (raw or "").splitlines():
        matches = list(re.finditer(r"\[(\d+):(\d+(?:\.\d+)?)\]", line))
        if matches:
            lyric = html.unescape(line[matches[-1].end() :].strip())
            result.extend((60 * int(m[1]) + float(m[2]) - offset, lyric) for m in matches)
    return sorted(result)


def ask(url, params, site="", body=None, token=""):
    if params:
        url += "?" + urlencode(params)
    headers = {"User-Agent": f"DynamicIslandPython/{__version__}", "Accept": "application/json"}
    if site:
        headers["Referer"] = site
    if token:
        headers["Authorization"] = "Bearer " + token
    if body:
        headers["Content-Type"] = "application/json"
    req = Request(
        url, headers=headers, data=json.dumps(body).encode() if body else None
    )
    with urlopen(req, timeout=3) as response:
        return json.load(response)


def similarity(a: str, b: str) -> float:
    def clean(text: str) -> str:
        return "".join(c for c in html.unescape(text or "").casefold() if c.isalnum())

    left, right = clean(a), clean(b)
    return SequenceMatcher(None, left, right, autojunk=False).ratio() if left and right else 0.


def lookup(source: str, title: str, artist: str, length: float) -> str:
    def matches(name: str, performer: str, duration: float) -> bool:
        return (duration > 0 and (not length or abs(duration - length) <= 3)
                and similarity(title, name) >= .88 and similarity(artist, performer) >= .85)

    term = f"{artist} {title}"
    if source == "LRCLIB":
        params = {"artist_name": artist, "track_name": title}
        rows = ask("https://lrclib.net/api/search", params)
        candidates = [
            r for r in rows
            if matches(r.get("trackName"), r.get("artistName"), r.get("duration") or 0)
        ]
        candidates.sort(key=lambda r: (
            -similarity(title, r["trackName"]) - similarity(artist, r["artistName"]),
            abs(r["duration"] - length),
        ))
        for row in candidates:
            if row.get("syncedLyrics") and parse_lrc(row["syncedLyrics"]):
                return row["syncedLyrics"]
        return next((r["plainLyrics"] for r in candidates if r.get("plainLyrics")), "")
    if source == "NetEase":
        site = "https://music.163.com/"
        rows = ask(
            site + "api/cloudsearch/pc", {"type": 1, "limit": 10, "s": term}, site
        )["result"]["songs"]
        for r in rows:
            if any(matches(r["name"], a["name"], (r.get("dt") or 0) / 1000) for a in r["ar"]):
                return ask(site + "api/song/lyric", {"lv": -1, "id": r["id"]}, site)[
                    "lrc"
                ]["lyric"]
    if source == "QQ Music":
        site = "https://y.qq.com/"
        rows = ask(
            "https://c.y.qq.com/soso/fcgi-bin/client_search_cp",
            {"format": "json", "w": term, "n": 10},
            site,
        )
        for r in rows["data"]["song"]["list"]:
            if any(matches(r["songname"], a["name"], r.get("interval") or 0) for a in r["singer"]):
                data = ask(
                    "https://c.y.qq.com/lyric/fcgi-bin/fcg_query_lyric_new.fcg",
                    {"format": "json", "songmid": r["songmid"]},
                    site,
                )
                return html.unescape(
                    base64.b64decode(data["lyric"]).decode("utf-8-sig")
                )
    if source == "Kugou":
        site = "https://www.kugou.com/"
        rows = ask(
            "https://songsearch.kugou.com/song_search_v2",
            {"page": 1, "pagesize": 10, "keyword": term},
            site,
        )
        for r in rows["data"]["lists"]:
            if matches(re.sub("<[^>]+>", "", r["SongName"]), r["SingerName"], r.get("Duration") or 0):
                v = ask(
                    "https://krcs.kugou.com/search",
                    {"ver": 1, "man": "yes", "client": "mobi", "hash": r["FileHash"]},
                    site,
                )
                for hit in v["candidates"][:1]:
                    data = ask(
                        "https://lyrics.kugou.com/download",
                        {
                            "ver": 1,
                            "client": "pc",
                            "fmt": "lrc",
                            "charset": "utf8",
                            "id": hit["id"],
                            "accesskey": hit["accesskey"],
                        },
                        site,
                    )
                    return base64.b64decode(data["content"]).decode("utf-8-sig")
    if source == "Paxsenix":
        rows = ask(
            "https://itunes.apple.com/search",
            {"country": "us", "entity": "song", "limit": 10, "term": term},
        )
        for r in rows["results"]:
            if matches(r["trackName"], r["artistName"], (r.get("trackTimeMillis") or 0) / 1000):
                return ask(
                    "https://lyrics.paxsenix.org/apple-music/lyrics",
                    {"id": r["trackId"]},
                )["lrc"]
    if source == "Deezer":
        rows = ask("https://api.deezer.com/search", {"q": term, "limit": 10})
        for r in rows["data"]:
            if matches(r["title"], r["artist"]["name"], r.get("duration") or 0):
                jwt = ask(
                    "https://auth.deezer.com/login/anonymous",
                    {"jo": "p", "rto": "c", "i": "c"},
                )["jwt"]
                body = {
                    "query": "query TrackLyrics($trackId:String!){track(trackId:$trackId){lyrics{synchronizedLines{lrcTimestamp line}}}}",
                    "variables": {"trackId": str(r["id"])},
                }
                reply = ask(
                    "https://pipe.deezer.com/api",
                    {},
                    "https://www.deezer.com/",
                    body,
                    jwt,
                )
                return "\n".join(
                    r["lrcTimestamp"] + r["line"]
                    for r in reply["data"]["track"]["lyrics"]["synchronizedLines"]
                )
    return ""


@lru_cache(maxsize=64)
def lyrics(title: str, artist: str, length: float) -> tuple[list[tuple[float, str]], str]:
    # Queue in completion order, even when multiple results arrive during submission.
    ready: SimpleQueue[Future[str]] = SimpleQueue()
    deadline = monotonic() + LOOKUP_TIMEOUT
    pending = {}
    for source in SOURCES:
        job = _PROVIDERS.submit(lookup, source, title, artist, length)
        pending[job] = source
        job.add_done_callback(ready.put)

    plain = ""
    try:
        while pending:
            try:
                job = ready.get(timeout=max(0., deadline - monotonic()))
            except Empty:
                break
            source = pending.pop(job)
            try:
                raw = job.result().strip()
                result = parse_lrc(raw)
                if any(text for _, text in result):
                    return result, ""
                if raw and not result and not plain:
                    plain = raw
            except Exception:
                logging.getLogger(__name__).debug("Lyrics unavailable from %s", source, exc_info=True)
    finally:
        for job in pending:
            job.cancel()
    return [], plain
