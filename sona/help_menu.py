"""Help commands shared by mouse, keyboard and assistive technology."""
import sys

from PySide6.QtCore import Qt, QPoint, QSize
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import QComboBox, QDialog, QMenu, QPlainTextEdit, QPushButton

from .art import icon
from .runtime import FROZEN, RESOURCES, VERSION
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

    def page(self, title, entries, *, licenses=False):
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
        actions = box(horizontal=True)
        if licenses:
            show = QPushButton("Third-party licenses")
            show.setCursor(Qt.PointingHandCursor)
            show.clicked.connect(lambda: self.licenses(dialog))
            actions.addWidget(show)
        actions.addStretch()
        actions.addWidget(close)
        layout.addLayout(actions)
        dialog.resize(450, layout.sizeHint().height())
        dialog.exec()
        dialog.deleteLater()

    def guide(self):
        self.page("Getting started", [
            ("Open a recording", "Drop in an audio or video file, or choose Browse files. "
             "For videos, Sonaform uses the first audio track.", "folder"),
            ("Transcribe", "Balanced adapts to your language and device. Try Fast for a draft "
             "without a download. For Moroccan speech, select Moroccan Darija (beta).", "wave"),
            ("Review the text", "Double-click a line to edit it. Check names and numbers. "
             "You can add tricky names to Vocabulary before transcribing.", "file"),
            ("Save your work", "Open Drafts to recover recent text or turn off autosave. "
             "Export a permanent copy. Copy and Export include every line.", "save"),
        ])

    def shortcuts(self):
        mod = "⌘" if sys.platform == "darwin" else "Ctrl + "
        enter = "Return" if sys.platform == "darwin" else "Enter"
        self.page("Keyboard shortcuts", [
            ("Open a recording", mod + "O", None),
            ("Start transcription", mod + enter, None),
            ("Find in transcript", mod + "F", None),
            ("Save draft or export in private mode", mod + "S", None),
            ("Export plain text", mod + "Shift + S", None),
            ("Getting started", "F1", None),
            ("Keyboard shortcuts", mod + "/", None),
        ])

    def about(self):
        self.page("About Sonaform", [
            ("Sonaform", f"Version {VERSION}", "logo"),
            ("Your recordings stay private", "Sonaform turns audio and video into editable text "
             "and subtitles on this computer.", "wave"),
        ], licenses=True)

    def licenses(self, parent):
        folder = RESOURCES / ("notices" if FROZEN else "packaging/licenses")
        dialog = QDialog(parent)
        dialog.setWindowTitle("Third-party licenses")
        layout = box(dialog, 18, 12)
        picker = QComboBox()
        picker.setAccessibleName("Component")
        body = QPlainTextEdit()
        body.setReadOnly(True)
        body.setAccessibleName("License text")
        for path in sorted(folder.rglob("*")):
            if path.is_file():
                picker.addItem(path.relative_to(folder).as_posix(), str(path))

        def display():
            from pathlib import Path
            try:
                body.setPlainText(Path(picker.currentData()).read_text("utf8", errors="replace"))
            except (OSError, TypeError):
                body.setPlainText("License text unavailable.")

        picker.currentIndexChanged.connect(display)
        display()
        layout.addWidget(picker)
        layout.addWidget(body)
        done = QPushButton("Done")
        done.clicked.connect(dialog.accept)
        layout.addWidget(done, 0, Qt.AlignRight)
        dialog.resize(620, 420)
        dialog.exec()
        dialog.deleteLater()


def help_button(window):
    button = QPushButton(icon("help"), "Help")
    button.setIconSize(QSize(18, 18))
    button.setAccessibleName("Help")
    button.setToolTip("Help")
    button.setObjectName("helpButton")
    button.setCursor(Qt.PointingHandCursor)
    button.setMenu(HelpMenu(window, button))
    return button
