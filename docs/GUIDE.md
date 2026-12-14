# DynamicIslandPython user guide

[Download the v1.0 Windows x64 installer](https://github.com/KODALIROSHAN2006/windows-dynamic-island/releases/download/v1.0/DynamicIslandPython-v1.0-windows-x64-setup.exe). Python is included. The Start menu shortcut is named **Dynamic Island**.

Read [Privacy](#privacy) before launching. If you already use the app, quit it and back up `%LOCALAPPDATA%\DynamicIslandPython` before installing. Only one normal instance runs per Windows session.

## Verify your download

Open PowerShell in the folder containing the installer and run this command.

```powershell
certutil -hashfile .\DynamicIslandPython-v1.0-windows-x64-setup.exe SHA256
```

Compare the result with the full SHA-256 value under **Verify the installer** on the [v1.0 release page](https://github.com/KODALIROSHAN2006/windows-dynamic-island/releases/tag/v1.0). If the values differ, discard the download.

## Install and update

Run the verified installer, then open **Dynamic Island** from Start.

**Original v1.0 installation** — Download the refreshed installer above, verify its checksum, quit the island and install into the same folder. This one-time manual step is necessary because both downloads share the same release tag.

**Checking for updates** — Open **Settings → Software update**. With v1.0 as the latest release, the refreshed app shows **Up to date** and **1.0**. When a newer release is available, choose **Update and restart**. The app verifies the download size and SHA-256 before opening setup. Complete the wizard and select **Launch Dynamic Island**. If the check fails, use [GitHub Releases](https://github.com/KODALIROSHAN2006/windows-dynamic-island/releases/latest).

**Running from source** — You can check for updates. Update your checkout manually to get new code.

## Personalize the island

Right-click the pill and select **Settings**. Open **Appearance** to change island size, top gap, equalizer, progress style and player background. **Lyric transition** offers Smooth, Wave and Drum.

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

![Quick panel showing transport actions and two sliders](images/Quick.png)
![Appearance controls for size, top gap and player styling](images/Look.png)

### At a glance

The expanded clock shows the date, weather, battery and Bluetooth audio. Select the city on **Weather** to search by name, or use Windows location. The forecast uses Celsius. Bluetooth status depends on what the active output and Windows device records expose. A disconnected headset can pause the current session and offer Resume. DND is manual. It suppresses event alerts and silences the timer while leaving its finish message visible.

<p align="center">
  <img src="images/IdleBig.png" width="392" alt="Vijayawada at 12:43 PM, 30°C, battery charging at 35% and Bluetooth disconnected"><br><br>
  <img src="images/Weather.png" width="408" alt="Vijayawada weather, partly cloudy, feels like 34°C, with hourly forecasts from noon through 4 PM">
</p>

These design previews show a snapshot of Vijayawada weather from Open-Meteo and the Windows battery reading at capture time. The Bluetooth icon illustrates the disconnected state. The images are static and may differ from the released layout.

### Bluetooth connection

When Windows switches to your earbuds, the pill expands to show the device name and available battery percentage. It returns to the clock or player after 3.6 seconds. The animation uses 81 rendered views of the earbuds. [Artwork credits](../CREDITS.md).

![Earbuds turning and settling beside the Connected label and 70% charge](images/pair.gif)

### Tools

- **Timer** has five presets and a 1–99 minute selector. Space pauses or resumes and Esc stops a focused timer. Click, press Enter, Space or Esc to dismiss the finish message. It stops after a minute.
- **File Shelf** keeps ten recent items. Drop files onto the pill. Click to copy, double-click a supported file to open, drag out to share, or remove items individually or with Clear all.
- **Screen QR Code** scans the screens or a selected area locally. A successful scan copies the result. Click its notification to open an HTTP or HTTPS link you trust.

![Running timer with stop, pause and remaining time](images/TimerBig.png)

## Privacy

The shelf automatically captures copied files, images and text, plus screenshots from detected folders. It polls clipboard changes every 800 ms. It skips privacy-marked clipboard entries, its own writes and common credential patterns. Those heuristics can miss sensitive data. DND does **not** disable collection. Quit before copying sensitive material. Clear the shelf to remove its cached copies. Original files stay in place.

Preferences, shelf text, its backup and cached files are stored locally without app-level encryption under `%LOCALAPPDATA%\DynamicIslandPython`.

The app reads Windows playback, output, battery, connectivity and device-use state. WASAPI loopback samples drive the spectrum and are discarded. The app does not record microphone or camera content. Song metadata goes to six lyric services. City searches and forecast coordinates can go to Open-Meteo. Update checks contact GitHub. See [credits and usage terms](../CREDITS.md).

## Troubleshooting

| Symptom | What to check |
|---|---|
| Nothing opens | Look at the top of the primary screen and check for an existing instance. |
| No lyrics | Check that the player exposes track and artist metadata. Some songs have no matching synced lyrics. |
| Missing brightness slider | Windows must report an active WMI brightness panel. External monitors may lack this interface. |
| Dragging files fails | Run Explorer and Dynamic Island at the same normal privilege level. |
| Missing battery percentage | Some Bluetooth devices expose a name without a battery reading. |
| Weather unavailable | Check connectivity and select a city manually if Windows location is disabled. |

[Back to the project](../README.md) · [Known limitations](VERIFICATION.md)
