# Reference checklist

Reference build 1.28.0. Both supplied source archives have 122 entries and matching file contents. MainWindow.xaml.cs defines 26 states. The original executable is a separate 93,510,266-byte Windows binary. The Python application has its own settings and installation identity.

| Reference states | Interactions to verify |
| --- | --- |
| Idle, IdleBig | Top-center clock, English date, volume, weather and device levels. Click, pull, flick, leave, collapse, middle-click hide. |
| Media, Toast, MediaBig | Windows media sessions, track change, artwork and palette, skip/play/pause, open source, seek and previews, per-app volume, Ctrl-wheel switching, real output spectrum. |
| Lyrics | Six catalogues, last source stays enabled, compact transitions, three synchronized lines, fill and letter displacement, click-through cursor column or line. |
| TimerSet, Timer, TimerBig | 1–99 minutes, pause, resume, stop, progress ring, urgent final ten seconds, audible alarm, secondary bubble. |
| RecordSet, Record, RecordBig | Local OBS WebSocket authentication, start/pause/resume/stop, scene, elapsed time, size, saved-folder action, bubble. |
| Shelf | Windows file picker and inbound drops, thumbnails, outbound copy, open/remove, remembered paths and count bubble. |
| Weather, Place | Windows location permission, manual city picker, Celsius/feels-like/wind/five hours, 15-minute refresh and retry. English names during entry and after restart. |
| Qr, Notice | All screens or region capture, cancel, decode, clipboard, open HTTP(S) link. Other notices include audio output, Wi-Fi/Ethernet, VPN and saved recording. |
| Volume, Charge, Headset, Focus | Master volume/mute HUD, power changes, headset charge and low thresholds, Do Not Disturb. |
| Menu, Settings, Look | Right-click navigation, startup, fullscreen, settings persistence, scale, gap, rim, accent, glass, equalizer, seek/lyrics/hover styles and player backdrops. |
| Update, Loading | Release discovery, notes, progress, digest, replace/restart. A Python build requires its own release channel. |

Windows integration also includes DPI-aware geometry, single instance, non-activating desktop overlay, clipboard, file association launches and shell thumbnails. See the verification results below for implementation coverage.

## Verified on Windows 11 x64

| Area | Evidence |
| --- | --- |
| Clock, navigation and preferences | Qt mouse clicks expand and collapse the clock, open the context menu, change a switch and read its saved value. Appearance and lyric controls persist values and keep at least one catalogue enabled. |
| Timer and file shelf | Qt interaction tests select a preset, start, pause, stop, ring and dismiss. Adding the same local file twice gives one shelf entry. The bubble opens the shelf and removing its entry preserves the original file. |
| English autocomplete | Both local and provider-assisted searches show Moscow. An interaction test holds the response to **Mo** until **Mos** has populated the list. The late response is discarded. A separate live test types all three prefixes, selects Moscow and starts a fresh Python process against the saved settings. The reopened location picker shows **Moscow**. |
| Provider fields and localization | A live Open-Meteo lookup returned city ID 524901, name Moscow and region Russia. The forecast supplied six timestamps including the current hour. Tests cover Latin-script fallback, accented proper names and Unicode file paths. |
| Player and device notices | A live read reached an active Windows media session. A native two-window test confirmed executable identity and selection of the window whose title matched the track. Master volume, output device and Windows status probes returned data. Fixture-driven tests exercise notification priority, recording/timer bubbles and a low-battery headset notice. |
| WASAPI spectrum | A one-second 800 Hz tone on the default Windows output produced a dominant 480–1300 Hz FFT band. Loopback capture stopped when signaled, including after playback went silent. |
| Synchronized lyric services | A live lookup for Coldplay’s *Yellow* returned 45 timed lines from LRCLIB, 54 from NetEase, 42 from Kugou and 38 from Paxsenix. Deezer’s search returned no tracks for that query. QQ Music timed out on both attempts. All six sources remain selectable. |
| OBS recording | The port authenticated to a temporary portable OBS Studio 32.2.2 instance. It started recording a synthetic color card, read elapsed time and scene, paused, resumed, stopped, and returned the path of a nonempty recording. Stopping a second recording directly through OBS also delivered the saved path to the island adapter. |
| QR capture and shelf previews | Windows whole-screen capture and a dragged region both decoded the test URL on the connected display at 125% scaling. Escape dismissed the selector. The test inspected the decoded clipboard payload through a substitute clipboard. Windows Shell returned a 112 × 112 thumbnail. |
| Updater | A local release fixture delivered the packaged executable to the installer. A digest mismatch preserved the predecessor. A correct digest triggered executable replacement and a visible restart from the new copy. The default feed points to the Python repository. |
| Rendering and English text | All 26 reference states rendered in Qt tests. The native Windows suite passed 24 tests. Tests inspect the text drawn after navigating to the city picker, changing power and network state, enabling Do Not Disturb and triggering an audio error. User-supplied Wi-Fi and VPN names retain their original spelling. Bubble geometry is checked during attachment and after separation. |

## Differences from 1.28.0

The normal packaged entry point also passed a separate process-level test. Windows reported a visible 134 × 35 pixel island in the temporary test profile, and the application exited cleanly when its window received a close request.

The standalone x64 build completed on Windows 11 with Python 3.13.17 and PyInstaller 6.22.3. Running its own `--smoke-test` returned exit code 0. The bundled executable rendered its pages with sample media data and loaded its city database and native dependencies. The player screenshot in the README was captured from the port using the native Windows font driver.

The Python edition uses Segoe UI, Qt-drawn symbols and illustrated device notices. The reference uses SF Pro, SF Symbols and rotating 3D device renders. The port implements spring resizing, a narrowing liquid bridge that separates the activity bubble, sliding artwork and skip icons, lyric effects, ring pulses and animated appearance previews. Qt uses a different drawing pipeline. Motion blur, cursor perspective, individual notification icons and some press/hover transitions differ from the WPF composition effects.

Preferences live in a separate JSON file. Starting the Python edition creates its own profile. The appearance page cycles some choices directly. Lyrics use the selected catalogues in fallback order, so matching and response times can differ. Windows service polling also affects notification timing. The Python edition checks its own repository for releases.

## Short desktop verification checklist

1. Open the executable and compare click, pull, flick, hover, leave-to-collapse, middle-click hide and bubble hit areas with the reference. Check the top gap and glass on both a normal and a high-DPI display.
2. Play audio in two Windows media apps. Check artwork, WASAPI bars, Ctrl+wheel switching, per-app volume, transport, seeking, source activation, catalogue lyrics and cursor lyrics. Compare timing and placement on the same track.
3. In OBS 28+ enable the WebSocket server, start a short recording, pause, resume and stop. Verify the scene, timer, file size and saved-folder action. Also stop a recording directly in OBS.
4. Connect a battery-reporting Bluetooth device, change audio output, toggle Do Not Disturb, change networks or VPN, and connect power. Confirm the correct notices and reported levels. Check fullscreen hiding and launch at Windows sign-in.
5. Drag a file from Explorer onto the island, restart, and drag it back to a test folder. Scan a QR code on each monitor and an individual region. Check the clipboard and follow an HTTP link by clicking its notice.
6. Test automatic weather with location permission allowed and denied. For update testing, use two releases of the Python executable in a dedicated release feed and verify download, replacement and restart.

Bluetooth threshold crossings, successful Deezer lyric retrieval, physical power/network changes, sign-in, simultaneous multi-monitor capture, and full transport control remain hardware-, service- or session-dependent checks. The verification run used the archived source and its visual references for comparison.


## Published 1.0.0 build

The tagged Windows GitHub Actions workflow passed. All three public application downloads matched the local SHA-256 digests. The per-user installer passed install, license-file, installed smoke and uninstall checks. The public update feed identified version 1.0.0 as current. In one Windows 11 x64 run with weather and fullscreen hiding disabled, the one-file executable showed its first window in 4.82 seconds. The aggregate working set was 127 MiB and the eight-second CPU sample averaged 12.9% of one logical core. These are single-machine observations.

A post-publication test simulated an older installed version and used the actual public GitHub feed and asset URL. A deliberately incorrect digest was rejected. The valid download replaced a disposable predecessor and reopened its visible island. A fresh lyric check for Coldplay’s Yellow yielded 43 timed lines from LRCLIB, 54 from NetEase, 44 from QQ Music and 38 from Paxsenix. Deezer returned no timed lines and Kugou was unavailable in that run.

Fullscreen geometry and visibility were exercised with a real Qt window on the attached display. With its foreground handle supplied by the test, the island hid in fullscreen and returned in windowed mode. Another window obscured the test window during the uncontrolled foreground check, so end-to-end focus switching remains unverified.
