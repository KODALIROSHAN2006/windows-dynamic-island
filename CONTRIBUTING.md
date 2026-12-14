# Contributing to Dynamic Island

Start with a small, reproducible change. For a UI change, include before and after captures with sample content. Keep interface copy in `island/strings.py` and color tokens in `island/theme.py`.

## Build from source

Use PowerShell, 64-bit Python 3.13 and Inno Setup 6 for the installer.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt -r requirements-dev.txt -c constraints-win64.txt
.\.venv\Scripts\python.exe main.py
```

For isolated previews, use `main.py --view MediaBig` or `main.py --headset 70 --gadget Earbuds`. The development trigger `main.py --test-timer=15` runs a real alarm. Ctrl+Alt+T works in the focused source app.

```powershell
.\.venv\Scripts\ruff.exe check .
.\.venv\Scripts\python.exe -m mypy island main.py timer_dev.py tests
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe main.py --smoke-test
.\.venv\Scripts\python.exe build.py
.\package.ps1 -UseExistingBuild -Compiler "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe"
```

For a clean build and packaging in one command, omit `-UseExistingBuild`. Pass your actual compiler path if installed elsewhere. For each artifact, substitute its path in `certutil -hashfile dist\DynamicIslandPython.exe SHA256` and compare against `dist\SHA256SUMS.txt`.

## Test a change

- Add an offline regression test for a bug fix. Use a temporary profile and synthetic clipboard data.
- Run `.\.venv\Scripts\python.exe -m tests.render` to check the size matrix. Output goes to `build/`, keeping curated README images separate.
- Run `.\.venv\Scripts\python.exe -m tests.countdown` for the optional real-time alarm check. It plays a sound.
- Review the [manual Windows checks](docs/VERIFICATION.md). State which hardware and DPI settings you actually tested.
- Describe storage changes, new dependencies and their licenses. Keep private screenshots and local build outputs out of commits.

## Release checklist

1. Update `island/__init__.py`, the changelog and versioned README download links together. Keep the standalone asset name `DynamicIslandPython.exe` for the updater.
2. Run the checks above and review Windows CI. A matching version tag creates a draft release.
3. Review the draft notes, compare all three hashes, and test the installer and portable ZIP on Windows before publishing.
4. Verify public downloads and the latest-release endpoint. Move superseded releases to drafts to retain assets and tags while keeping a single public release.
