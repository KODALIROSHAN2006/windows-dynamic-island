# Using Dynamic Island

[Download the latest version](https://github.com/KODALIROSHAN2006/windows-dynamic-island/releases/latest) for 64-bit Windows. The installer adds a Start menu shortcut. The portable ZIP runs from the extracted folder. Both save data under your Windows account.

**Before starting**, read [Privacy](#privacy). To upgrade, quit the running copy and back up `%LOCALAPPDATA%\DynamicIslandPython`. Only one normal instance runs per Windows session.

## Verify your download

Download `SHA256SUMS.txt` from the same release. In PowerShell, run the following from your downloads folder, substituting your filename if needed.

```powershell
certutil -hashfile .\DynamicIslandPython.exe SHA256
```

Compare the complete result with the entry for that file. If it differs, discard the download.

## Personalize the island

Right-click the pill and select **Settings**. Under **Appearance**, set island size, top gap, equalizer, progress style and player background. **Lyric transition** offers Smooth, Wave and Drum. Select **Software update** to check for a newer packaged version.

![Settings with manual Do Not Disturb, Appearance, Lyric transition and Software update](images/Settings.png)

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
- **Software update** checks the GitHub release feed. Installation requires a packaged executable and a newer release with the expected asset name, size and SHA-256 digest.

![Running timer with stop, pause and remaining time](images/TimerBig.png)



## Privacy

The shelf automatically captures copied files, images and text, plus screenshots from detected folders. It polls clipboard changes every 800 ms. It skips privacy-marked clipboard entries, its own writes and common credential patterns. Those heuristics can miss sensitive data. DND does **not** disable collection. Quit before copying sensitive material. Clear the shelf to remove its cached copies. Original files stay in place.

Preferences, shelf text, its backup and cached files are stored locally without app-level encryption under `%LOCALAPPDATA%\DynamicIslandPython`. The portable version uses the same folder. The old path-only shelf is not imported.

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
