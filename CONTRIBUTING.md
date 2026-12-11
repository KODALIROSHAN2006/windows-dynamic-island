# Contributing

Start with the Windows setup instructions in [README.md](README.md). Use Python 3.13 x64 and the pinned constraints. Keep changes focused and preserve saved preference keys.

For a behavioral change, identify the affected view in [PARITY.md](PARITY.md), describe how to reproduce the issue, and include a test or a short manual verification procedure. For a visual change, attach a screenshot using the offline demo or a disposable profile.

Use synthetic media and file names in screenshots. Keep credentials, location history, clipboard contents, user preferences and third-party artwork out of commits.

Run the test suite before opening a pull request. Changes to Windows integrations should also run the corresponding native verification script in `tests/`. State the Windows version, display scaling and any hardware or service that was unavailable.
