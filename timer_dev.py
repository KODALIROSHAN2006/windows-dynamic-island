from PySide6.QtGui import QKeySequence, QShortcut

from island.window import Island


def enable(window: Island, seconds: int | None) -> None:
    trigger = QShortcut(QKeySequence("Ctrl+Alt+T"), window)
    trigger.activated.connect(lambda: window.start_timer(15))
    if seconds:
        window.start_timer(15)
