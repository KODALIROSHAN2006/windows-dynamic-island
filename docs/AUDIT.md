# Dynamic Island for Windows · baseline audit

This historical inventory describes the original rebuild. See [current verification](VERIFICATION.md) for subsequent changes.

The only reference is the read-only export of v1.1.0 (9b30b8b). Paths below refer to that tree. The brief defines the new behavior. No later branch or C# archive is a reference for this rebuild.

## Identity and tooling

- installer.iss and island/__init__.py identify Dynamic Island for Windows, 1.1.0. LICENSE names Dynamic Island Python contributors, copyright 2026, MIT. CREDITS.md credits mihailkotovski for the original interaction design. TODO — no separate individual Python author identified. Do not attribute the port to the upstream author.
- README.md, requirements.txt, constraints-win64.txt and build.py specify x64 Python 3.13, PySide6 Essentials and Qt painting. Run python main.py, python -m unittest discover -s tests -v and python build.py. main.py has --timer, --headset, --gadget, --view, --smoke-test and internal --finish-update. DynamicIslandPython.spec bundles data, WinRT libraries and license notices. package.ps1 calls Inno Setup 6, creates a portable ZIP and SHA256SUMS.txt. .github/workflows/windows.yml stages draft releases for version tags.
- island/releases.py looks up KODALIROSHAN2006/windows-dynamic-island (ISLAND_RELEASE_REPO override). It checks semantic version, GitHub download path, DynamicIslandPython.exe and SHA-256, stages the update, waits for exit, replaces and restarts. Updates require a packaged EXE. TODO — no new repository address supplied. Preserve the old links without claiming a new release exists.

## Behavior inventory

All views are sized in island/overlay.py SIZES and drawn by island/views.py, paint.py and overlay.py. The literal inventory contains the exact labels and formats, including non-UI constants. The source index records every function and event handler by line.

| Views | Behavior and implementation |
|---|---|
| Idle, IdleBig | views.clock shows a compact clock, expanded date, weather, charge and headset. overlay.resolve, open_main, shell_outline, layout_window and tick select content, animate pill size, position at the top and display secondary activity bubbles. |
| Media, MediaBig, Toast | views.player and overlay.read_media show title, artist, artwork, skip, toggle, progress seek and hover previews. Click artwork to open the source. windows.Media uses WinRT transport sessions, metadata, timeline, artwork and session cycling. windows.spectrum samples WASAPI loopback for animated bands. |
| Lyrics | views.lyric_settings, motion.py and overlay.current_lyric render compact and three-line progress, Smooth/Wave/Drum transitions, per-letter movement and optional cursor column/line. lyrics.lookup tries LRCLIB, Deezer, NetEase, QQ Music, Kugou and Paxsenix sequentially in source order when enabled, with a track cache. Last enabled source cannot be disabled. Defaults omit Paxsenix. |
| TimerSet, Timer, TimerBig | views.timer and model.py provide 1–99 minutes, pause/resume, stop, compact countdown, ring, urgent last ten seconds, finish sound and dismissal. |
| Menu, Settings, Look | views.menu, settings, appearance and overlay.change manage navigation, booleans, scale 85–130%, gap 0–24, Bars/Dots, Continuous/Lyrics, Magnifier/Lift/Wave, Glow/Matrix/Stars/Matrix + Stars, transition, hover and accent. Windows startup comes from the registry rather than JSON. |
| Weather, Place | weather.py combines GeoNames city aliases with Open-Meteo English search, preserves selected name, region, ID and coordinates, and requests Windows location if needed. overlay.find_places rejects stale results. Forecast includes Celsius, apparent temperature, wind and five hours with 15-minute refresh. |
| Shelf | views.shelf and overlay file handlers accept picker paths and local drops, keep references, show shell thumbnails and count, copy, open, remove and drag out. |
| Qr, Notice | qr.py and overlay.scan hide the widget for screen/region capture, decode locally with zxing-cpp, copy and offer HTTP(S) launch. Escape cancels the region selector. Generic notices carry title, detail and optional action. |
| Volume, Charge, Focus | windows.status checks Wi-Fi/mobile/Ethernet, VPN, battery and Windows quiet state. overlay.poll reads audio at 200 ms, system at 3 s and fullscreen at 500 ms. windows.adjust_volume writes player sessions or master volume via pycaw. |
| Headset | windows.headset enumerates present WinRT devices every 30 s, matches a device name in the output and unboxes battery property {104EA319-6EE2-4701-BD47-8DDBF425BBE5} 2. overlay.on_headset notifies on first match or crossing 20/10. views.notice draws a speaker, buds or headphones at x=39, y=32−20 exp(−9t), angle=26 cos(15t) exp(−4t) degrees, bar fills over 1/3 s, low at ≤20%, duration 3 s. No sprite assets in this tag. |
| Update, Loading | overlay.py and releases.py handle release checks, notes, installation progress and loading states. |

Gestures in overlay.py include click to expand/collapse, pointer-leave timeout, pull 42 px, swipe 40 px or a fast 12 px flick, side swipe for track changes, middle click hides for five seconds, right click toggles menu, wheel adjustment and Ctrl-wheel session switching. Keyboard events navigate panels, search and transport. See the source index for all handlers.

## Data, permissions and problems

The tagged program uses Local\\DynamicIslandPython.SingleInstance, %LOCALAPPDATA%\\DynamicIslandPython\\preferences.json and HKCU Software\\Microsoft\\Windows\\CurrentVersion\\Run value DynamicIslandPython. It uses user-session media and audio, clipboard, files, shell, screen pixels, optional Windows location and network requests for lyrics, weather and updates. No explicit elevation requirement was found. The content index preserves the actual storage, privacy and command statements. TODO — real endpoint availability and driver permissions cannot be determined from source.

Observed defects and risks: windows.headset requires a battery field and a single name substring. Device replacements are missed when the old tuple is still present. The slow poll delays connection feedback. dragEnterEvent changes pages and can recreate the drop target before dropEvent. The old shelf only retains paths. Player volume can fall through to master when no app session matches. Source lookup is serial, lacks common duration validation and overlay polls media once per second. These are code findings, not witnessed hardware failures.

## Conflicts resolved by the brief

Target 1.2.0. Use baseline 1.1.0 pairing geometry and timing, no later sprite sheets. Replace the old visual language, buttons, row separators, rim and accent controls, 24-hour display, badge, five-second hide, cursor lyrics, source switches, old timer and path-only shelf. Move Appearance and Lyric transition into four-row Settings. Combine seek and preview as Progress style. Manual DND replaces automatic quiet-state behavior. Fullscreen hiding, auto-hide and pointer effects are off. All six catalogues run despite the old five-source default. No OCR or global hotkey feature found. Keep startup state as installed rather than inventing a registry default. TODO — Bluetooth latency is not exposed in the tagged implementation. TODO — no separate screenshot references or remote publishing destination supplied.

## Machine-readable evidence

- [Exact literals and authored content](audit/content.json) includes source spelling, location, evaluated plain string values, templates, installer strings, URLs, markdown statements and CLI copy. Old wording is retained here as evidence only.
- [Function index](audit/functions.json) and [file manifest](audit/files.json) enumerate paths, bytes and SHA-256, including every old asset. None of the visual files is reused.

## Stored keys and defaults from island/model.py

- place = None
- shelf = field(default_factory=list)
- weather = True
- network = True
- fullscreen = True
- rim = True
- app_volume = True
- lyrics = True
- effects = True
- parting = True
- cursor = 'Off'
- sources = field(default_factory=lambda: ['LRCLIB', 'Deezer', 'NetEase', 'QQ Music', 'Kugou'])
- scale = 100
- gap = 8
- bars = 'Bars'
- seek = 'Lyrics'
- seek_hover = 'Magnifier'
- background = 'Glow'
- transition = 'Wave'
- hover = 'Disc'
- accent = 'Artwork'
