# Windows Dynamic Island

Control music, follow synced lyrics and drop files for later, all from a small pill at the top of your Windows desktop.

[![Windows build](https://github.com/KODALIROSHAN2006/windows-dynamic-island/actions/workflows/windows.yml/badge.svg?branch=main)](https://github.com/KODALIROSHAN2006/windows-dynamic-island/actions/workflows/windows.yml) &nbsp; [v1.0](https://github.com/KODALIROSHAN2006/windows-dynamic-island/releases/latest) &nbsp; · &nbsp; Windows x64 &nbsp; · &nbsp; [MIT](LICENSE)

**[Download the Windows x64 installer](https://github.com/KODALIROSHAN2006/windows-dynamic-island/releases/download/v1.0/DynamicIslandPython-v1.0-windows-x64-setup.exe)** · [Release notes and SHA-256](https://github.com/KODALIROSHAN2006/windows-dynamic-island/releases/tag/v1.0)

Python is included.

Installer SHA-256 · `9874c8d1d187f96b73f8e195fd6d6446bdab0b06194863ad81cebd82493bf61f`

[Verify the installer](docs/GUIDE.md#verify-your-download) before running it.

> **Privacy** — File Shelf automatically saves recent clipboard items and screenshots on your PC. [See what it stores and how to clear it](docs/GUIDE.md#privacy).

## Workspace in the development build

Right-click the island and choose **Workspace**, or press **Ctrl+K** while the island has focus. Search your notes and File Shelf together, schedule a reminder or start a 25-minute focus session. The System tab shows live CPU and memory use and switches between light and dark.

<p align="center">
  <img src="docs/images/workspace.png" width="46%" alt="Study planner in dark mode">
  <img src="docs/images/light.png" width="46%" alt="Study planner in light mode">
</p>

These are Qt renders from the current source. The **v1.0 installer** above predates Workspace. Follow the [source setup](CONTRIBUTING.md#build-from-source) to try it. [Workspace and Gemini guide](docs/GUIDE.md#workspace) covers storage, shortcuts and optional API access.

## Now Playing

<p align="center">
  <img src="docs/images/now-playing.png" width="300" alt="Now playing">
</p>
<p align="center"><em>Follow synced lyrics and control playback while listening to “Die For You” by The Weeknd.</em></p>

Click the pill to see album art, lyrics and playback controls. Drag the progress bar to seek, or use **Ctrl + scroll** to switch between Windows media sessions. Available controls and lyrics depend on the player and track.

## Get started

1. Quit any running copy, run the installer and open **Dynamic Island** from the Windows Start menu.
2. Start a song in a player that supports Windows media controls. Click the pill to expand it.
3. Right-click for the menu. Choose **Settings → Appearance** to adjust the size, top gap, equalizer and player background.

**Updates** — Open **Settings → Software update** to check for newer releases. If you installed the original v1.0 build, [reinstall once](docs/GUIDE.md#install-and-update) to get the corrected updater.

<p align="center">
  <img src="docs/images/Menu.png" width="255" alt="Main menu with Timer, File Shelf, Weather, Screen QR Code, Settings and Quit Island">
  &nbsp;
  <img src="docs/images/Quick.png" width="300" alt="Quick controls for playback, mute, Do Not Disturb, brightness and volume">
</p>

| To do this | Use this gesture |
|---|---|
| Open quick controls | Middle-click or hold for 400 ms |
| Adjust brightness or volume | Scroll on the left or right half respectively. Down raises the level. |
| Skip tracks | Swipe sideways |
| Save a file for later | Drop it onto the island |
| Close the app | Right-click → Quit Island |

## Bluetooth

<p align="center">
  <img src="docs/images/pair.gif" width="320" alt="Earbuds rotate into view beside a Connected message and a 70% battery reading">
</p>

The island briefly shows the connected device and its charge when Windows provides it. Disconnecting during playback can pause the track and offer **Resume**. The animation above uses the app’s renderer with a simulated connection. [Artwork credits](CREDITS.md)

## More than music

| Feature | What you can do |
|---|---|
| File Shelf | Copy or drag out any of the ten most recent items. Remove individual entries or clear the shelf. |
| Timer | Choose a preset or set 1–99 minutes. Watch the countdown ring from the collapsed pill. |
| Weather | Search for a city and see the temperature, wind and five hourly forecasts. |
| Screen QR Code | Scan a selected area or all screens locally and copy the result. |
| Do Not Disturb | Silence notifications and the alarm while keeping the visual timer alert. |

<p align="center">
  <img src="docs/images/IdleBig.png" width="315" alt="Vijayawada clock preview showing battery and disconnected Bluetooth">
  &nbsp;
  <img src="docs/images/Weather.png" width="326" alt="Daytime forecast design preview for Vijayawada">
</p>

The Vijayawada cards are static design previews. The released layout can differ. [User guide and troubleshooting](docs/GUIDE.md) · [What’s included](CHANGELOG.md) · [Report a bug](https://github.com/KODALIROSHAN2006/windows-dynamic-island/issues/new/choose)

## How it works

The Python 3.13 app draws the overlay with PySide6. WinRT reads playback sessions, Core Audio controls volume and a monotonic clock keeps lyrics moving between player reports. A single worker serializes shelf imports so simultaneous drops and clipboard events share one history.

[Build and contribute](CONTRIBUTING.md) · [Architecture](docs/ARCHITECTURE.md) · [Verification and limitations](docs/VERIFICATION.md) · [Security](SECURITY.md)

An independent Python port with English localization, based on [mihailkotovski’s DynamicIsland](https://github.com/mihailkotovski/DynamicIsland). The [MIT license](LICENSE) covers the Python contributions. [Third-party code, data and artwork](CREDITS.md) retain their respective terms.
