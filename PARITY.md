# Reference checklist

Reference build 1.28.0. Both supplied source archives have 122 entries and matching file contents. The current Python edition has 25 named views. The original executable is a separate 93,510,266-byte Windows binary. The Python application has its own settings and installation identity.

| Reference states | Interactions to verify |
| --- | --- |
| Idle, IdleBig | Top-center clock, English date, weather and device levels. Click, pull, flick, leave, collapse, middle-click or hold for Quick Actions, right-click for menu. |
| Media, Toast, MediaBig | Windows media sessions, track change, artwork and palette, skip/play/pause, open source, seek and previews, per-app volume, Ctrl-wheel switching, real output spectrum. |
| Player lyrics | Six parallel catalogues, three selectable transitions in Settings, three synchronized lines and progressive line fill. |
| TimerSet, Timer, TimerBig | 1–99 minutes, pause, resume, stop, progress ring, urgent final ten seconds, audible alarm, secondary bubble. |
| Shelf | Inbound drops, screenshots, file/image and text clipboard capture, ten shared items, thumbnails, outbound copy, open/remove and ten-second undo after clear. |
| Weather, Place | Windows location permission, manual city picker, Celsius/feels-like/wind/five hours, 15-minute refresh and retry. English names during entry and after restart. |
| Qr, Notice | All screens or region capture, cancel, decode, clipboard, open HTTP(S) link. Other notices include audio output, Wi-Fi/Ethernet, VPN. |
| Volume, Brightness, Charge, Headset, Disconnected, Focus, Quick | Master volume/mute HUD, power changes, headset charge and low thresholds, Do Not Disturb. |
| Menu, Settings, Look | Right-click navigation, primary display, fixed startup policy, four settings rows including Appearance, scale, gap, equalizer, progress and lyric styles and player backdrops. |
| Update, Loading | Release discovery, notes, progress, digest, replace/restart. A Python build requires its own release channel. |

Windows integration also includes DPI-aware geometry, single instance, non-activating desktop overlay, clipboard, file association launches and shell thumbnails. See the verification results below for implementation coverage.

## Verification scope for 1.2.0

| Area | Evidence | Limits |
| --- | --- | --- |
| Windows suite | 83 native Qt tests including DND, auto-pause, menus, media timing, controls and QR. | Disposable profiles and simulated events where appropriate. |
| Layout | 25 views × ten sizes from 85 to 130 × two Qt render scales. 500 renders, no paint errors or out-of-bounds control rectangles. | Check physical 100% and 150% displays for pixel-level issues. |
| Timer | A real 15 s run in `tests/verify_timer.py` measured 99.92%, 49.94% and 0% remaining at the checkpoints. Alarm loop submitted 22 ms after deadline. The 10/5/1 s colors matched the expected interpolation. | Checks WinMM submission, waveform fade, shake function and dismissal. Audibility depends on the output device. |
| Shelf | Qt drop events, clipboard MIME data, privacy flags, ten-item cap, file pins, restoration, undo, watcher and closed-app catch-up passed. | Try Explorer drag-out, Snipping Tool, a password manager and physical sleep/wake on the target system. |
| Lyrics | `tests/verify_lyric_drift.py --realtime` measured 180 synthetic cues in three minutes. Peak clock drift was 66.7 ms. Cue errors ranged from -61.6 to +78.2 ms, mean absolute 40.5 ms. | No acoustic measurement or live catalogue guarantee. |
| Bluetooth | Tests cover missing battery data, replacement, disconnect, DND, low-charge motion and resumption. The local sprite renderer matched 1,296 sampled frames from the earlier Python implementation. | Public checkouts have static fallback artwork. Confirm physical pairing with a real device. |

## Desktop checks

Run the native tests with `$env:QT_QPA_PLATFORM='windows'` before the README test command. Quit the widget before running packaged tests. `tests/verify_packaged_pages.py` temporarily controls the pointer and clipboard. `tests/verify_volume.py` changes and restores the active audio endpoint.

Check real Windows sign-in, unplug/replug, WMI brightness on a supported display, microphone/camera activity and the startup and wake path on a separate account. Verify a screenshot saved to a watched folder while the app was closed appears on launch.
