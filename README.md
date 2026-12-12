# Dynamic Island for Windows · Python edition

![Dynamic Island for Windows wordmark](docs/images/wordmark.svg)

A top-center Windows overlay that expands into a clock, media player, timer or OBS recording controller. Right-click the pill to open the file shelf, scan an on-screen QR code, check the weather or change its appearance. This is an English-localized Python port of mihailkotovski’s DynamicIsland 1.28.0. [Original project](https://github.com/mihailkotovski/DynamicIsland) · [Credits and license findings](CREDITS.md)

## Run on Windows

![Expanded Python player with demo artwork, synchronized lyrics, seek bar and playback controls](player-preview.png)

![Python 3.13](https://img.shields.io/badge/Python-3.13-blue) ![Windows x64](https://img.shields.io/badge/Windows-x64-0078d4)

### Install on Windows x64

1. Download the [1.0.0 installer](https://github.com/KODALIROSHAN2006/windows-dynamic-island/releases/download/v1.0.0/DynamicIslandPython-1.0.0-windows-x64-setup.exe).
2. Open it, keep the suggested per-user folder and click **Next**, highlighted below. Click **Install**, then **Finish** to launch. The installer is unsigned. Check its SHA-256 against the [release checksums](https://github.com/KODALIROSHAN2006/windows-dynamic-island/releases/download/v1.0.0/SHA256SUMS.txt).
3. For a portable copy, download the [portable ZIP](https://github.com/KODALIROSHAN2006/windows-dynamic-island/releases/download/v1.0.0/DynamicIslandPython-1.0.0-windows-x64-portable.zip), right-click it, choose **Extract All**, and open the executable inside.

![Actual installer with Next highlighted and the account name redacted](docs/images/installer.png)

### Try the island

The installer places the app in your Windows user profile and adds **Dynamic Island** to Start. The portable ZIP can be extracted into a folder of your choice. Double-click **DynamicIslandPython.exe** there. Both editions save preferences under your Windows account.

![Clicking the live island to expand and collapse the clock](docs/images/expand-collapse.gif)

| Right-click the island | Open Settings | Open Appearance |
| --- | --- | --- |
| ![Live menu](docs/images/menu.png) | ![Live settings panel](docs/images/settings.png) | ![Live appearance controls](docs/images/look.png) |
| Choose a timer, recording controller, file shelf, weather or QR capture. | Toggle lyrics, app volume, notifications, fullscreen hiding and sign-in startup. | Adjust size and top gap, preview player backgrounds, or choose an accent. |

Open `dist\DynamicIslandPython.exe` to use the packaged application. To run from source, open PowerShell in this directory with **64-bit Python 3.13** installed.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt -c constraints-win64.txt
.\.venv\Scripts\python.exe main.py
```

Click or pull down to expand. Click the background to collapse. Scroll over the pill to adjust volume, swipe sideways to skip tracks, and use Ctrl+wheel to switch media sessions. Middle-click hides the island for five seconds. To exit, right-click and choose **Quit island**.

## Demonstrate and build

| Feature | How to use it |
| --- | --- |
| Media and lyrics | Play a track in a Windows media-session app. Expand the island for playback, seeking and artwork. Click the artwork to return to the player. Enable Lyrics in Settings and open Lyric settings to choose sources and cursor behavior. |
| Timer | Right-click, choose Timer, select a preset or adjust the minutes, then press Start. Open the timer or its activity bubble to pause, resume or stop it. |
| OBS recording | Enable the local WebSocket server in OBS Studio. Open OBS recording from the island menu. Start, pause and stop a recording there, then click the saved recording notice to open its folder. |
| File shelf | Drop files onto the shelf or add them with the plus button. Click a tile to open it or drag it to another window to copy. Removing a tile preserves the original file. |
| Weather | Open Weather, click the location name and select a city. English suggestions start with the first letter. Selecting a place saves its displayed name and coordinates. |
| Screen QR code | Choose All screens or Select area. For a region, drag a rectangle around the code. Escape cancels. A successful scan copies the decoded text. Click an HTTP or HTTPS notice to open its link. |
| Notifications and appearance | The compact island shows supported audio, power, headset, network and focus changes. Use Settings for notification switches. Appearance controls size, gap, accent and player effects. |
| Updates | Open Settings and select Software update. A newer published release offers Update and restart. The app checks the asset digest before replacing its executable. |

```powershell
.\.venv\Scripts\python.exe main.py --view MediaBig
.\.venv\Scripts\python.exe main.py --timer 15
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe tests\verify_location.py
.\.venv\Scripts\python.exe build.py
$check = Start-Process .\dist\DynamicIslandPython.exe -ArgumentList '--smoke-test' -PassThru -Wait
$check.ExitCode
.\.venv\Scripts\python.exe tests\verify_executable.py
```

Run each demo separately. The first shows sample artwork and synchronized lines offline. The second starts a real countdown when the normal application is closed. The unit and Qt interaction tests work offline. The two-process location check contacts Open-Meteo. The packaged smoke test returns zero on success. Close any running normal instance before running the final executable test. It opens and closes a visible island with a temporary profile. Build output is a single x64 executable containing the interpreter, Qt, Windows bindings and city index.

## Implementation

- **Overlay and interaction.** PySide6 paints the pill, artwork, spectrum, lyrics, settings and activity bubbles on a frameless window. Drawing and pointer hit testing use the same logical coordinates. Separate spring calculations animate width and height. The city picker uses a real Qt text field.
- **Windows services.** WinRT reads media sessions, location and connectivity. Core Audio controls volume, WASAPI loopback feeds the spectrum, and a local OBS WebSocket connection controls recording. File drops carry shell URLs. QR scanning decodes a screen or selected region locally.
- **English locations.** A bundled GeoNames index supplies suggestions from the first letter. Open-Meteo adds localized place and region fields for longer input. A revision number prevents a delayed reply from replacing a newer list. Selecting a city saves its displayed name, region, provider ID and coordinates. Media titles, lyrics, filenames and the text being typed keep their original spelling.
- **Storage and updates.** Preferences and shelf paths use atomic JSON writes under `%LOCALAPPDATA%\DynamicIslandPython\preferences.json`. Startup uses a dedicated per-user Run entry. The default release feed is KODALIROSHAN2006/windows-dynamic-island. Maintainers can override it with `ISLAND_RELEASE_REPO`. Updates require a versioned release with a `DynamicIslandPython.exe` asset and SHA-256 digest.

The full mode inventory, verification results and remaining fidelity differences are in the [parity checklist](PARITY.md).

For native integration checks, run the following commands from the project directory. The QR test temporarily covers the connected displays with test cards. The spectrum test plays a quiet, one-second tone. The updater test uses disposable executable copies and a local release fixture.

```powershell
.\.venv\Scripts\python.exe tests\verify_screen_qr.py
.\.venv\Scripts\python.exe tests\verify_spectrum.py
.\.venv\Scripts\python.exe tests\verify_update.py
```

To verify the standalone build, close the running island and run 	ests\verify_packaged_pages.py with the project interpreter. It clicks through Menu, Settings and Appearance, scans a QR card, checks the copied payload, then restores the clipboard. Diagnostic tracebacks for capture or decoding failures are written to %TEMP%\DynamicIslandPython.log.

The OBS acceptance test takes the official OBS Studio 32.2.2 Windows x64 ZIP as its argument, verifies its digest, and runs a temporary portable instance with a synthetic color scene. [OBS 32.2.2 release](https://github.com/obsproject/obs-studio/releases/tag/32.2.2)

```powershell
.\.venv\Scripts\python.exe tests\verify_obs.py "$env:USERPROFILE\Downloads\OBS-Studio-32.2.2-Windows-x64.zip"
```

## Distribution builds

Use Windows x64, the constrained virtual environment above and Inno Setup 6. Close the running workspace copy before building. From the project root, run:

```powershell
.\package.ps1 -Compiler "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe"
Get-Content .\dist\SHA256SUMS.txt
```

Pass the actual compiler path if Inno Setup was installed system-wide. The script produces the standalone executable, versioned installer and portable ZIP in `dist`. Compare a downloaded file's SHA-256 with the release checksum using `Get-FileHash .\filename.exe`. The build instructions reproduce the packaging procedure; binary identity across machines has not been verified.

## Troubleshooting

- **The island disappears in a game or presentation.** Leave fullscreen, open Settings and review **Hide in fullscreen**.
- **Weather has the wrong city.** In Weather, click the current location, type a city name and select a suggestion. Manual selection works without Windows location permission.
- **Recording controls say “Waiting for OBS Studio.”** Open the OBS WebSocket server settings under Tools and enable the local server.
- **Screen QR finds nothing.** Enlarge the code and try **Select area**. Capture and decoder exceptions are written to `%TEMP%\DynamicIslandPython.log`.

Read the [changelog](CHANGELOG.md), [contribution guide](CONTRIBUTING.md) and [distribution credits](CREDITS.md) for release scope, verification expectations and licensing.

**Résumé bullet** — Ported a C# Windows desktop overlay to Python and PySide6, integrated native media and audio services, and tested English city autocomplete against delayed responses and application restarts.
