# Dynamic Island for Windows

**1.2.0 · Windows x64 · Python 3.13 · PySide6**

Control the current track, check the weather or move a screenshot between apps without leaving the window you’re working in. A small clock expands into a player, a countdown or a temporary shelf at the top of your primary display.

![Expanded player with synchronized lyrics, playback controls and a seek bar](player-preview.png)

[Install a published build](https://github.com/KODALIROSHAN2006/windows-dynamic-island/releases/latest) · [Build this branch](#run-from-source) · [What changed](RELEASE.md) · [Verification](PARITY.md)

## Getting started

On Windows 10 or 11 x64, open the latest release and check its version. Download the x64 setup EXE for a per-user installation, or extract the portable ZIP and run `DynamicIslandPython.exe`. Neither package needs Python. Compare `Get-FileHash .\DynamicIslandPython.exe -Algorithm SHA256` against the release checksums. A source branch may be newer than the published build.

The island starts near the top center of the primary display. Right-click it to open the menu. Select **Quit Island** to exit. The normal app registers for Windows sign-in and keeps its settings between launches.

![Clicking the compact clock to expand and collapse it](docs/images/expand-collapse.gif)

| Gesture | Result |
| --- | --- |
| Click the pill or pull down | Expand the clock, player or active timer |
| Hold still for 400 ms or middle-click | Open Quick Actions |
| Right-click | Open the main menu |
| Repeat the gesture, click outside or press Esc | Close the panel |
| Scroll on the left / right half | Adjust display brightness / system volume. Down raises the level by 2% per notch. Up lowers it. |
| Swipe horizontally during playback | Change tracks |
| Ctrl + wheel | Switch media sessions |
| Arrow keys, Enter and Esc | Navigate, activate and go back |

Brightness needs a WMI-compatible display. The slider is hidden when Windows cannot control the monitor.

| Clock | Quick Actions | Weather |
| --- | --- | --- |
| ![Clock with city, charge and Bluetooth status](docs/images/clock.png) | ![Playback, mute, DND and level controls](docs/images/quick.png) | ![Current weather and hourly forecast](docs/images/weather.png) |

## Everyday use

- **Media** follows Windows media sessions. Expand to seek, adjust player volume or view synchronized lyrics. Track changes briefly show artwork. Disconnecting Bluetooth audio can pause playback. Select Resume to continue.
- **Timer** offers presets, custom minutes and 25/5 Pomodoro cycles. Space pauses or resumes. Esc stops a running timer. The countdown ring follows the deadline. Click, press Enter, Space or Esc to dismiss the alarm. It stops automatically after a minute.
- **File Shelf** keeps the ten most recent items, including up to three pinned cards. Drop a file on the island or copy text, files or an image. Click to copy, double-click a file to open it or drag a card to another app. Clear all offers **Undo clear** for ten seconds. Removing a card leaves the original file untouched.
- **Weather** shows conditions and five hourly forecasts. Choose a city from the English suggestions or use Windows location. The last selected place persists.
- **Screen QR Code** scans the screen or a selected region locally. Esc cancels. Check the decoded address before opening a link.
- **Notifications** include network and power changes, 20% and 10% battery warnings, full charge, audio devices and microphone/camera activity. Do Not Disturb is manual. The timer still finishes visually while its sound and shake are suppressed.

| Main menu | Settings | Appearance |
| --- | --- | --- |
| ![Six main menu actions](docs/images/menu.png) | ![Four Settings rows](docs/images/settings.png) | ![Size, gap, equalizer, progress and background](docs/images/look.png) |

Open **Settings → Appearance** to adjust size, top gap, equalizer, progress style and player background. **Lyric transition** applies Smooth, Wave or Drum immediately. **Software update** checks this repository’s release feed.

![Running timer with progress ring and stop button](docs/images/timer.png)

All previews are captures of the Qt application with local demo data.

## Privacy and storage

The app automatically saves copied text (up to 20,000 characters), images, files and screenshots under `%LOCALAPPDATA%\DynamicIslandPython`. The JSON history, backup and cached files are local and unencrypted. Clipboard exclusion flags and common secret patterns are checked, but detection is imperfect. Quit before copying sensitive data. Clearing the shelf removes its history immediately and releases retained files when undo expires or the app exits. Files in the screenshot folder are separate. A screenshot saved while the app is closed can appear at the next launch.

Weather lookups send a city query or coordinates to Open-Meteo. Lyric searches send track and artist metadata to LRCLIB, Deezer, NetEase, QQ Music, Kugou and Paxsenix. The first valid synchronized match wins. Updates contact GitHub. The shelf and QR scanner do not upload their contents.

## Run from source

Use PowerShell in this repository with 64-bit Python 3.13.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt -c constraints-win64.txt
.\.venv\Scripts\python.exe main.py
```

For an offline demonstration, run `.\.venv\Scripts\python.exe main.py --view MediaBig`. For a short development countdown, use `main.py --test-timer=15` or Ctrl+Alt+T with the island focused. Both test triggers are excluded from packaged builds.

## Test and build

Quit the running island before replacing the EXE.

```powershell
.\.venv\Scripts\python.exe -m pip install ruff==0.17.7 mypy==2.4.1
.\.venv\Scripts\ruff.exe check island tests main.py timer_dev.py import_gadgets.py
.\.venv\Scripts\python.exe -m mypy --ignore-missing-imports island main.py timer_dev.py import_gadgets.py
.\.venv\Scripts\python.exe -m unittest discover -v -s tests
.\.venv\Scripts\python.exe build.py
Start-Process .\dist\DynamicIslandPython.exe -ArgumentList '--smoke-test' -Wait
```

With Inno Setup 6 installed, `.\package.ps1` also builds the installer, portable ZIP and checksums. Use a clean checkout for redistribution. The local optional device sheets must stay out of public builds.

## Implementation

Qt paints the island in logical pixels. The layout, accessibility controls and hit targets share geometry. `island/theme.py` holds visual tokens. `overlay.py` coordinates input, notifications and animation. Windows integrations use WinRT, Core Audio, WMI and the ConsentStore. The single-process shelf passes item IDs through Qt signals and slots, with serialized ingestion, hashing, atomic JSON writes and backup recovery. No web runtime is required.

## Credits

An independently written Python port with English localization inspired by [mihailkotovski’s DynamicIsland](https://github.com/mihailkotovski/DynamicIsland). The Python contributions are [MIT licensed](LICENSE). The interface uses [Lucide](https://lucide.dev/) icons. See [credits and third-party terms](CREDITS.md), [changelog](CHANGELOG.md) and [contribution guidelines](CONTRIBUTING.md).
