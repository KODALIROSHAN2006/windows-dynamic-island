"""Dark appearance tokens. QColor uses #AARRGGBB for translucent colors."""

from PySide6.QtGui import QColor, QFont

ACCENT = "#0A84FF"
ON = "#30D158"
OFF = "#52787880"
FILL = "#14FFFFFF"
FILL_STRONG = "#24FFFFFF"
PANEL_RADIUS = 28
INSET = 8
WHITE = "#FFFFFF"
DIM = "#99EBEBF5"
TERTIARY = "#4DEBEBF5"
RED = "#FF453A"
AMBER = "#FF9F0A"
GREEN = "#39CF71"
BLACK = "#000000"
FIELD = "#242428"
INK = "#0A0A0A"
SHADOW = "#20000000"
TIMER_AMBER = "#FBBF24"
URGENT = "#FF5A32"
CHIP = "#1A1A1A"
DIVIDER = "#222222"
# Small blue text needs extra contrast on raised surfaces.
LINK = "#55ACFF"
DANGER_STRONG = "#FF6058"
FAMILIES = ["SF Pro Text", "Segoe UI Variable", "Segoe UI", "sans-serif"]


def font(size: int, bold: bool = False) -> QFont:
    face = QFont()
    face.setFamilies(FAMILIES)
    face.setPixelSize(size)
    face.setWeight(QFont.Weight.DemiBold if bold else QFont.Weight.Normal)
    if size >= 24:
        face.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, -.5)
    return face


def alpha(base: str, opacity: float) -> QColor:
    color = QColor(base)
    color.setAlphaF(min(1., max(0., opacity)))
    return color


def fill(amount: float) -> QColor:
    start = QColor(FILL).alphaF()
    return alpha(WHITE, start + (QColor(FILL_STRONG).alphaF() - start) * amount)


# Weather icons
WEATHER_RAYS = "#FFD779"
WEATHER_STARS = "#FFF0BA"
WEATHER_RAIN = "#54AAFF"
WEATHER_SNOW = "#BCECFF"
WEATHER_FOG = "#ADCADF"
WEATHER_SUN_GLOW = "#FFBB43"
WEATHER_SKY_GLOW = "#70BAFF"
WEATHER_ICE = "#E2F2FF"
WEATHER_CLOUD = "#8BAADA"
WEATHER_SUNLIGHT = "#FFF8A6"
WEATHER_SUNSET = "#FF9B24"
WEATHER_WATER = "#88EDFF"
WEATHER_OCEAN = "#4287FF"

# Demo
DEMO_DUSK = "#243E65"
DEMO_HORIZON = "#62778B"
DEMO_DAWN = "#E7AB77"
DEMO_SUN = "#FFD4A3"
DEMO_SKYLINE = "#263444"

# Gadget
GADGET_SPEAKER = "#A4ABB3"
GADGET_DRIVER = "#30353C"
GADGET_STEM = "#C4C6CB"
GADGET_VENT = "#414146"
GADGET_BAND = "#C9CDD3"
GADGET_PAD = "#969DA8"
GADGET_BATTERY = "#424249"
