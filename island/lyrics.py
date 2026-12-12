"""Synchronized lyric catalogues. Displayed text keeps its source language."""

import base64
import html
import json
import logging
import re
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from .weather import fetch

SOURCES = ("LRCLIB", "Deezer", "NetEase", "QQ Music", "Kugou", "Paxsenix")


def parse_lrc(raw):
    result = []
    for line in (raw or "").splitlines():
        matches = list(re.finditer(r"\[(\d+):(\d+(?:\.\d+)?)\]", line))
        if matches:
            lyric = html.unescape(line[matches[-1].end() :].strip())
            result.extend((60 * int(m[1]) + float(m[2]), lyric) for m in matches)
    return sorted(result)


def ask(url, params, site="", body=None, token=""):
    if params:
        url += "?" + urlencode(params)
    headers = {"User-Agent": "DynamicIslandPython/1.1", "Accept": "application/json"}
    if site:
        headers["Referer"] = site
    if token:
        headers["Authorization"] = "Bearer " + token
    if body:
        headers["Content-Type"] = "application/json"
    req = Request(
        url, headers=headers, data=json.dumps(body).encode() if body else None
    )
    with urlopen(req, timeout=5) as response:
        return json.load(response)


def equivalent(a, b):
    return "".join(c for c in a.casefold() if c.isalnum()) == "".join(
        c for c in b.casefold() if c.isalnum()
    )


def lookup(source, title, artist, length):
    term = f"{artist} {title}"
    if source == "LRCLIB":
        params = {"artist_name": artist, "track_name": title}
        rows = fetch("https://lrclib.net/api/search", params)
        matches = [
            r
            for r in rows
            if equivalent(r["trackName"], title) and r.get("syncedLyrics")
        ]
        return (
            min(matches, key=lambda r: abs(r["duration"] - length))["syncedLyrics"]
            if matches
            else ""
        )
    if source == "NetEase":
        site = "https://music.163.com/"
        rows = ask(
            site + "api/cloudsearch/pc", {"type": 1, "limit": 10, "s": term}, site
        )["result"]["songs"]
        for r in rows:
            if equivalent(r["name"], title) and any(
                equivalent(a["name"], artist) for a in r["ar"]
            ):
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
            if equivalent(title, r["songname"]) and any(
                equivalent(a["name"], artist) for a in r["singer"]
            ):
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
            if (
                equivalent(re.sub("<[^>]+>", "", r["SongName"]), title)
                and artist.casefold() in r["SingerName"].casefold()
            ):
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
        rows = fetch(
            "https://itunes.apple.com/search",
            {"country": "us", "entity": "song", "limit": 10, "term": term},
        )
        for r in rows["results"]:
            if equivalent(r["trackName"], title) and equivalent(
                r["artistName"], artist
            ):
                return fetch(
                    "https://lyrics.paxsenix.org/apple-music/lyrics",
                    {"id": r["trackId"]},
                )["lrc"]
    if source == "Deezer":
        rows = fetch("https://api.deezer.com/search", {"q": term, "limit": 10})
        for r in rows["data"]:
            if equivalent(r["title"], title) and equivalent(
                r["artist"]["name"], artist
            ):
                jwt = fetch(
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


def lyrics(title, artist, length, sources):
    for source in SOURCES:
        if source in sources:
            try:
                result = parse_lrc(lookup(source, title, artist, length))
                if result:
                    return result
            except Exception:
                logging.debug("Lyrics unavailable from %s", source, exc_info=True)
    return []
