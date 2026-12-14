# Contributing

Use the Python 3.13 x64 setup and checks in README.md. Keep changes focused, typed and offline-testable. Add a regression test for fixes. Keep interface copy in island/strings.py and colors in island/theme.py.

Run `python -m tests.render` after creating a build folder to regenerate real Qt previews. Inspect the results at the smallest and largest scales. Run `python -m tests.countdown` for a real 15-second alarm. Use sample data and remove private information before sharing captures.

Document new dependencies, their licenses and changes to stored data. Do not bundle upstream binaries, fonts or artwork. Version tags build a draft for manual review.
