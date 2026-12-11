# Changelog

## 1.0.0 release candidate

First independent Python edition of the Windows overlay, based on the behavior of DynamicIsland 1.28.0.

- Implements the 26 reference views in PySide6, including media, lyrics, timers, OBS recording, weather, the file shelf, QR scanning and device notices.
- Provides English menus, prompts and location suggestions. Selected city names survive restart, and an older network response cannot replace a newer search.
- Uses native Windows media sessions, Core Audio, WASAPI loopback and per-monitor DPI awareness.
- Adds standalone, per-user installer and portable distributions with SHA-256 checksums.

See [PARITY.md](PARITY.md) for test evidence, hardware-dependent checks and differences in rendering from the original. No historical Python releases are claimed.
