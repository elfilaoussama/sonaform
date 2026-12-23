"""A modeless software update panel. Closing it never cancels a transfer."""
from datetime import datetime
import re
import sys

from PySide6.QtCore import Qt
from PySide6.QtGui import QPainter, QColor
from PySide6.QtWidgets import QCheckBox, QDialog, QProgressBar, QPushButton, QTextBrowser

from .art import Choice, ACCENT
from .runtime import VERSION
from .widgets import label, panel, box, divider, symbol, button


def highlights(notes):
    # Present only the user-facing introduction, without distribution links.
    intro = re.split(r"(?im)^#{1,3}\s+Download Sonaform\b", notes, maxsplit=1)[0]
    intro = re.sub(r"(?im)^#{1,3}\s+What[’']s new[^\n]*", "", intro)
    intro = re.sub(r"\[([^\]]+)\]\(https?://[^)]+\)", r"\1", intro)
    return "\n".join(line for line in intro.replace("**", "").splitlines()
                     if not re.search(r"(?i)github|https?://", line)).strip()


def show_history(parent, updates):
    dlg = QDialog(parent)
    dlg.setObjectName("root")
    dlg.setWindowTitle("What’s new")
    dlg.setWindowFlag(Qt.WindowContextHelpButtonHint, False)
    layout = box(dlg, 18, 12)
    layout.addWidget(label("What’s new", "brand"))
    notes = QTextBrowser()
    notes.setStyleSheet("background: white; border: 1px solid #e4e1da; border-radius: 12px; padding: 14px;")
    text = (f"Sonaform {VERSION}   ·   Installed\n\n"
            "Choose when to download updates and keep working until you’re ready. "
            "Open Help for a quick guide and keyboard shortcuts.\n\n"
            "Sonaform 1.1.1\n\nGet notified when a new version is available.\n\n"
            "Sonaform 1.1.0\n\nTranscribe recordings and export subtitles on your computer.")
    if updates.target:
        text = (f"Sonaform {updates.target}   ·   Available\n\n"
                + (highlights(updates.settings.value("notes", "", type=str)) or "No release notes provided.") + "\n\n" + text)
    notes.setPlainText(text)
    layout.addWidget(notes)
    dlg.resize(460, 380)
    dlg.exec()
    dlg.deleteLater()


class Switch(QCheckBox):
    def __init__(self, title, value, setter):
        super().__init__()
        self.setAccessibleName(title)
        self.setFixedSize(48, 30)
        self.setCursor(Qt.PointingHandCursor)
        self.setChecked(value)
        self.toggled.connect(setter)

    def hitButton(self, pos):
        return self.rect().contains(pos)

    def paintEvent(self, event):
        with QPainter(self) as p:
            p.setRenderHint(QPainter.Antialiasing)
            if self.hasFocus():
                p.setPen(QColor(ACCENT))
                p.drawRoundedRect(0, 0, 47, 29, 14, 14)
            p.setPen(Qt.NoPen)
            p.setOpacity(1 if self.isEnabled() else 0.42)
            p.setBrush(QColor("#cf4219" if self.isEnabled() and self.isChecked() else "#a0a4b1"))
            p.drawRoundedRect(3, 4, 42, 22, 11, 11)
            p.setBrush(Qt.white)
            p.drawEllipse(26 if self.isChecked() else 6, 7, 16, 16)


class UpdatePanel(QDialog):
    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self.u = u = window.updates
        self.setWindowTitle("Software updates")
        self.setObjectName("root")
        self.setMinimumWidth(468)
        self.setWindowFlag(Qt.WindowContextHelpButtonHint, False)
        self.resize(504, 520)
        col = box(self, (22, 18, 22, 18), 14)
        header = box(horizontal=True)
        header.addWidget(label("Software updates", "brand"))
        header.addStretch()
        header.addWidget(button("What’s new", "clock", lambda: show_history(self, self.u), "flat"))
        col.addLayout(header)
        card = panel("card")
        body = box(card, 18, 12)
        status = box(horizontal=True, spacing=14)
        status.addWidget(symbol("logo", 44))
        info = box(spacing=3)
        self.title = label("", "lead")
        self.subtitle = label("", "note")
        info.addWidget(self.title)
        info.addWidget(self.subtitle)
        status.addLayout(info, 1)
        body.addLayout(status)
        self.bar = QProgressBar()
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(6)
        body.addWidget(self.bar)
        self.message = label("", "note")
        self.message.setWordWrap(True)
        body.addWidget(self.message)
        actions = box(horizontal=True, spacing=10)
        self.action = QPushButton()
        self.action.setObjectName("primary")
        self.action.setFixedHeight(40)
        self.action.clicked.connect(self.act)
        self.action.setCursor(Qt.PointingHandCursor)
        actions.addWidget(self.action, 1)
        self.later = QPushButton("Later")
        self.later.clicked.connect(self.hide)
        self.later.setFixedHeight(40)
        actions.addWidget(self.later)
        body.addLayout(actions)
        col.addWidget(card)
        if not window.managed:
            options = panel("card")
            rows = box(options, (18, 6, 18, 6))

            def row(title, hint, control):
                line = box(margin=(0, 10, 0, 10), horizontal=True, spacing=10)
                text = box(spacing=2)
                text.addWidget(label(title, "strong"))
                detail = label(hint, "note")
                text.addWidget(detail)
                line.addLayout(text, 1)
                line.addWidget(control)
                rows.addLayout(line)
                return detail

            self.daily = Switch("Check for updates automatically", u.automatic(), u.set_automatic)
            row("Check for updates automatically", "Once a day while Sonaform is open.", self.daily)
            if u.enabled:
                rows.addWidget(divider())
                download = Switch("Download updates automatically", u.settings.value("download", False, type=bool),
                                  lambda v: u.settings.setValue("download", v))
                hint = row("Download updates automatically", "", download)

                def allow_download(enabled):
                    download.setEnabled(enabled)
                    hint.setText("Keep working while updates download." if enabled
                                 else "Turn on automatic checks to use this.")

                allow_download(self.daily.isChecked())
                self.daily.toggled.connect(allow_download)
                if sys.platform != "linux":
                    rows.addWidget(divider())
                    install = Switch("Install when I quit", u.settings.value("onExit", False, type=bool),
                                     lambda v: u.settings.setValue("onExit", v))
                    row("Install when I quit", "Only after your work is saved.", install)
            rows.addWidget(divider())
            self.track = Choice("layers")
            self.track.setAccessibleName("Update channel")
            self.track.addItems(["Stable", "Beta"])
            self.track.setCurrentIndex(int(u.beta()))
            self.track.setFixedWidth(126)
            self.track.activated.connect(lambda i: u.switch_channel(bool(i)) if bool(i) != u.beta() else None)
            row("Update channel", "Choose Beta to try new features early.", self.track)
            col.addWidget(options)
        col.addStretch()
        u.changed.connect(self.refresh)
        self.refresh()
        self.adjustSize()

    def act(self):
        u = self.u
        if u.phase == "ready":
            self.window.restart_for_update()
        elif u.phase == "loading":
            u.cancel.set()
        elif u.enabled and u.target and u.phase in {"available", "error", "paused"}:
            u.download()
        else:
            u.check(True)

    def refresh(self):
        u = self.u
        state = u.phase
        checked = u.settings.value("checked", 0, type=int)
        last = datetime.fromtimestamp(checked).strftime("Last checked %d %b, %H:%M") if checked else "No checks yet"
        self.subtitle.setText(f"Version {VERSION}    ·    {last}")
        busy = state in {"checking", "loading", "verifying", "installing"}
        if hasattr(self, "track"):
            self.track.setEnabled(not busy and state != "ready")
        title, action = {
            "idle": ("Sonaform", "Check for updates"),
            "checking": ("Looking for updates…", "Checking…"),
            "current": ("You’re up to date", "Check for updates"),
            "offline": ("Updates unavailable", "Try again"),
            "available": (f"Sonaform {u.target} is available", "Download update"),
            "loading": (f"Downloading {u.target}", "Pause"),
            "paused": ("Download paused", "Resume download"),
            "verifying": ("Preparing your update", "Verifying…"),
            "error": ("Update incomplete", "Retry download"),
            "ready": (f"Sonaform {u.target} is ready", "Open installer" if sys.platform == "linux" else "Restart and update"),
            "installing": ("Installing…", "Installing…"),
        }[state]
        self.bar.setVisible(busy)
        self.bar.setAccessibleName(title)
        done, total = u.amount
        self.bar.setRange(0, 100 if total and state == "loading" else 0)
        message = u.message
        if state == "loading" and total:
            self.bar.setValue(done * 100 // total)
            message = f"{done / 1048576:.1f} of {total / 1048576:.1f} MB   ·   {done * 100 // total}%"
        if state == "ready" and not message:
            message = "Verified and ready. Finish your work and export any edits first."
        if self.window.managed:
            title, message = "Managed updates", f"Get updates through {self.window.managed}."
        elif state == "available" and not u.enabled:
            message, action = "Update through your original installation source.", "Check again"
        self.title.setText(title)
        self.message.setVisible(bool(message))
        self.message.setText(message)
        self.action.setText(action)
        self.action.setEnabled(not busy or state == "loading")
        self.action.setVisible(not self.window.managed)
        self.later.setVisible(state in {"available", "ready"})
