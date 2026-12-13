# Changelog

## 1.2.0

- Rebuilt the dark panels, two-column clock, weather, accessible controls and countdown.
- Added quick controls, paired-device feedback, display brightness, privacy indicators and automatic playback pause on Bluetooth loss.
- Unified copied text, files, images, screenshots and drops in a ten-item shelf with pins and ten-second clear undo. Pin updates retain the cached file.
- Moved lyric transitions to Settings and synchronized six-source lookup with playback. Migrated profiles to schema 5.
- Added Windows CI checks, native timer diagnostics and a reproducible lyric timing benchmark.

## 1.1.0

- Serialized Windows Core Audio commands and added speaker controls for mute and unmute. External level and mute changes refresh the island.
- Rebuilt the menu around a solid black surface, aligned navigation rows, and a shared stopwatch drawing for countdowns and alarms.
- Simplified the menu and appearance controls, reduced dependencies and fixed the Windows automatic location permission call.
- Kept existing preferences, shelf contents and manual locations compatible.

## 1.0.0 · 2026-12-12

First independent Python edition of the Windows overlay, based on the behavior of DynamicIsland 1.28.0.

- Implements the original views in PySide6, including media, lyrics, timers, weather, the file shelf, QR scanning and device notices.
- Provides English menus, prompts and location suggestions. Selected city names survive restart, and an older network response cannot replace a newer search.
- Uses native Windows media sessions, Core Audio, WASAPI loopback and per-monitor DPI awareness.
- Adds standalone, per-user installer and portable distributions with SHA-256 checksums.

See [PARITY.md](PARITY.md) for test evidence, hardware-dependent checks and differences in rendering from the original. No historical Python releases are claimed.
