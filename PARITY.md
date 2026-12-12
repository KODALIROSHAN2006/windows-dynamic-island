# Reference checklist

Reference build 1.28.0. Both supplied source archives have 122 entries and matching file contents. The current Python edition has 23 states. The original executable is a separate 93,510,266-byte Windows binary. The Python application has its own settings and installation identity.

| Reference states | Interactions to verify |
| --- | --- |
| Idle, IdleBig | Top-center clock, English date, volume, weather and device levels. Click, pull, flick, leave, collapse, middle-click hide. |
| Media, Toast, MediaBig | Windows media sessions, track change, artwork and palette, skip/play/pause, open source, seek and previews, per-app volume, Ctrl-wheel switching, real output spectrum. |
| Lyrics | Six catalogues, last source stays enabled, compact transitions, three synchronized lines, fill and letter displacement, click-through cursor column or line. |
| TimerSet, Timer, TimerBig | 1–99 minutes, pause, resume, stop, progress ring, urgent final ten seconds, audible alarm, secondary bubble. |
| Shelf | Windows file picker and inbound drops, thumbnails, outbound copy, open/remove, remembered paths and count bubble. |
| Weather, Place | Windows location permission, manual city picker, Celsius/feels-like/wind/five hours, 15-minute refresh and retry. English names during entry and after restart. |
| Qr, Notice | All screens or region capture, cancel, decode, clipboard, open HTTP(S) link. Other notices include audio output, Wi-Fi/Ethernet, VPN. |
| Volume, Charge, Headset, Focus | Master volume/mute HUD, power changes, headset charge and low thresholds, Do Not Disturb. |
| Menu, Settings, Look | Right-click navigation, startup, fullscreen, settings persistence, scale, gap, rim, accent, equalizer, seek/lyrics/hover styles and player backdrops. |
| Update, Loading | Release discovery, notes, progress, digest, replace/restart. A Python build requires its own release channel. |

Windows integration also includes DPI-aware geometry, single instance, non-activating desktop overlay, clipboard, file association launches and shell thumbnails. See the verification results below for implementation coverage.


## Verification scope for 1.1.0

Run the native Windows test suite with the Windows Qt platform selected. It covers rendering each state, menu navigation, shelf persistence, countdown behavior, city search ordering, restart, and lyric preferences. The packaged tests exercise the real input handlers, QR capture, settings writes, default audio endpoint, and visible restart with disposable profiles.

The source uses Qt logical coordinates and the selected island scale. Panels limit their height to the available desktop area and accept wheel scrolling when needed. The native verification environment uses one display at 125% scaling. Additional scale factors can be tested with QT_SCALE_FACTOR.

## Desktop checks

- Play media in two apps and check Ctrl+wheel switching, seeking, session volume, artwork, lyrics and cursor behavior.
- Move between monitors of different scale factors and scan a QR code on each display.
- Check a physical Bluetooth battery threshold, power and network changes, and startup across Windows sign-in.
- Try location permission granted and denied. A saved manual city works independently of Windows location access.

The original WPF application uses different typography, device renders and composition effects. This edition uses Windows fonts and Qt painting. Lyrics availability depends on the selected services.

## Release checks

All 24 Windows tests passed at each of four effective Qt scales (100%, 125%, 150% and 200%) on a single physical display. The packaged wheel and speaker test verified the Windows endpoint level, mute, unmute and response to an external mute change. The installed application passed its smoke test and the per-user test installation was removed successfully.

Separate checks covered a live Moscow search and restart, screen and region QR decoding, spectrum capture, packaged menu navigation, accent selection, checksum rejection and replacement with restart using a disposable update target.
