# Dynamic Island for Windows 1.2.0

This release candidate brings a compact clock, media controls, a countdown and a ten-item file shelf to the primary display. The Python application runs independently of the original WPF executable.

## Highlights

- Middle-click or hold for Quick Actions. Right-click for the menu. Scroll the left half for brightness and the right half for volume.
- Select a lyric transition directly in Settings. The player checks six catalogues in parallel and compensates for Bluetooth output delay.
- Restore a cleared shelf within ten seconds. Pinning keeps the cached file intact. Screenshots saved while the app was closed are picked up at launch.
- The final ten seconds of a timer change color. Manual Do Not Disturb silences the alarm and suppresses shaking while preserving the visual alert.

## Install or upgrade

When published, verify the x64 installer or portable ZIP against SHA256SUMS.txt. Quit the existing widget before installing or extracting an upgrade. Open DynamicIslandPython.exe and right-click the clock to get started. Preferences migrate to schema 5. Obsolete keys are ignored.

## Compatibility and privacy

Windows x64. Hardware brightness and media controls depend on driver and player support. Sign-in startup and local clipboard history are enabled. Review [storage and privacy](README.md#privacy-and-storage) before copying sensitive data. Public builds omit private upstream artwork. See [verification limits](PARITY.md) and [credits](CREDITS.md).
