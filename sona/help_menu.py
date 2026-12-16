"""Help commands shared by mouse, keyboard and assistive technology."""
import sys

from PySide6.QtCore import Qt, QPoint, QSize
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import QDialog, QMenu, QPushButton

from .art import icon
from .runtime import VERSION
from .widgets import box, divider, label, panel, symbol


class HelpMenu(QMenu):
    def __init__(self, window, anchor):
        super().__init__(anchor)
        self.window = window
        self.anchor = anchor
        self.setObjectName("helpMenu")
        self.setAccessibleName("Help")
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setMinimumWidth(260)
        self.command("guide", "Getting started", self.guide, "F1")
        self.command("keyboard", "Keyboard shortcuts", self.shortcuts, "Ctrl+/")
        self.addSeparator()
        self.command("spark", "What’s new", window.whats_new)
        self.update_action = self.command("refresh", "Check for updates…", self.check)
        self.command("info", "About Sonaform", self.about)
        self.aboutToShow.connect(self.prepare)

    def command(self, key, title, slot, shortcut=None):
        action = self.addAction(icon(key), title)
        action.triggered.connect(slot)
        if shortcut:
            action.setShortcut(QKeySequence(shortcut))
            action.setShortcutVisibleInContextMenu(True)
            self.window.addAction(action)
        return action

    def prepare(self):
        busy = self.window.updates.phase in {"loading", "paused", "verifying", "ready", "installing"}
        self.update_action.setText("Software updates…" if self.window.managed or busy else "Check for updates…")

    def showEvent(self, event):
        super().showEvent(event)
        anchor = self.anchor
        point = anchor.mapToGlobal(QPoint(anchor.width() - self.width(), anchor.height() + 6))
        screen = anchor.screen().availableGeometry()
        if point.y() + self.height() > screen.bottom():
            point.setY(anchor.mapToGlobal(QPoint(0, -self.height() - 6)).y())
        self.move(max(screen.left(), min(point.x(), screen.right() - self.width() + 1)),
                  max(screen.top(), point.y()))

    def check(self):
        self.window.view_update()
        if not self.window.managed and self.window.updates.phase != "paused":
            self.window.updates.check(True)

    def page(self, title, entries):
        dialog = QDialog(self.window)
        dialog.setWindowTitle(title)
        dialog.setObjectName("root")
        dialog.setWindowFlag(Qt.WindowContextHelpButtonHint, False)
        layout = box(dialog, 22, 16)
        layout.addWidget(label(title, "brand"))
        card = panel("card")
        items = box(card, (18, 4, 18, 4))
        for index, (heading, text, key) in enumerate(entries):
            if index:
                items.addWidget(divider())
            row = box(margin=(0, 13, 0, 13), spacing=14, horizontal=True)
            if key:
                row.addWidget(symbol(key, 36 if key == "logo" else 21))
                copy = box(spacing=4)
                copy.addWidget(label(heading, "lead"))
                hint = label(text, "muted")
                hint.setWordWrap(True)
                copy.addWidget(hint)
                row.addLayout(copy, 1)
            else:
                row.addWidget(label(heading, "strong"), 1)
                row.addWidget(label(text, "keycap"))
            items.addLayout(row)
        layout.addWidget(card)
        close = QPushButton("Done")
        close.clicked.connect(dialog.accept)
        close.setCursor(Qt.PointingHandCursor)
        close.setDefault(True)
        layout.addWidget(close, 0, Qt.AlignRight)
        dialog.resize(450, layout.sizeHint().height())
        dialog.exec()
        dialog.deleteLater()

    def guide(self):
        self.page("Getting started", [
            ("Open a recording", "Drop in an audio or video file, or choose Browse files. "
             "For videos, Sonaform uses the first audio track.", "folder"),
            ("Transcribe", "Start with the recommended model and choose Transcribe. "
             "If the recording switches languages, try Mixed languages.", "wave"),
            ("Review the text", "Double-click a line to edit it. Check names and numbers. "
             "You can add tricky names to Vocabulary before transcribing.", "file"),
            ("Save your work", "Choose Export to save the full transcript or subtitles. "
             "Export your edits before you close Sonaform.", "save"),
        ])

    def shortcuts(self):
        mod = "⌘" if sys.platform == "darwin" else "Ctrl + "
        enter = "Return" if sys.platform == "darwin" else "Enter"
        self.page("Keyboard shortcuts", [
            ("Open a recording", mod + "O", None),
            ("Start transcription", mod + enter, None),
            ("Find in transcript", mod + "F", None),
            ("Save as plain text", mod + "S", None),
            ("Getting started", "F1", None),
            ("Keyboard shortcuts", mod + "/", None),
        ])

    def about(self):
        self.page("About Sonaform", [
            ("Sonaform", f"Version {VERSION}", "logo"),
            ("Your recordings stay private", "Sonaform turns audio and video into editable text "
             "and subtitles on this computer.", "wave"),
        ])


def help_button(window):
    button = QPushButton(icon("help"), "Help")
    button.setIconSize(QSize(18, 18))
    button.setAccessibleName("Help")
    button.setToolTip("Help")
    button.setObjectName("helpButton")
    button.setCursor(Qt.PointingHandCursor)
    button.setMenu(HelpMenu(window, button))
    return button
