"""Optional GitHub release feed for this Python build only."""

import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from . import __version__
from .weather import fetch

ASSET = "DynamicIslandPython.exe"


def _version(tag: str) -> tuple[int, int, int]:
    match = re.fullmatch(r"v?([0-9]+)\.([0-9]+)(?:\.([0-9]+))?", tag)
    if not match:
        raise ValueError("Unsupported release version")
    major, minor, patch = match.groups("0")
    return int(major), int(minor), int(patch)


def _assets(tag: str) -> tuple[str, ...]:
    version = tag.removeprefix("v")
    return (
        ASSET,
        f"DynamicIslandPython-v{version}-windows-x64-setup.exe",
        f"DynamicIslandPython-{version}-windows-x64-setup.exe",
    )


def latest() -> dict[str, Any]:
    repo = os.environ.get(
        "ISLAND_RELEASE_REPO", "KODALIROSHAN2006/windows-dynamic-island"
    ).strip()
    if not repo:
        return {}
    if (
        not re.fullmatch(r"[\w.-]+/[\w.-]+", repo)
        or repo.lower() == "mihailkotovski/dynamicisland"
    ):
        raise ValueError("Choose a release feed for the Python port.")
    release = fetch(f"https://api.github.com/repos/{repo}/releases/latest")
    tag = release.get("tag_name", "")
    if _version(tag) <= _version(__version__):
        return {"current": True}
    assets = {asset.get("name"): asset for asset in release.get("assets", [])}
    for name in _assets(tag):
        asset = assets.get(name)
        if asset and re.fullmatch(r"sha256:[a-f0-9]{64}", asset.get("digest") or ""):
            return {
                "tag_name": tag.removeprefix("v"),
                "release_tag": tag,
                "notes": release.get("body") or "",
                "asset": asset,
                "repo": repo,
            }
    raise ValueError("Release is missing a verified Windows executable")


def install(info: dict[str, Any], progress: Callable[[int], None]) -> None:
    if (
        not getattr(sys, "frozen", False)
        or Path(sys.executable).name.lower() != ASSET.lower()
    ):
        raise ValueError("Updates require the packaged application")
    asset = info["asset"]
    tag = info["release_tag"]
    name = asset["name"]
    if _version(tag) <= _version(__version__) or name not in _assets(tag):
        raise ValueError("Unexpected update version or asset")
    if not isinstance(asset.get("size"), int) or asset["size"] <= 0:
        raise ValueError("Unexpected download size")
    url = asset["browser_download_url"]
    parsed = urlsplit(url)
    if (
        parsed.scheme != "https"
        or parsed.netloc != "github.com"
        or parsed.path != f"/{info['repo']}/releases/download/{tag}/{name}"
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError("Unexpected release URL")
    folder = Path(tempfile.mkdtemp(prefix="DynamicIslandPython-release-"))
    staging = folder / name
    try:
        digest = hashlib.sha256()
        count = 0
        with (
            urlopen(
                Request(url, headers={"User-Agent": "DynamicIslandPython"}), timeout=25
            ) as r,
            staging.open("xb") as f,
        ):
            while block := r.read(512 * 1024):
                count += len(block)
                if count > asset["size"]:
                    raise ValueError("Unexpected download size")
                digest.update(block)
                f.write(block)
                progress(round(100 * count / max(1, asset["size"])))
        if count != asset["size"] or "sha256:" + digest.hexdigest() != asset["digest"]:
            raise ValueError("Release verification failed")
        env = dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1")
        # Inno Setup installs into the existing directory and offers to relaunch.
        # Only the standalone app supports the private replacement argument.
        args = (
            ["--finish-update", sys.executable]
            if name == ASSET
            else [f"/DIR={Path(sys.executable).parent}"]
        )
        subprocess.Popen([str(staging), *args], env=env)
    except Exception:
        shutil.rmtree(folder, ignore_errors=True)
        raise


def finish_update(target: str) -> int:
    destination = Path(target).resolve()
    source = Path(sys.executable).resolve()
    if (
        not getattr(sys, "frozen", False)
        or destination.name.lower() != ASSET.lower()
        or source == destination
    ):
        return 1
    if source.parent.parent != Path(
        tempfile.gettempdir()
    ).resolve() or not source.parent.name.startswith("DynamicIslandPython-release-"):
        return 1
    staged = destination.with_suffix(".new")
    shutil.copyfile(source, staged)
    for _ in range(100):
        try:
            os.replace(staged, destination)
            subprocess.Popen(
                [str(destination)],
                env=dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1"),
            )
            return 0
        except PermissionError:
            time.sleep(0.2)
    staged.unlink(missing_ok=True)
    return 1
