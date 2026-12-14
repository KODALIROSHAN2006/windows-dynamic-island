"""Exercise update discovery and handoff without running any executable."""

import hashlib
import io
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest.mock import patch

from island import releases

SETUP = "DynamicIslandPython-v1.1-windows-x64-setup.exe"
DATA = b"test fixture for the GitHub asset"


def update(name: str = SETUP) -> dict[str, Any]:
    repo = "owner/project"
    asset = {
        "name": name,
        "size": len(DATA),
        "digest": "sha256:" + hashlib.sha256(DATA).hexdigest(),
        "browser_download_url": f"https://github.com/{repo}/releases/download/v1.1/{name}",
    }
    with (
        patch.dict(os.environ, {"ISLAND_RELEASE_REPO": repo}),
        patch.object(
            releases, "fetch", return_value={"tag_name": "v1.1", "assets": [asset]}
        ),
    ):
        return releases.latest()


class ReleaseTests(unittest.TestCase):
    def test_versions(self) -> None:
        for tag in ("1.0", "v1.0", "1.0.0", "v1.0.0"):
            self.assertEqual(releases._version(tag), (1, 0, 0))
        self.assertGreater(releases._version("v1.10"), releases._version("v1.9.9"))
        for tag in ("v1", "vv1.0", "v1.0-beta", "v1.1.0.0", "../v1.2"):
            with self.assertRaises(ValueError):
                releases._version(tag)

    def test_wrong_assets_are_not_offered(self) -> None:
        for name in (
            "other.exe",
            "DynamicIslandPython-v1.2-windows-x64-setup.exe",
            "DynamicIslandPython-v1.1-windows-arm64-setup.exe",
        ):
            with self.assertRaises(ValueError):
                update(name)

    def test_installer_and_standalone_handoff(self) -> None:
        for name in (SETUP, SETUP.replace("-v1", "-1"), releases.ASSET):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as tmp:
                target = str(Path(tmp) / "My App" / releases.ASSET)
                progress: list[int] = []
                with (
                    patch.object(sys, "frozen", True, create=True),
                    patch.object(sys, "executable", target),
                    patch.object(tempfile, "mkdtemp", return_value=tmp),
                    patch.object(releases, "urlopen", return_value=io.BytesIO(DATA)),
                    patch.object(subprocess, "Popen") as launch,
                ):
                    releases.install(update(name), progress.append)
                self.assertEqual(progress[-1], 100)
                launch.assert_called_once()
                args = launch.call_args.args[0]
                self.assertEqual(Path(args[0]), Path(tmp) / name)
                self.assertEqual(Path(args[0]).read_bytes(), DATA)
                if name == releases.ASSET:
                    self.assertEqual(args[1:], ["--finish-update", target])
                else:
                    self.assertEqual(args[1:], [f"/DIR={Path(target).parent}"])

    def test_reject_invalid_downloads(self) -> None:
        for field, value in (
            ("size", 0),
            ("size", len(DATA) - 1),
            ("size", len(DATA) + 1),
            ("digest", "sha256:" + "0" * 64),
            ("browser_download_url", "https://example.org/setup.exe"),
            (
                "browser_download_url",
                "https://github.com/owner/project/releases/download/v1.1/other.exe",
            ),
        ):
            info = update()
            info["asset"][field] = value
            with (
                self.subTest(field=field, value=value),
                patch.object(sys, "frozen", True, create=True),
                patch.object(sys, "executable", releases.ASSET),
                patch.object(releases, "urlopen", return_value=io.BytesIO(DATA)),
                patch.object(subprocess, "Popen") as launch,
            ):
                with self.assertRaises(ValueError):
                    releases.install(info, lambda _: None)
                launch.assert_not_called()

    def test_no_install_from_source(self) -> None:
        with (
            patch.object(sys, "frozen", False, create=True),
            self.assertRaises(ValueError),
        ):
            releases.install(update(), lambda _: None)
