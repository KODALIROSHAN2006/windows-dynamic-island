"""Local SVG weather artwork shared by the clock and forecast."""

from datetime import datetime
from functools import lru_cache

from PySide6.QtSvg import QSvgRenderer

from . import theme


def night(report, stamp):
    try:
        when = datetime.fromisoformat(stamp)
    except (TypeError, ValueError):
        when = datetime.now()
    daily = report.get("daily") or {}
    try:
        i = daily["time"].index(when.date().isoformat())
        rise = datetime.fromisoformat(daily["sunrise"][i])
        setting = datetime.fromisoformat(daily["sunset"][i])
        return not rise <= when < setting
    except (KeyError, IndexError, AttributeError, TypeError, ValueError):
        return not 6 <= when.hour < 18


def icon_for(condition, is_night):
    code = str(condition).casefold().replace("_", " ").replace("-", " ").strip()
    if code in ("0", "1", "clear", "clear day", "clear night", "sunny", "mainly clear"):
        return "moon" if is_night or code == "clear night" else "sun"
    if code in ("2", "partly cloudy", "partly sunny"):
        return "partly-night" if is_night else "partly"
    if code in ("95", "96", "99") or "thunder" in code or "storm" in code:
        return "storm"
    if code in ("71", "73", "75", "77", "85", "86") or "snow" in code:
        return "snow"
    if code in ("45", "48", "fog", "mist", "haze"):
        return "fog"
    if code in ("wind", "windy", "breezy", "strong wind", "gale"):
        return "wind"
    if code in ("65", "67", "82", "heavy rain", "heavy showers"):
        return "heavy"
    if code in ("51", "53", "55", "56", "57", "61", "63", "66", "80", "81") or any(
        word in code for word in ("rain", "shower", "drizzle")
    ):
        return "rain"
    return "cloud"


SUN = f"""<circle cx="32" cy="32" r="16" fill="url(#gold)"/>
<path d="M32 5v6 M32 53v6 M5 32h6 M53 32h6 M13 13l4 4 M47 47l4 4
M13 51l4-4 M47 17l4-4" stroke="{theme.WEATHER_RAYS}" stroke-width="4"/>"""
MOON = f"""<path d="M39 7A25 25 0 1 0 57 41A23 23 0 0 1 39 7" fill="url(#ice)"/>
<path fill="{theme.WEATHER_STARS}" d="M46 10l2 6 6 2-6 2-2 6-2-6-6-2 6-2z
M34 23l1.5 4.5L40 29l-4.5 1.5L34 35l-1.5-4.5L28 29l4.5-1.5z"/>"""
CLOUD = """<path fill="url(#ice)" d="M16 43a12 12 0 0 1-1-24
21 21 0 0 1 39 7 9 9 0 0 1-3 17Z"/>"""
DROPS = '<path stroke="url(#blue)" stroke-width="4" d="M21 47l-4 8 M36 47l-4 8 M51 47l-4 8"/>'
ART = {
    "sun": SUN,
    "moon": MOON,
    "partly": '<g transform="translate(18 -1) scale(.7)">' + SUN + '</g>'
              '<g transform="translate(0 15) scale(.88)">' + CLOUD + '</g>',
    "partly-night": '<g transform="translate(20 -1) scale(.7)">' + MOON + '</g>'
                    '<g transform="translate(0 15) scale(.88)">' + CLOUD + '</g>',
    "cloud": '<g transform="translate(0 6)">' + CLOUD + '</g>',
    "rain": CLOUD + DROPS,
    "heavy": CLOUD + DROPS + f'<path stroke="{theme.WEATHER_RAIN}" stroke-width="3" d="M27 50l-4 9 M42 50l-4 9"/>',
    "storm": CLOUD + '<path fill="url(#gold)" d="M31 32h13L33 45h8L22 62l6-14h-8z"/>',
    "snow": CLOUD + ''.join(
        f'<path transform="translate({x} 52)" stroke="{theme.WEATHER_SNOW}" stroke-width="2.4" d="M0-6V6 M-5-3L5 3 M5-3L-5 3"/>'
        for x in (15, 32, 49)
    ),
    "fog": '<g transform="translate(5 0) scale(.84)">' + CLOUD + '</g>'
           f'<path stroke="{theme.WEATHER_FOG}" stroke-width="4" d="M9 42h44 M16 50h42 M10 57h30"/>',
    "wind": '<path stroke="url(#ice)" stroke-width="5" d="M7 23h26a7 7 0 1 0-7-7 M13 33h38a7 7 0 1 0-7-7 M6 43h30a7 7 0 1 1-7 7"/>',
}


@lru_cache(maxsize=len(ART))
def renderer(icon):
    glow = theme.WEATHER_SUN_GLOW if icon == "sun" else theme.WEATHER_SKY_GLOW
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" width="64" height="64">
    <defs>
      <linearGradient id="ice" x2="0.3" y2="1">
        <stop stop-color="{theme.WHITE}"/><stop offset=".55" stop-color="{theme.WEATHER_ICE}"/>
        <stop offset="1" stop-color="{theme.WEATHER_CLOUD}"/></linearGradient>
      <linearGradient id="gold" x2=".3" y2="1">
        <stop stop-color="{theme.WEATHER_SUNLIGHT}"/><stop offset="1" stop-color="{theme.WEATHER_SUNSET}"/></linearGradient>
      <linearGradient id="blue" x2=".3" y2="1">
        <stop stop-color="{theme.WEATHER_WATER}"/><stop offset="1" stop-color="{theme.WEATHER_OCEAN}"/></linearGradient>
      <radialGradient id="glow"><stop stop-color="{glow}" stop-opacity=".44"/>
        <stop offset="1" stop-color="{glow}" stop-opacity="0"/></radialGradient>
    </defs>
    <circle cx="32" cy="32" r="32" fill="url(#glow)"/>
    <g fill="none" stroke-linecap="round" stroke-linejoin="round">{ART[icon]}</g></svg>"""
    return QSvgRenderer(svg.encode())
