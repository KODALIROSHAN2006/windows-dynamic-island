from PySide6.QtGui import QColor

BLUE = "#0A84FF"
EARBUD_CHARGE = "#39CF71"
ON = "#30D158"
DANGER = "#FF453A"
AMBER = "#FBBF24"
HOT = "#FF5A32"
BLACK = "#000000"
WHITE = "#FFFFFF"
SECOND = "#B6B6BE"
TERTIARY = "#95959F"
FILL = "#14FFFFFF"
PRESS = "#24FFFFFF"
SHADE = "#73000000"
CARD = "#161618"
ICE = "#85D9FF"
SKY = "#519DFA"
MIST = "#DAEAFD"
DEEP = "#0A263C"
GOLD = "#FFE077"
BAND = "#C9CDD3"
PAD = "#969DA8"
SHELL = "#A4ABB3"
DRIVER = "#30353C"
STEM = "#C4C6CB"
VENT = "#414146"
TRACK = "#424249"
FONTS = ["Segoe UI Variable", "Segoe UI", "sans-serif"]
RADIUS = 28
INSET = 8


KNOB = WHITE
_DARK = (
    BLACK,
    WHITE,
    SECOND,
    TERTIARY,
    FILL,
    PRESS,
    CARD,
    TRACK,
    DEEP,
    BLUE,
    DANGER,
    AMBER,
    HOT,
)
_LIGHT = (
    "#F8F8FA",
    "#151518",
    "#484850",
    "#555560",
    "#10000000",
    "#22000000",
    "#E8E8EE",
    "#AAAAAF",
    "#DBEEFF",
    "#005DBF",
    "#B61A19",
    "#945400",
    "#AC3218",
)


def apply(light: bool) -> None:
    global \
        BLACK, \
        WHITE, \
        SECOND, \
        TERTIARY, \
        FILL, \
        PRESS, \
        CARD, \
        TRACK, \
        DEEP, \
        BLUE, \
        DANGER, \
        AMBER, \
        HOT
    (
        BLACK,
        WHITE,
        SECOND,
        TERTIARY,
        FILL,
        PRESS,
        CARD,
        TRACK,
        DEEP,
        BLUE,
        DANGER,
        AMBER,
        HOT,
    ) = _LIGHT if light else _DARK


def heat(seconds: float) -> str:
    t = max(0.0, min(1.0, 1 - seconds / 10))
    a, b = QColor(AMBER), QColor(HOT)
    return QColor(
        *(
            round(x + (y - x) * t)
            for x, y in zip(
                (a.red(), a.green(), a.blue()),
                (b.red(), b.green(), b.blue()),
                strict=True,
            )
        )
    ).name()
