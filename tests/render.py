import os
import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch

from PIL import Image, ImageQt
from PySide6.QtCore import QDateTime, Qt
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication

from island.screens import SIZES
from island.window import Island
from main import preview


def capture(u: Island, r: float) -> Image.Image:
    im = QImage(
        round(u.width() * r),
        round(u.height() * r),
        QImage.Format.Format_ARGB32_Premultiplied,
    )
    im.setDevicePixelRatio(r)
    im.fill(Qt.GlobalColor.transparent)
    u.render(im)
    return ImageQt.fromqimage(im).convert("RGBA")


@patch("island.screens.QDateTime")
def run(clock: MagicMock) -> None:
    clock.currentDateTime.return_value = QDateTime(2026, 12, 12, 18, 32, 0)
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    os.environ["QT_QPA_FONTDIR"] = r"C:\Windows\Fonts"
    app = QApplication([])
    out = Path("build/previews")
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        u = Island(Path(tmp), False)
        u.frame.stop()
        u.motion = False
        errors = set()
        sheet = Image.new("RGB", (1212, 10 * 380), "#555555")
        for i, name in enumerate(SIZES):
            preview(u, name)
            u.changed = 0
            for scale in range(85, 131, 5):
                u.cfg.scale = scale
                u.adjust()
                for r in (1.0, 1.5):
                    im = capture(u, r)
                    w, h = u.target()
                    for hit in u.hits:
                        b = hit.rect
                        if (
                            b.left() < 0
                            or b.top() < 0
                            or b.right() > w
                            or b.bottom() > h
                        ):
                            errors.add((name, hit.key))
                    if scale == 100 and r == 1:
                        sheet.paste(im, (i % 3 * 404, i // 3 * 380), im)
                    if (
                        scale == 100
                        and r == 1.5
                        and name
                        in (
                            "IdleBig",
                            "Menu",
                            "Settings",
                            "Look",
                            "MediaBig",
                            "Weather",
                            "TimerBig",
                            "Quick",
                        )
                    ):
                        im.save(out / (name + ".png"))
        sheet.save("build/sheet.png")
        print("Views", len(SIZES), "out of bounds", errors)
        u.motion = True
        u.cfg.scale = 100
        preview(u, "Idle", 70, "Earbuds")
        u.demo = ""
        u.engine.media = {}
        u.engine.headset = None
        u.engine.notice = None
        u.motion = False
        u.changed = 0
        u.adjust()
        frames = []
        u.motion = True
        # Render the real notification at fixed frame times, including dismissal.
        for i in range(120):
            with patch("time.monotonic", return_value=100 + i * 0.04):
                if i == 10:
                    u.engine.pair("Earbuds", ("Earbuds", 70))
                u.tick()
                img = capture(u, 1.5)
            canvas = Image.new("RGB", (516, 124), "#242428")
            canvas.paste(
                img,
                ((516 - img.width) // 2, (124 - img.height) // 2),
                img.getchannel("A"),
            )
            frames.append(canvas)

        frames[0].save(
            Path("build/pair-transition.gif"),
            save_all=True,
            append_images=frames[1:],
            duration=40,
            loop=0,
        )
        u.shutdown()
        app.quit()
        assert not errors


if __name__ == "__main__":
    run()
