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
    tag = release.get("tag_name", "").lstrip("v")
    if not re.fullmatch(r"\d+\.\d+\.\d+", tag):
        raise ValueError("Unsupported release version")
    if tuple(map(int, tag.split("."))) <= tuple(map(int, __version__.split("."))):
        return {"current": True}
    for asset in release.get("assets", []):
        if asset.get("name") == ASSET and re.fullmatch(
            r"sha256:[a-f0-9]{64}", asset.get("digest") or ""
        ):
            return {
                "tag_name": tag,
                "notes": release.get("body", ""),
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
    url = asset["browser_download_url"]
    parsed = urlsplit(url)
    if (
        parsed.scheme != "https"
        or parsed.netloc != "github.com"
        or not parsed.path.startswith("/" + info["repo"] + "/releases/download/")
    ):
        raise ValueError("Unexpected release URL")
    folder = Path(tempfile.mkdtemp(prefix="DynamicIslandPython-release-"))
    staging = folder / ASSET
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
        subprocess.Popen([str(staging), "--finish-update", sys.executable], env=env)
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
