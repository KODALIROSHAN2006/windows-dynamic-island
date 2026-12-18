# How Windows Dynamic Island works

Dynamic Island runs in a single Windows process. Qt owns the overlay, input and rendering. Windows and network calls that may block run on workers.

```mermaid
flowchart LR
    A["Windows sessions and devices"] --> B["Service workers"]
    C["Weather and lyric providers"] --> B
    B --> D["Result queue"]
    D --> E["Qt event loop"]
    E --> F["Island and panels"]
    F -->|Controls| E
    G["Clipboard, drops and screenshots"] --> H["Shelf worker"]
    H -->|Qt signals| E
    H --> I["Local cache and JSON"]
```

## Where to start reading

| Concern | Source | Design choice |
|---|---|---|
| Window lifecycle | [main.py](../main.py), [window.py](../island/window.py) | One normal instance. Offline demo views use temporary profiles. |
| Rendering | [screens.py](../island/screens.py), [components.py](../island/components.py) | Shared Qt painting and hit targets use logical coordinates. |
| Windows APIs | [platform_win.py](../island/platform_win.py), [devices.py](../island/devices.py) | WinRT reads sessions. Core Audio separates endpoint volume from application volume. |
| Event delivery | [engine.py](../island/engine.py) | The GUI drains worker callbacks. Revision checks prevent late city results from replacing newer ones. |
| Lyrics | [lyrics.py](../island/lyrics.py), [model.py](../island/model.py) | Six providers race for a synced result. The playback clock corrects drift between reports. |
| Updates | [releases.py](../island/releases.py) | Compares numeric versions with an optional patch component. Checks the repository, tag and asset URL, then verifies size and SHA-256 before a packaged app launches setup. |
| File Shelf | [shelf.py](../island/shelf.py) | One queue serializes imports. Cached copies survive source deletion. JSON updates use atomic replacement and a backup. |
| Packaging | [PyInstaller spec](../DynamicIslandPython.spec), [package.ps1](../package.ps1) | PyInstaller bundles the application and Inno Setup creates the Windows x64 installer. |

## Trade-offs

The player uses the metadata and transport controls that the active Windows session exposes. A browser tab can supply less information than a native player. Bluetooth timing uses a fixed 150 ms estimate. The [measurement notes](VERIFICATION.md#measurement-notes) distinguish simulated clock error from hardware latency.

The shelf trades disk use for a reliable copy of each item. A ten-item cap limits history, while the per-file limit is 50 MiB. Text is capped at 20,000 characters. Read the [privacy guide](GUIDE.md#privacy) before using it with sensitive content.

[Verification and limitations](VERIFICATION.md) · [Contributing](../CONTRIBUTING.md)

## Workspace integration

The uploaded archive contained a browser demonstration, an Express relay and a parallel Python application. The Windows build retains one Qt process and one implementation each for media, system devices, timer, shelf and updates. The browser's synthetic activity feed, sample study content and browser storage are excluded. The archive's separate updater, OBS client and hosted relay are excluded as well. This keeps the Windows installer independent of Node, server deployment and third-party relay availability.

- [Tools](../island/tools.py) constructs the panel only when opened. Closing it stops system sampling. Search uses the existing shelf transfer method and never opens shell commands.
- [Planner](../island/study.py) adapts the archive's study categories and iCalendar parsing. Tasks, classes, single-line notes and deadlines share one local entry type. Writes use the existing atomic replacement helper. Corrupt files stay read-only.
- [Gemini](../island/gemini.py) runs in the existing worker pool. The endpoint host is fixed, redirects are refused and the API key travels in a request header. No frontend bundle or external relay receives credentials.
- [Window](../island/window.py) owns reminders, theme changes and focus phases. The normal timer and alarm handle the countdown, pause, stop and dismissal. [Profile selection](../island/model.py) occurs before shelf cleanup.

The development build keeps the existing executable, shortcut and installer identifiers for compatibility. No new third-party runtime dependencies are required.
