"""Native companion panel for the existing island."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING

import psutil
from PySide6.QtCore import QDateTime, Qt, QTimer
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDateTimeEdit,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMessageBox,
    QPushButton,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from . import gemini, theme
from .study import KINDS, Entry, calendar

if TYPE_CHECKING:
    from .window import Island


class Tools(QDialog):
    def __init__(self, host: Island):
        super().__init__(host, Qt.WindowType.Dialog)
        self.host = host
        self.setWindowTitle("Windows Dynamic Island")
        self.resize(560, 465)
        layout = QVBoxLayout(self)
        self.tabs = QTabWidget()
        layout.addWidget(self.tabs)
        self.status = QLabel()
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        planner = self.page("Study")
        self.query = QLineEdit()
        self.query.setPlaceholderText(
            "Search tasks, notes, dates and File Shelf  ·  Ctrl+F"
        )
        self.query.textChanged.connect(self.refresh)
        planner.addWidget(self.query)
        self.results = QListWidget()
        planner.addWidget(self.results)
        self.results.itemDoubleClicked.connect(self.activate)
        buttons = QHBoxLayout()
        planner.addLayout(buttons)
        for caption, action in [
            ("Done / Copy", self.activate),
            ("Remove", self.remove),
            ("Import .ics", self.import_file),
        ]:
            b = QPushButton(caption)
            b.clicked.connect(action)
            buttons.addWidget(b)
        row = QHBoxLayout()
        planner.addLayout(row)
        self.kind = QComboBox()
        self.kind.addItems(KINDS)
        row.addWidget(self.kind)
        self.title = QLineEdit()
        self.title.setMaxLength(500)
        self.title.setPlaceholderText("Title or quick note")
        self.title.returnPressed.connect(self.add)
        row.addWidget(self.title)
        schedule = QHBoxLayout()
        planner.addLayout(schedule)
        self.dated = QCheckBox("Alert")
        schedule.addWidget(self.dated)
        self.date = QDateTimeEdit(QDateTime.currentDateTime().addSecs(3600))
        self.date.setCalendarPopup(True)
        self.date.setDisplayFormat("dd MMM yyyy  HH:mm")
        self.date.setEnabled(False)
        self.dated.toggled.connect(self.date.setEnabled)
        self.kind.currentTextChanged.connect(
            lambda k: self.dated.setChecked(k not in ("Task", "Note"))
        )
        schedule.addWidget(self.date)
        add = QPushButton("Add")
        add.clicked.connect(self.add)
        schedule.addWidget(add)
        focus = self.page("Focus")
        focus.addWidget(
            QLabel(
                "Pomodoro · 25 minutes of focus, then a 5-minute break.\nDismiss each alarm to begin the next phase. Stop to end."
            )
        )
        start = QPushButton("Start Pomodoro")
        start.clicked.connect(self.pomodoro)
        focus.addWidget(start)
        focus.addStretch()
        ai = self.page("Gemini")
        ai.addWidget(
            QLabel("Only your question is sent to Google. Avoid sensitive information.")
        )
        self.answer = QTextEdit()
        self.answer.setReadOnly(True)
        ai.addWidget(self.answer)
        self.prompt = QLineEdit()
        self.prompt.setPlaceholderText("Ask Gemini")
        self.prompt.setMaxLength(8000)
        self.prompt.returnPressed.connect(self.ask)
        ai.addWidget(self.prompt)
        self.send = QPushButton("Send")
        self.send.clicked.connect(self.ask)
        ai.addWidget(self.send)
        system = self.page("System")
        self.stats = QLabel()
        system.addWidget(self.stats)
        self.light = QCheckBox("Light appearance")
        self.light.setChecked(host.cfg.light)
        self.light.toggled.connect(self.appearance)
        system.addWidget(self.light)
        system.addStretch()
        self.monitor = QTimer(self, interval=2000)
        self.monitor.timeout.connect(self.sample)
        self.tabs.currentChanged.connect(self.tab_changed)
        host.shelf.changed.connect(self.refresh)
        QShortcut(QKeySequence("Ctrl+F"), self).activated.connect(self.focus_search)
        for button in self.findChildren(QPushButton):
            button.setAutoDefault(False)
        self.style_panel()

    def page(self, name: str) -> QVBoxLayout:
        page = QWidget()
        self.tabs.addTab(page, name)
        return QVBoxLayout(page)

    def style_panel(self) -> None:
        self.setStyleSheet(f"""
        QWidget {{background:{theme.BLACK};color:{theme.WHITE};font:10pt 'Segoe UI';}}
        QTabWidget::pane {{border:0;}}
        QTabBar::tab,QPushButton,QLineEdit,QTextEdit,QListWidget,QComboBox,QDateTimeEdit {{
        padding:8px;border:2px solid transparent;border-radius:10px;background:{theme.CARD};}}
        QPushButton,QTabBar::tab:selected {{color:{theme.BLUE};font-weight:600;}}
        QPushButton:hover,QListWidget::item:selected {{background:{theme.PRESS};color:{theme.WHITE};}}
        QWidget:focus {{border-color:{theme.BLUE};}}
        QListWidget::item {{padding:6px;}}
        """)

    def appearance(self, value: bool) -> None:
        self.host.cfg.light = value
        theme.apply(value)
        self.style_panel()
        self.host.save()
        self.host.update()

    def focus_search(self) -> None:
        self.tabs.setCurrentIndex(0)
        self.query.setFocus()
        self.query.selectAll()

    def tab_changed(self) -> None:
        self.monitor.stop()
        self.status.clear()
        if self.tabs.currentIndex() == 3 and self.isVisible():
            psutil.cpu_percent()
            self.stats.setText("Measuring CPU and memory…")
            self.monitor.start()

    def sample(self) -> None:
        mem = psutil.virtual_memory()
        self.stats.setText(
            f"CPU   {psutil.cpu_percent():.0f}%\n\nMemory   {mem.percent:.0f}%   ·   {mem.available / 2**30:.1f} GiB available"
        )

    def present(self) -> None:
        self.show()
        self.raise_()
        self.activateWindow()
        self.tab_changed()
        self.refresh()
        if self.host.planner.readonly:
            self.status.setText(
                "Cannot read planner.json. Saved data has been protected."
            )

    def hideEvent(self, event: object) -> None:
        self.monitor.stop()

    def refresh(self) -> None:
        if not self.isVisible():
            return
        self.results.clear()
        self.rows: list[int | str] = []
        q = self.query.text().strip()
        for i, e in sorted(
            enumerate(self.host.planner.entries),
            key=lambda pair: (pair[1].done, pair[1].due or float("inf")),
        ):
            if e.matches(q):
                self.rows.append(i)
                self.results.addItem(
                    f"{'✓ ' if e.done else ''}{e.kind}   {e.title}   {e.date}"
                )
        if q:
            for item in self.host.shelf.items:
                if all(
                    word in (item.name + " " + item.text).casefold()
                    for word in q.casefold().split()
                ):
                    self.rows.append(item.uid)
                    self.results.addItem(
                        "File Shelf   "
                        + (item.text or item.name).replace("\n", " ")[:100]
                    )
        self.status.setText(
            f"{len(self.rows)} results"
            if q
            else "Double-click to mark done. Alerts require the app to be running."
        )

    def insert(self, entries: list[Entry]) -> bool:
        try:
            count = self.host.planner.add(entries)
        except OSError:
            self.status.setText("Could not save the planner.")
            return False
        self.query.clear()
        self.refresh()
        self.status.setText(f"Added {count} new entries.")
        return bool(count)

    def add(self) -> None:
        text = self.title.text().strip()
        if not text:
            return
        due = self.date.dateTime().toSecsSinceEpoch() if self.dated.isChecked() else 0
        if (self.dated.isChecked() and due <= 0) or (
            self.kind.currentText() == "Reminder" and not due
        ):
            self.status.setText("Select an alert date after 1970.")
            return
        if self.insert([Entry(self.kind.currentText(), text, due)]):
            self.title.clear()

    def activate(self) -> None:
        self.change(False)

    def remove(self) -> None:
        self.change(True)

    def change(self, remove: bool) -> None:
        row = self.results.currentRow()
        if row < 0:
            return
        idx = self.rows[row]
        if isinstance(idx, str):
            if remove:
                self.status.setText("Remove this item from File Shelf.")
            else:
                self.host.shelf.transfer(idx, self, "copy")
            return
        items = self.host.planner.entries.copy()
        if remove:
            if (
                QMessageBox.question(self, "Study", "Remove this entry?")
                != QMessageBox.StandardButton.Yes
            ):
                return
            items.pop(idx)
        else:
            items[idx] = replace(items[idx], done=not items[idx].done)
        try:
            self.host.planner.store(items)
        except OSError:
            self.status.setText("Could not save the planner.")
            return
        self.refresh()

    def import_file(self) -> None:
        name, _ = QFileDialog.getOpenFileName(
            self, "Import calendar", "", "Calendar (*.ics)"
        )
        if not name:
            return
        try:
            path = Path(name)
            if path.stat().st_size > 2_000_000:
                raise ValueError
            self.insert(calendar(path.read_text("utf-8-sig")))
        except (OSError, ValueError, OverflowError):
            self.status.setText(
                "Use a UTF-8 calendar under 2 MB with one-time local or UTC events."
            )

    def pomodoro(self) -> None:
        if self.host.timer.total or self.host.finished:
            self.status.setText("Stop or dismiss the current timer first.")
            return
        self.host.focus_phase = "Work"
        self.host.start_timer(1500)
        self.hide()

    def ask(self) -> None:
        question = self.prompt.text().strip()
        if not question or not self.send.isEnabled():
            return
        self.send.setEnabled(False)
        self.prompt.setEnabled(False)
        self.answer.setPlainText("Waiting for Gemini…")

        def done(text: str) -> None:
            self.answer.setPlainText(text)
            self.prompt.setEnabled(True)
            self.send.setEnabled(True)

        self.host.engine.job(
            "gemini",
            lambda: gemini.ask(question),
            done,
            fail=lambda: done("Could not contact Gemini. Try again."),
        )
