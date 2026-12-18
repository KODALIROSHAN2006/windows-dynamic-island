# Contributing to Windows Dynamic Island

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

For a clean build and packaging in one command, omit `-UseExistingBuild`. Pass your actual compiler path if installed elsewhere. Run `.\.venv\Scripts\python.exe -m tests.verify_dist` to validate the local build outputs. These are development artifacts. The public release offers only the Windows x64 installer.

## Test a change

- Add an offline regression test for a bug fix. Use a temporary profile and synthetic clipboard data.
- Run `.\.venv\Scripts\python.exe -m tests.render` to check the size matrix. Output goes to `build/`, keeping curated README images separate.
- Run `.\.venv\Scripts\python.exe -m tests.countdown` for the optional real-time alarm check. It plays a sound.
- Review the [manual Windows checks](docs/VERIFICATION.md). State which hardware and DPI settings you actually tested.
- Describe storage changes, new dependencies and their licenses. Keep private screenshots and local build outputs out of commits.

## Release checklist

1. Match the numeric version in [island/__init__.py](island/__init__.py) to the changelog heading. Prefix that version with a lowercase v for the Git tag.
2. Review Windows CI and verify the package hashes. Test installation and upgrades on Windows.
3. Publish only the verified Windows x64 installer. Include its SHA-256 value in the release notes. Keep developer artifacts out of the release.
4. Verify the public download and update the README and user guide. Test update discovery and checksum validation against the published installer. Keep manual steps for users of the original v1.0 installer.
