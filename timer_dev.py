"""Source-only timer controls, excluded from the frozen app."""

from argparse import ArgumentParser
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from island.overlay import Island


def configure(parser: ArgumentParser) -> None:
    parser.add_argument("--test-timer", type=int, choices=(15,), dest="timer",
                        help="Start the real 15-second timer for development")


def install(island: "Island") -> None:
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QKeySequence, QShortcut

    shortcut = QShortcut(QKeySequence("Ctrl+Alt+T"), island)
    shortcut.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
    shortcut.setAutoRepeat(False)
    shortcut.activated.connect(lambda: island.start_timer(15))
