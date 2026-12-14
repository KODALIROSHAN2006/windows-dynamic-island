from PySide6.QtGui import QImage


def decode(image: QImage) -> str:
    import numpy as np

    try:
        import zxingcpp
    except (ImportError, OSError) as exc:
        raise ImportError("QR decoder missing") from exc

    if image.isNull():
        raise ValueError("Screen capture returned an empty image")
    for retry in (False, True):
        fmt = image.Format.Format_Grayscale8 if retry else image.Format.Format_RGB888
        im = image.convertToFormat(fmt)
        if retry:
            # Bound memory use on 4K and larger desktops.
            factor = max(1, min(2, 6400 / max(im.width(), im.height())))
            im = im.scaled(round(im.width() * factor), round(im.height() * factor))
        channels = 1 if retry else 3
        rows = np.frombuffer(im.constBits(), dtype=np.uint8).reshape(
            im.height(), im.bytesPerLine()
        )
        pixels = rows[:, : im.width() * channels]
        if not retry:
            pixels = pixels.reshape(im.height(), im.width(), channels)
        hits = zxingcpp.read_barcodes(
            pixels, formats=zxingcpp.BarcodeFormats(zxingcpp.BarcodeFormat.QRCode)
        )
        if hits:
            return hits[0].text
    return ""
