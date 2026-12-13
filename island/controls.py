"""Native accessibility for controls painted by the island canvas."""

from PySide6.QtCore import QSignalBlocker, Qt
from PySide6.QtWidgets import QPushButton, QSlider


class PaintedButton(QPushButton):
    """Expose the painted controls as native buttons without a second paint layer."""

    def __init__(self, parent, label: str, action):
        super().__init__(parent)
        self.setAccessibleName(label)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.clicked.connect(action)
        self.hide()

    def paintEvent(self, event):
        pass


class PaintedSlider(QSlider):
    def __init__(self, parent, label: str, action):
        super().__init__(Qt.Orientation.Horizontal, parent)
        self.setAccessibleName(label)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setRange(0, 100)
        self.setSingleStep(2)
        self.valueChanged.connect(action)
        self.hide()

    def sync(self, value: int) -> None:
        with QSignalBlocker(self):
            self.setValue(value)

    def paintEvent(self, event):
        pass


class QuickControls:
    """Reuse the painted hit rectangles for screen readers and automation."""

    def __init__(self, parent):
        self.buttons = [
            PaintedButton(parent, "", lambda checked=False, i=i: self.activate(i)) for i in range(6)
        ]
        self.levels = {
            "Brightness": PaintedSlider(parent, "Brightness", parent.set_brightness),
            "System volume": PaintedSlider(parent, "System volume", lambda n: parent.set_volume(level=n)),
        }
        self.hits: list = []

    def activate(self, index: int) -> None:
        if index < len(self.hits):
            self.hits[index][2]()

    def hide(self) -> None:
        self.hits = []
        for control in (*self.buttons, *self.levels.values()):
            control.hide()

    def sync(self, ui) -> None:
        self.hits = ui.hits
        self.levels["Brightness"].setVisible(ui.brightness is not None)
        for index, (rect, label, _) in enumerate(self.hits):
            if label in self.levels:
                control = self.levels[label]
                value = ui.brightness if label == "Brightness" else ui.volume_state().get("volume")
                control.sync(value or 0)
            else:
                control = self.buttons[index]
                if control.accessibleName() != label:
                    control.setAccessibleName(label)
            control.setGeometry(round(rect.x() * ui.sx), round(rect.y() * ui.sy),
                                round(rect.width() * ui.sx), round(rect.height() * ui.sy))
            control.show()
