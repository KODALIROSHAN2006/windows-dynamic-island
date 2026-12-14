# Dynamic Island

**A compact Windows music player, timer and file shelf that stays at the top of your screen.** Follow a song line by line, change tracks without switching windows, or drop a file onto the island for later.

![Expanded player with Night Drive artwork, synchronized lyrics, seek bar and media controls](docs/images/MediaBig.png)

**Version 1** · Windows x64 · Python 3.13 · PySide6 · [MIT](LICENSE) · [Verification and limits](PARITY.md)

## Install

**[Download Windows installer](https://github.com/KODALIROSHAN2006/windows-dynamic-island/releases/download/v1.2.1/DynamicIslandPython-1.2.1-windows-x64-setup.exe)** | [Portable ZIP](https://github.com/KODALIROSHAN2006/windows-dynamic-island/releases/download/v1.2.1/DynamicIslandPython-1.2.1-windows-x64-portable.zip) | [Standalone EXE](https://github.com/KODALIROSHAN2006/windows-dynamic-island/releases/download/v1.2.1/DynamicIslandPython.exe) | [SHA-256 checksums](https://github.com/KODALIROSHAN2006/windows-dynamic-island/releases/download/v1.2.1/SHA256SUMS.txt)

[Release notes](https://github.com/KODALIROSHAN2006/windows-dynamic-island/releases/tag/v1.2.1) | [Build from source](#build-from-source)

The shelf automatically saves clipboard content and screenshots locally. Read [Privacy](#privacy) before launching.

1. Quit any other copy of Dynamic Island first. The normal app shares its single-instance lock and Windows profile with the earlier Python edition. Back up that profile before switching versions.
2. Run **DynamicIslandPython-1.2.1-windows-x64-setup.exe** and open **Dynamic Island** from Start. Alternatively, extract the portable ZIP and double-click **DynamicIslandPython.exe**. Both include Python.
3. Right-click the pill for the menu. Open **Settings → Appearance** to adjust size, top gap, equalizer, progress and background. Choose **Lyric transition** for Smooth, Wave or Drum.

![Menu containing Timer, File Shelf, Weather, Screen QR Code, Settings and Quit Island](docs/images/Menu.png)
![Four settings rows including manual Do Not Disturb](docs/images/Settings.png)

## Now Playing

<img src="docs/images/now-playing.png" width="300" alt="Now playing">

Follow synced lyrics and control playback as The Weeknd's *Die For You* plays.

## Everyday controls

| Action | Result |
|---|---|
| Click the pill or pull down | Expand the clock, active player or timer |
| Click the expanded background | Collapse |
| Right-click | Toggle the main menu |
| Middle-click or hold for 400 ms | Quick actions with media, mute, DND and available sliders |
| Scroll down / up over the left half | Raise / lower WMI brightness by two points per notch on supported panels |
| Scroll down / up over the right half | Raise / lower system volume by two points per notch |
| Swipe horizontally / Ctrl + wheel | Skip a track / switch Windows media sessions |
| Click artwork / drag the progress slider | Open the player / seek when supported |
| Arrow keys, Enter, Esc | Navigate controls, activate, go back |
| Right-click → Quit Island | Close the app and its background services |

![Quick panel showing transport actions and two sliders](docs/images/Quick.png)
![Appearance controls for size, top gap and player styling](docs/images/Look.png)

### At a glance

The expanded clock shows the date, weather, battery and Bluetooth audio. Select the city on **Weather** to search by name, or use Windows location. The forecast uses Celsius. Bluetooth status depends on what the active output and Windows device records expose. A disconnected headset can pause the current session and offer Resume. DND is manual. It suppresses event alerts and silences the timer while leaving its finish message visible.

<p align="center">
  <img src="docs/images/IdleBig.png" width="392" alt="Vijayawada at 12:43 PM, 30°C, battery charging at 35% and Bluetooth disconnected"><br><br>
  <img src="docs/images/Weather.png" width="408" alt="Vijayawada weather, partly cloudy, feels like 34°C, with hourly forecasts from noon through 4 PM">
</p>

These design previews show a snapshot of Vijayawada weather from Open-Meteo and the Windows battery reading at capture time. The Bluetooth icon illustrates the disconnected state. The images are static and may differ from the released layout.

### Bluetooth connection

When Windows switches to your earbuds, the pill expands to show the device name and available battery percentage. It returns to the clock or player after 3.6 seconds. The animation uses 81 rendered views of the earbuds. [Artwork credits](CREDITS.md).

![Earbuds turning and settling beside the Connected label and 70% charge](docs/images/pair.gif)

### Tools

- **Timer** has five presets and a 1–99 minute selector. Space pauses or resumes and Esc stops a focused timer. Click, press Enter, Space or Esc to dismiss the finish message. It stops after a minute.
- **File Shelf** keeps ten recent items. Drop files onto the pill. Click to copy, double-click a supported file to open, drag out to share, or remove items individually or with Clear all.
- **Screen QR Code** scans the screens or a selected area locally. A successful scan copies the result. Click its notification to open an HTTP or HTTPS link you trust.
- **Software update** checks the inherited Python release feed. Installation requires a packaged executable and a newer release with the expected asset name, size and SHA-256 digest.

![Running timer with stop, pause and remaining time](docs/images/TimerBig.png)

The Bluetooth animation uses a simulated connection and the app’s notification renderer.

## Privacy

The shelf automatically captures copied files, images and text, plus screenshots from detected folders. It polls clipboard changes every 800 ms. It skips privacy-marked clipboard entries, its own writes and common credential patterns. Those heuristics can miss sensitive data. DND does **not** disable collection. Quit before copying sensitive material. Clear the shelf to remove its cached copies. Original files stay in place.

Preferences, shelf text, its backup and cached files are stored locally without app-level encryption under `%LOCALAPPDATA%\DynamicIslandPython`. The portable version uses the same folder. The old path-only shelf is not imported.

The app reads Windows playback, output, battery, connectivity and device-use state. WASAPI loopback samples drive the spectrum and are discarded. The app does not record microphone or camera content. Song metadata goes to six lyric services. City searches and forecast coordinates can go to Open-Meteo. Update checks contact GitHub. See [credits and usage terms](CREDITS.md).

## Build from source

Use PowerShell, 64-bit Python 3.13 and Inno Setup 6 for the installer.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt -r requirements-dev.txt -c constraints-win64.txt
.\.venv\Scripts\python.exe main.py
```

For isolated previews, use `main.py --view MediaBig` or `main.py --headset 70 --gadget Earbuds`. The development trigger `main.py --test-timer=15` runs a real alarm. Ctrl+Alt+T works in the focused source app.

```powershell
.\.venv\Scripts\ruff.exe check .
.\.venv\Scripts\python.exe -m mypy island main.py timer_dev.py tests
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe main.py --smoke-test
.\.venv\Scripts\python.exe build.py
.\package.ps1 -UseExistingBuild -Compiler "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe"
```

For a clean build and packaging in one command, omit `-UseExistingBuild`. Pass your actual compiler path if installed elsewhere. For each artifact, substitute its path in `certutil -hashfile dist\DynamicIslandPython.exe SHA256` and compare against `dist\SHA256SUMS.txt`.

## Architecture and troubleshooting

Qt paints the overlay and controls in `window.py`, `components.py` and `screens.py`. The engine delivers worker results on the GUI thread. WinRT supplies media sessions and device information. Pycaw controls system and application audio. The shelf serializes writes, and the lyric clock interpolates between playback reports.

If the island does not launch, check for an existing instance. For missing lyrics, check the session metadata and availability of synchronized lyrics. If drag-and-drop fails, use the same normal user privilege level for Explorer and the app. A missing brightness control indicates that Windows did not expose an active WMI panel.

[Baseline audit](AUDIT.md) · [Change history](CHANGELOG.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md)

Independent Python port with English localization. Original interaction design by [mihailkotovski](https://github.com/mihailkotovski/DynamicIsland). [Lucide license and attribution](LUCIDE-LICENSE.txt).
