"""English geocoding, indexed short-prefix suggestions and weather."""

import asyncio
import json
import unicodedata
from functools import lru_cache
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from . import __version__
from .model import Place


def fetch(url, params=None):
    if params:
        url += "?" + urlencode(params)
    req = Request(
        url, headers={"User-Agent": f"DynamicIslandPython/{__version__}", "Accept-Language": "en"}
    )
    with urlopen(req, timeout=8) as response:
        return json.load(response)


def folded(value):
    return "".join(
        c
        for c in unicodedata.normalize("NFKD", value.casefold())
        if not unicodedata.combining(c)
    )


def latin(value):
    return bool(value) and all(
        "LATIN" in unicodedata.name(c, "") for c in value if c.isalpha()
    )


# Stable GeoNames identifiers disambiguate homonyms. English forms apply to
# city results only, never to the user's query, device names or media metadata.
EXONYMS = {
    524901: "Moscow",
    498817: "Saint Petersburg",
    2950159: "Berlin",
    2867714: "Munich",
    2886242: "Cologne",
    2761369: "Vienna",
    3067696: "Prague",
    2759794: "Amsterdam",
    3169070: "Rome",
    3173435: "Milan",
    3176959: "Florence",
    703448: "Kyiv",
    1816670: "Beijing",
    1850147: "Tokyo",
    756135: "Warsaw",
    2618425: "Copenhagen",
    264371: "Athens",
    745044: "Istanbul",
}


def display_name(row):
    ident = row.get("id", row.get("geonameid", 0))
    name = row.get("name", "")
    if row.get("name_en") or EXONYMS.get(ident):
        return row.get("name_en") or EXONYMS[ident]
    if latin(name):
        return name
    for value in [
        row.get("asciiname"),
        row.get("ascii_name"),
        *row.get("alternatenames", []),
    ]:
        if value and latin(value):
            return value
    return name


@lru_cache(maxsize=1)
def city_index():
    from geonamescache import GeonamesCache

    cache = GeonamesCache(min_city_population=15000)
    countries = cache.get_countries()
    cities = sorted(cache.get_cities().values(), key=lambda c: -c["population"])
    index = {}
    for row in cities:
        name = display_name(row)
        p = Place(
            name,
            countries.get(row["countrycode"], {}).get("name", row["countrycode"]),
            row["latitude"],
            row["longitude"],
            row["geonameid"],
        )
        for key in {folded(name), folded(row["name"])}:
            if key:
                index.setdefault(key[0], []).append((key, p))
    return index


def local_places(query):
    key = folded(query.strip())
    matches = []
    for alias, place in city_index().get(key[:1], ()):
        if alias.startswith(key) and place not in matches:
            matches.append(place)
            if len(matches) == 5:
                break
    return matches


def live_places(query):
    rows = fetch(
        "https://geocoding-api.open-meteo.com/v1/search",
        {"name": query.strip(), "count": 15, "format": "json", "language": "en"},
    ).get("results", [])
    result = []
    for row in rows:
        name = display_name(row)
        region = ", ".join(
            dict.fromkeys(
                x for x in (row.get("admin1"), row.get("country")) if x and x != name
            )
        )
        result.append(
            Place(name, region, row["latitude"], row["longitude"], row.get("id", 0))
        )
    return result


def merge_places(local, live):
    from dataclasses import replace

    found = {}
    for place in [*local, *live]:
        key = place.id or (place.name, place.latitude, place.longitude)
        earlier = found.get(key)
        if earlier and latin(earlier.name) and not latin(place.name):
            place = replace(place, name=earlier.name)
        found[key] = place
    return list(found.values())[:5]


async def windows_position():
    from winrt.windows.devices.geolocation import GeolocationAccessStatus, Geolocator

    locator = Geolocator()
    if await Geolocator.request_access_async() != GeolocationAccessStatus.ALLOWED:
        raise PermissionError
    position = (
        await asyncio.wait_for(locator.get_geoposition_async(), 20)
    ).coordinate.point.position
    return position.latitude, position.longitude


def forecast(place):
    lat, lon = (
        (place.latitude, place.longitude) if place else asyncio.run(windows_position())
    )
    report = fetch(
        "https://api.open-meteo.com/v1/forecast",
        {
            "latitude": round(lat, 2),
            "longitude": round(lon, 2),
            "timezone": "auto",
            "current": "temperature_2m,apparent_temperature,weather_code,wind_speed_10m,is_day",
            "hourly": "temperature_2m,weather_code,is_day",
            "forecast_hours": 6,
            "daily": "sunrise,sunset",
            "forecast_days": 2,
            "wind_speed_unit": "ms",
        },
    )

    if not place and not report.get("city"):
        from math import cos, radians

        longitude_scale = cos(radians(lat))

        def distance(candidate):
            dx = ((candidate.longitude - lon + 180) % 360 - 180) * longitude_scale
            return dx * dx + (candidate.latitude - lat) ** 2

        nearest = min(
            (p for group in city_index().values() for _, p in group),
            key=distance,
            default=None,
        )
        if nearest and distance(nearest) < 0.25**2:
            report["city"] = nearest.name
    return report


def sky(code):
    if not isinstance(code, (float, int)):
        return str(code or "Cloudy")
    if code <= 1:
        return "Clear"
    if code == 2:
        return "Partly cloudy"
    if code == 3:
        return "Overcast"
    if code in (45, 48):
        return "Fog"
    if 71 <= code <= 77 or code in (85, 86):
        return "Snow"
    if code >= 95:
        return "Storm"
    return "Rain"
