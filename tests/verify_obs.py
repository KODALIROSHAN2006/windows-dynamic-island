"""Test live recording with an isolated portable OBS 32.2.2 archive on Windows."""

import hashlib
import json
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys
import tempfile
import time
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from island.windows import Obs


def write(path, contents):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(contents, encoding="utf-8")


def verify(archive, root):
    with archive.open("rb") as source:
        digest = hashlib.file_digest(source, "sha256").hexdigest()
    if digest != "4d6e40e3ab155f56b30de517380566a206d74b63cdf5ad49aa596924768f97e1":
        raise ValueError("Expected the official OBS Studio 32.2.2 Windows x64 ZIP")
    with zipfile.ZipFile(archive) as package:
        package.extractall(root)
    exe = root / "bin/64bit/obs64.exe"
    config = root / "config/obs-studio"
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    options = {
        "server_enabled": True,
        "auth_required": True,
        "server_port": port,
        "server_password": secrets.token_urlsafe(24),
    }
    write(config / "plugin_config/obs-websocket/config.json", json.dumps(options))
    name = "IslandCheck"
    settings = "[General]\nFirstRun=false\nLicenseAccepted=true\nLastVersion=537002497\n[Basic]\nProfile=IslandCheck\nProfileDir=IslandCheck\nSceneCollection=IslandCheck\nSceneCollectionFile=IslandCheck\n"
    write(config / "global.ini", settings)
    write(config / "user.ini", settings)
    recording_dir = root / "recordings"
    recording_dir.mkdir()
    profile = f"[General]\nName={name}\n[Output]\nMode=Simple\n[SimpleOutput]\nFilePath={recording_dir.as_posix()}\nRecFormat2=mkv\nRecQuality=Small\nRecEncoder=x264\n[Video]\nBaseCX=640\nBaseCY=360\nOutputCX=640\nOutputCY=360\nFPSCommon=30\n"
    write(config / "basic/profiles/IslandCheck/basic.ini", profile)
    scene = {"name": name, "id": "scene", "settings": {"items": []}}
    write(
        config / "basic/scenes/IslandCheck.json",
        json.dumps(
            {
                "name": name,
                "current_scene": name,
                "current_program_scene": name,
                "sources": [scene],
                "scene_order": [{"name": name}],
            }
        ),
    )
    os.environ["APPDATA"] = str(config.parent)
    startup = subprocess.STARTUPINFO()
    startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startup.wShowWindow = 0
    proc = subprocess.Popen(
        [
            str(exe),
            "--portable",
            "--multi",
            "--disable-updater",
            "--disable-missing-files-check",
            "--minimize-to-tray",
        ],
        cwd=exe.parent,
        startupinfo=startup,
    )
    adapter = Obs()
    try:
        deadline = time.monotonic() + 45
        while not adapter.run().get("available"):
            if proc.poll() is not None or time.monotonic() > deadline:
                raise RuntimeError("The isolated OBS WebSocket server did not start")
            time.sleep(0.5)
        client = adapter.client
        assert client.get_current_program_scene().current_program_scene_name == name
        assert not client.get_input_list().inputs, "Expected an empty synthetic scene"
        client.set_record_directory(str(recording_dir))
        assert (
            Path(client.get_record_directory().record_directory).resolve()
            == recording_dir.resolve()
        )
        client.create_input(
            name, "Test card", "color_source_v3", {"color": 4284900966}, True
        )
        adapter.run("start")
        time.sleep(2)
        state = adapter.run()
        assert state["active"] and state["seconds"] > 0 and state["scene"] == name
        adapter.run("pause")
        time.sleep(0.5)
        assert adapter.run()["paused"]
        adapter.run("resume")
        time.sleep(1)
        assert not adapter.run()["paused"]
        result = adapter.run("stop")
        saved = Path(result["saved"])
        assert saved.parent.resolve() == recording_dir.resolve(), (
            f"Unexpected output directory: {saved.parent}"
        )
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            if (
                saved.is_file()
                and saved.stat().st_size > 0
                and not adapter.run()["active"]
            ):
                break
            time.sleep(0.1)
        else:
            raise AssertionError("OBS did not finish flushing the recorded file")
        print(
            "Authenticated OBS start, elapsed time, scene, pause, resume, stop and saved path passed.",
            flush=True,
        )
        time.sleep(1.2)
        client.start_record()
        time.sleep(1.5)
        reply = client.stop_record()
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            if adapter.run().get("saved") == reply.output_path:
                print("External OBS stop event passed.")
                break
            time.sleep(0.1)
        else:
            raise AssertionError("Missing external recording stop event")
    finally:
        if adapter.client:
            adapter.client.disconnect()
        if adapter.events:
            adapter.events.disconnect()
        proc.terminate()
        proc.wait(timeout=15)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="island-obs-test-") as tmp:
        verify(Path(sys.argv[1]), Path(tmp))
