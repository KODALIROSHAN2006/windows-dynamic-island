"""Exercise the WASAPI loopback FFT using a brief, low-level 800 Hz test tone."""

import sys
import threading
import time
from pathlib import Path

import numpy as np
import io
import wave
import winsound

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from island.windows import spectrum


if __name__ == "__main__":
    stop = threading.Event()
    levels = []
    listener = threading.Thread(
        target=spectrum, args=(stop, levels.append), daemon=True
    )
    listener.start()
    try:
        rate = 44100
        sample = (200 * np.sin(2 * np.pi * 800 * np.arange(rate) / rate)).astype(
            np.int16
        )
        pcm = io.BytesIO()
        with wave.open(pcm, "wb") as wav:
            wav.setparams((1, 2, rate, 0, "NONE", "not compressed"))
            wav.writeframes(sample.tobytes())
        time.sleep(1)
        winsound.PlaySound(pcm.getvalue(), winsound.SND_MEMORY)
        time.sleep(0.25)
        assert levels and any(row[2] > 0.01 and row[2] == max(row) for row in levels), (
            "800 Hz band did not peak"
        )
    finally:
        stop.set()
        listener.join(4)
    assert not listener.is_alive(), "Loopback capture did not stop on an idle endpoint"
    print(
        "Default output loopback detected 800 Hz in the 480–1300 Hz band and stopped."
    )
