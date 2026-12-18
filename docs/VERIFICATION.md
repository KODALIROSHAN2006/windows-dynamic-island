# Windows Dynamic Island verification

These results describe tests performed during development. Offline previews exercise rendering with sample data. The remaining hardware checks are listed below.

| Feature | Behavior | Evidence and limits |
|---|---|---|
| Idle, IdleBig | Twelve-hour clock, small AM/PM, date and right-side weather, power and audio status. No shelf badge. | Qt render sweep. Physical mixed-DPI displays pending. |
| Media, MediaBig, Toast | WinRT player, art, previous/next, toggle, session cycle, seek, source launch, app volume, WASAPI bands, 30-second paused grace and a timer shortcut. Track changes use a two-second alert. | Offline sample and clock tests. No active media session during device probing. Source-specific controls, spectrum and app volume require live testing. |
| Lyrics | Transition picker in Settings. Automatic six-source search, duration within three seconds when known, normalized artist/title matching, LRC offsets and a local monotonic clock. Cursor and manual source options retired. | Barrier test starts all six providers. Fixture tests cover mismatch and caching. Live provider availability and real audio alignment unverified. |
| TimerSet, Timer, TimerBig, finish notice | 1–99 minutes, presets, pause, reset, animated ring and alarm. New Finished page, manual DND and 60-second dismissal. | Real-time run below. Synthetic expiry, click, keys and ten cleanup cycles tested. Actual suspend and audible output pending. |
| Menu, Settings, Look | Six main rows, four settings rows and five appearance options. Transition and option pickers, new Quick panel, new gesture mappings. | Qt clicks, key navigation, press and wheel tests. Existing startup registration is untouched. |
| Weather, Place | English local city index, live geocoding from three characters, Windows location, five-hour forecast and condition SVGs. | English autocomplete, persistence, late responses and live forecast retrieval tested. Windows location permissions remain untested. |
| Shelf | Drop, clipboard, screenshot watcher, copy, drag, open, remove, Clear all, thumbnails, ten-item cache. Removed file picker and path list. | Qt drag-enter/drop, copied bytes, concurrent cap, hash dedupe, eviction, corrupt backup, failed rename, orphan cleanup, catch-up and exclusion flags. Real Explorer, snips, protected clipboard and suspend pending. |
| Qr, Notice | Hide during capture, all screens or selected area, ZXing color and grayscale retry, clipboard copy and optional link. | Generated QR and blank-image decoding tested. Desktop capture pending. |
| Volume, Brightness, Audio | System endpoint on wheel and Quick, player session on player slider. WMI on supported panels. | Real read-only volume and brightness probes. Mocked clamp and mute. WMI input parameters validated without changing hardware. |
| Headset, Disconnected | Present-device match against output even without charge, live battery row, original procedural device motion and disconnect pause/Resume. | Active device matched on Windows. Injected connect, charge update, two misses, pause and DND verified. No physical reconnect or pixel comparison with the tag. |
| Charge, Focus, Network, privacy dots | Network and VPN, thresholds, plug events, once-per-session full battery, manual DND and microphone/camera-use indicators. | Battery sequence tested with fixtures. Native connectivity read. Real state transitions pending. |
| Updates | [Check for updates](GUIDE.md#install-and-update) | The updater extracted from the packaged app recognized v1.0 as current. A simulated older client downloaded the published installer and verified its size and SHA-256. The verified public installer ran on Windows. With an isolated preference copy, Software update showed Up to date before and after an app restart. The original preferences hash was unchanged. A future version-to-version wizard handoff remains untested. |

## Measurement notes

- The 15-second source run sampled 99.92% at start, 49.96% at 7.5 seconds and zero at expiry. The finish handler completed 33 ms after the deadline. Colors at 10, 5 and 1 seconds were #FBBF24, #FD8C2B and #FF6431. The ring test samples 360 points on the rendered SVG. The shake function reached +6 and −6 logical pixels and repeated at 1.5 seconds. A 742,784-byte in-memory Windows alarm was loaded and its playback buffer was active. Space dismissed it in 67 ms. This does not establish speaker output or fade audibility.
- The synthetic three-minute lyric test sampled every 16 ms, injecting ±80 ms jitter every 352 ms. Peak clock error was 79.25 ms and final error was −39.50 ms. Including the 150 ms fallback gives a conservative 229.25 ms bound in the simulation. Live output latency is unknown.
- The render harness exercised 28 registered states at ten sizes and two Qt image scales. All 560 renders had in-bounds hit targets. The separate picker is exercised by navigation tests. This is not an exhaustive text or physical DPI guarantee.
- The new surface, resizing, hover motion, backdrop and player effects are independently drawn. Original elastic pull and split secondary bubble contours are not pixel-reproduced. The earbud notification uses the [credited earbud artwork](../CREDITS.md) and 3.6-second motion. Headphones and speakers retain their original movement.

## Windows acceptance still needed

1. Back up the existing profile. Run the Windows installer, verify startup and quit, and check mixed 100/150% monitors on light and dark backgrounds.
2. With playback active, seek, pause, change sessions and compare lyrics with sound. Reconnect Bluetooth with DND off and on, then check disconnect pause and Resume.
3. Test volume, mute and WMI changes against Windows. Scan a QR on each screen. Check weather, location access and connectivity alerts.
4. Use Explorer drag both ways, Win+Shift+S, PrintScreen, copied files and images, and a privacy-marked dummy clipboard value. Restart, suspend and resume. Check shelf count and the timer sound.
5. Test a manual upgrade, including preference retention, before distributing another installer.

## Workspace checks

The Python development build was checked on Windows x64. The 27-test suite covers the existing controls plus planner persistence, corrupt-file protection, calendar parsing, reminder deduplication, search, theme persistence, timer phases and profile selection. The Gemini transport test supplies controlled success, timeout and authorization responses. Live model access requires a user key.

The offscreen renderer checked 28 island states. Workspace was rendered separately with Qt in both themes. A local sample of 100 offscreen menu grabs averaged 3.77 ms each with a 94 MB process working set. This includes Python and the test harness. It does not measure production idle CPU, mixed-monitor behavior or long-term memory growth.

The Study tab uses single entries rather than recurring classes. Search is local word matching. CPU and memory use system-wide readings. The browser mock activity feed, sample weather, remote AI relay, duplicated clipboard history and extra recording integration are excluded. The Windows app continues to rely on real devices for brightness, playback and battery readings.
