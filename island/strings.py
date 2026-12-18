"""Display copy. Media, place names, filenames and user text retain their spelling."""

PRODUCT = "Windows Dynamic Island"
TITLE = "Windows Dynamic Island"
MENU = {
    "TimerSet": ("Timer", "hourglass"),
    "Shelf": ("File Shelf", "layers"),
    "Weather": ("Weather", "cloud-sun"),
    "Qr": ("Screen QR Code", "scan-line"),
    "Tools": ("Workspace", "folder-open"),
    "Settings": ("Settings", "sliders-horizontal"),
    "Quit": ("Quit Island", "log-out"),
}
LABELS = {key: row[0] for key, row in MENU.items()}
LABELS.update(
    Look="Appearance",
    Transition="Lyric transition",
    Update="Software update",
    Place="Choose a city",
    dnd="Do Not Disturb",
    scale="Island size",
    gap="Top gap",
    bars="Equalizer",
    progress="Progress style",
    background="Player background",
    Back="Back",
    Next="Next",
    Previous="Previous",
    Play="Play",
    Pause="Pause",
    Mute="Mute",
    Unmute="Unmute",
    Menu="Menu",
    Volume="Volume",
    Brightness="Brightness",
    Stop="Stop timer",
    Start="Start",
    Add="Add a minute",
    Subtract="Subtract a minute",
    Resume="Resume",
    Connected="Connected",
    Disconnected="Headset disconnected",
    Low="Low battery",
    Full="Battery full, unplug",
    Power="Charging",
    Battery="On battery",
    Empty="Drop files here",
    Clear="Clear all",
    Remove="Remove",
    ShelfError="Could not update the shelf",
    Search="Type a city name",
    NoMatch="No matching places",
    Automatic="Use Windows location",
    Location="Windows location settings",
    Forecast="Forecast unavailable",
    Waiting="Getting the forecast…",
    Screen="All screens",
    Region="Select area",
    Capture="Screen capture failed",
    Decoder="QR decoder missing",
    Decode="QR decoder failed",
    Copied="QR code copied",
    NoCode="No QR code found",
    Finish="Time’s up",
    Dismiss="Click to dismiss",
    Try="Check again",
    Latest="Up to date",
    Upgrade="Update and restart",
    Available="New version available",
    Download="Downloading",
    Failed="Update failed",
    Open="Open media app",
    Media="Media control unavailable",
    Audio="Volume control unavailable",
    Changed="Audio output changed",
    Network="Network notifications",
    VPN="VPN connected",
    VPNoff="VPN disconnected",
    Source="Media source",
    On="DND on",
    Off="DND off",
    Seek="Track progress",
    Wind="Wind",
    Feels="Feels like",
    Offline="Offline",
    Check="Checking for updates…",
    Saving="Could not save settings",
    Text="Text",
    Clip="Clipboard.png",
    Wifi="Wi-Fi",
    Mobile="Mobile",
    Ethernet="Ethernet",
    Local="Automatic location",
    Error="Unavailable",
)
OPTIONS = {
    "bars": ("Bars", "Dots"),
    "progress": tuple(
        f"{a} · {b}"
        for a in ("Lyrics", "Continuous")
        for b in ("Magnifier", "Lift", "Wave")
    ),
    "background": ("Glow", "Matrix", "Stars", "Matrix + Stars"),
    "transition": ("Smooth", "Wave", "Drum"),
}
SKY = {
    "sun": "Clear",
    "moon": "Clear",
    "cloud-sun": "Cloudy",
    "cloud-moon": "Cloudy",
    "cloud": "Overcast",
    "cloud-rain": "Rain",
    "cloud-drizzle": "Rain",
    "snowflake": "Snow",
    "cloud-lightning": "Storm",
    "cloud-fog": "Fog",
    "wind": "Wind",
}

LABELS["WiFi"] = "Wi-Fi"
LABELS["Mobile"] = "Mobile"
LABELS["Ethernet"] = "Ethernet"
LABELS["Offline"] = "Offline"
LABELS["Text"] = "Text"
LABELS["Clipboardpng"] = "Clipboard.png"
LABELS["AM"] = "AM"
LABELS["PM"] = "PM"
LABELS["NightDrive"] = "Night Drive"
LABELS["Demosession"] = "Demo session"
LABELS["Streetlightsalongtheriver"] = "Streetlights along the river"
LABELS["Thecityrollsquietlyby"] = "The city rolls quietly by"
LABELS["Onemoremilebeforethebridge"] = "One more mile before the bridge"
LABELS["Vijayawada"] = "Vijayawada"
LABELS["India"] = "India"
LABELS["Startacountdowninseconds"] = "Start a countdown in seconds"
