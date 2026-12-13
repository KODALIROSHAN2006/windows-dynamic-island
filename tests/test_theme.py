"""Contrast on the brightest possible backdrop, including nested row fills."""

import unittest

from PySide6.QtGui import QColor

from island import theme


def composite(token, background):
    color = QColor(token)
    a = color.alphaF()
    return tuple(round(fg * a + bg * (1 - a)) for fg, bg in zip(color.getRgb()[:3], background))


def luminance(rgb):
    def linear(byte):
        v = byte / 255
        return v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4

    return sum(linear(c) * weight for c, weight in zip(rgb, (.2126, .7152, .0722)))


class ThemeTests(unittest.TestCase):
    def test_small_text_contrast(self):
        panel = composite(theme.BLACK, (255, 255, 255))
        card = composite(theme.FILL, panel)
        pressed = composite(theme.FILL_STRONG, panel)
        for background, inks in (
            (panel, (theme.DIM, theme.WHITE, theme.RED, theme.ACCENT)),
            (card, (theme.DIM, theme.WHITE, theme.RED, theme.ACCENT)),
            (pressed, (theme.DIM, theme.WHITE, theme.DANGER_STRONG, theme.LINK)),
            (composite(theme.FILL_STRONG, card), (theme.DIM, theme.WHITE)),
            (composite(theme.AMBER, panel), (theme.INK,)),
            (composite(theme.ACCENT, panel), (theme.BLACK,)),
        ):
            for ink in inks:
                with self.subTest(background=background, ink=ink):
                    a = luminance(composite(ink, background)) + .05
                    b = luminance(background) + .05
                    self.assertGreaterEqual(max(a, b) / min(a, b), 4.5)
