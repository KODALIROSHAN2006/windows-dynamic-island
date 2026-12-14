from __future__ import annotations

import base64
import html
import json
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from functools import lru_cache
from typing import Any
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from . import __version__

SOURCES = ("LRCLIB", "Deezer", "NetEase", "QQ Music", "Kugou", "Paxsenix")
Lines = list[tuple[float, str]]
Row = dict[str, Any]


def parse(raw: str) -> Lines:
    tag = re.search(r"\[offset:\s*([+-]?\d+)\]", raw, re.IGNORECASE)
    shift = int(tag[1]) / 1000 if tag else 0.0
    lines: Lines = []
    for line in raw.splitlines():
        marks = list(re.finditer(r"\[(\d+):(\d+(?:\.\d+)?)\]", line))
        for mark in marks:
            lines.append(
                (
                    60 * int(mark[1]) + float(mark[2]) - shift,
                    html.unescape(line[marks[-1].end() :].strip()),
                )
            )
    return sorted(lines)


def request(
    url: str, params: Row, site: str = "", body: Row | None = None, token: str = ""
) -> Any:
    headers = {
        "User-Agent": f"DynamicIslandPython/{__version__}",
        "Accept": "application/json",
    }
    if site:
        headers["Referer"] = site
    if token:
        headers["Authorization"] = "Bearer " + token
    if body:
        headers["Content-Type"] = "application/json"
    req = Request(
        url + ("?" + urlencode(params) if params else ""),
        headers=headers,
        data=json.dumps(body).encode() if body else None,
    )
    with urlopen(req, timeout=3) as reply:
        return json.load(reply)


def normalized(v: str) -> str:
    return "".join(x for x in html.unescape(v).casefold() if x.isalnum())


def lookup(provider: str, title: str, artist: str, seconds: float) -> Lines:
    def valid(track: str, names: list[str], duration: float) -> bool:
        return (
            duration > 0
            and (not seconds or abs(duration - seconds) <= 3)
            and normalized(track) == normalized(title)
            and any(normalized(a) == normalized(artist) for a in names)
        )

    term = f"{artist} {title}"
    if provider == "LRCLIB":
        rows = request(
            "https://lrclib.net/api/search", dict(artist_name=artist, track_name=title)
        )
        for item in sorted(rows, key=lambda r: abs((r.get("duration") or 0) - seconds)):
            if valid(
                item["trackName"], [item["artistName"]], item.get("duration") or 0
            ):
                lines = parse(item.get("syncedLyrics") or "")
                if any(t for _, t in lines):
                    return lines
    elif provider == "NetEase":
        site = "https://music.163.com/"
        for item in request(
            site + "api/cloudsearch/pc", dict(type=1, limit=10, s=term), site
        )["result"]["songs"]:
            if valid(item["name"], [n["name"] for n in item["ar"]], item["dt"] / 1000):
                return parse(
                    request(site + "api/song/lyric", dict(lv=-1, id=item["id"]), site)[
                        "lrc"
                    ]["lyric"]
                )
    elif provider == "QQ Music":
        site = "https://y.qq.com/"
        results = request(
            "https://c.y.qq.com/soso/fcgi-bin/client_search_cp",
            dict(format="json", w=term, n=10),
            site,
        )
        for item in results["data"]["song"]["list"]:
            if valid(
                item["songname"], [n["name"] for n in item["singer"]], item["interval"]
            ):
                reply = request(
                    "https://c.y.qq.com/lyric/fcgi-bin/fcg_query_lyric_new.fcg",
                    dict(format="json", songmid=item["songmid"]),
                    site,
                )
                return parse(
                    html.unescape(base64.b64decode(reply["lyric"]).decode("utf-8-sig"))
                )
    elif provider == "Kugou":
        site = "https://www.kugou.com/"
        for item in request(
            "https://songsearch.kugou.com/song_search_v2",
            dict(page=1, pagesize=10, keyword=term),
            site,
        )["data"]["lists"]:
            if valid(
                re.sub("<[^>]+>", "", item["SongName"]),
                re.split("[、&]", item["SingerName"]),
                item["Duration"],
            ):
                hits = request(
                    "https://krcs.kugou.com/search",
                    dict(ver=1, man="yes", client="mobi", hash=item["FileHash"]),
                    site,
                )
                for hit in hits["candidates"][:1]:
                    payload = request(
                        "https://lyrics.kugou.com/download",
                        dict(
                            ver=1,
                            client="pc",
                            fmt="lrc",
                            charset="utf8",
                            id=hit["id"],
                            accesskey=hit["accesskey"],
                        ),
                        site,
                    )
                    return parse(
                        base64.b64decode(payload["content"]).decode("utf-8-sig")
                    )
    elif provider == "Paxsenix":
        results = request(
            "https://itunes.apple.com/search",
            dict(country="us", entity="song", limit=10, term=term),
        )
        for item in results["results"]:
            if valid(
                item["trackName"], [item["artistName"]], item["trackTimeMillis"] / 1000
            ):
                return parse(
                    request(
                        "https://lyrics.paxsenix.org/apple-music/lyrics",
                        dict(id=item["trackId"]),
                    )["lrc"]
                )
    elif provider == "Deezer":
        for item in request("https://api.deezer.com/search", dict(q=term, limit=10))[
            "data"
        ]:
            if valid(item["title"], [item["artist"]["name"]], item["duration"]):
                token = request(
                    "https://auth.deezer.com/login/anonymous",
                    dict(jo="p", rto="c", i="c"),
                )["jwt"]
                body = {
                    "query": "query TrackLyrics($trackId:String!){track(trackId:$trackId){lyrics{synchronizedLines{lrcTimestamp line}}}}",
                    "variables": {"trackId": str(item["id"])},
                }
                rows = request(
                    "https://pipe.deezer.com/api",
                    {},
                    "https://www.deezer.com/",
                    body,
                    token,
                )["data"]["track"]["lyrics"]["synchronizedLines"]
                return parse("\n".join(n["lrcTimestamp"] + n["line"] for n in rows))
    return []


class Catalogues:
    def __init__(self) -> None:
        self.pool = ThreadPoolExecutor(12)

    @lru_cache(maxsize=64)
    def search(self, title: str, artist: str, length: float) -> Lines:
        jobs = [self.pool.submit(lookup, p, title, artist, length) for p in SOURCES]
        try:
            for completed in as_completed(jobs, timeout=4):
                try:
                    lines = completed.result()
                except Exception:
                    continue
                if any(text for _, text in lines):
                    return lines
        except TimeoutError:
            pass
        finally:
            for job in jobs:
                job.cancel()
        return []

    def close(self) -> None:
        self.pool.shutdown(wait=False, cancel_futures=True)
        self.search.cache_clear()
