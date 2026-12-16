"""Sona desktop application. Run with python -m sona."""
import json
from pathlib import Path
import sys

from PySide6.QtCore import QUrl, Qt, QProcess, QTimer, QSaveFile, QIODevice, QSize
from PySide6.QtGui import QDesktopServices, QShortcut, QKeySequence
from PySide6.QtWidgets import (
    QApplication, QWidget, QCheckBox, QProgressBar, QStackedWidget, QLineEdit,
    QMessageBox, QFileDialog, QMenu, QAbstractItemView, QScrollArea, QFrame, QInputDialog,
)

from .art import Choice, Paper, icon
from .models import MODELS, ROOT, present
from .runtime import RESOURCES, detect, worker_command, VERSION
from .updates import Updates, RELEASES, managed_install
from .transcript import Cue, timestamp, render
from .widgets import (label, symbol, button, box, panel, divider, DropArea,
                      TranscriptTable, LANGUAGES)

MEDIA = ("Audio and video (*.wav *.mp3 *.m4a *.aac *.ogg *.oga *.opus *.flac *.wma "
         "*.aif *.aiff *.mp4 *.m4v *.mov *.mkv *.webm *.avi *.mpeg *.mpg *.wmv "
         "*.mpga *.3gp *.3gpp *.mts *.ts *.amr *.m4b *.caf *.weba);;All files (*)")
FORMATS = {"txt": "Plain text", "srt": "SubRip subtitles", "vtt": "WebVTT subtitles",
           "json": "Timestamped JSON"}


class Window(QWidget):
    def __init__(self):
        super().__init__()
        self.setObjectName("root")
        self.profile = detect()
        self.setWindowTitle("Sonaform")
        self.setWindowIcon(icon("logo"))
        self.setAcceptDrops(True)
        self.setMinimumSize(414, 430)
        self.show_results = False
        screen = self.screen().availableGeometry()
        self.resize(min(1110, screen.width() - 32), min(760, screen.height() - 52))
        self.path = None
        self.job = None
        self.dirty = False
        self.cues = []
        self.language = ""
        self.setStyleSheet(Path(__file__).with_name("style.qss").read_text(encoding="utf-8"))
        layout = box(self)
        self.managed = managed_install()
        self.new_version = ""
        self.updates = Updates(self)
        self.updates.completed.connect(self.update_result)
        self.top = self.header()
        layout.addWidget(self.top)
        body = box(margin=(26, 24, 26, 26), spacing=20, horizontal=True)
        self.body = body
        self.left = QScrollArea()
        self.left.setObjectName("sourceScroll")
        self.left.setWidgetResizable(True)
        self.left.setFrameShape(QFrame.NoFrame)
        self.left.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.left.setWidget(self.settings())
        self.left.setMinimumWidth(338)
        self.right = self.output()
        body.addWidget(self.left, 2)
        body.addWidget(self.right, 3)
        layout.addLayout(body, 1)
        self.model_hint()
        self.reset()
        QShortcut(QKeySequence.Open, self, activated=self.browse)
        QShortcut(QKeySequence.Save, self, activated=lambda: self.export("txt"))
        QShortcut(QKeySequence.Find, self, activated=self.find)
        QShortcut(QKeySequence("Ctrl+Return"), self, activated=self.start)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        compact = self.height() < 710
        self.top.setFixedHeight(54 if compact else 72)
        outer = (20, 10, 20, 12) if compact else (26, 24, 26, 26)
        inner = (19, 10, 19, 14) if compact else (23, 20, 23, 23)
        self.body.setContentsMargins(*outer)
        self.form.setContentsMargins(*inner)
        self.drop.compact(compact)
        short = self.height() < 590
        self.drop.wave.setVisible(not short)
        self.drop.setMinimumHeight(111 if short else (150 if compact else 191))
        self.left.widget().setMinimumHeight(473 if short else 512)
        self.reflow()

    def switch_panel(self):
        self.show_results = not self.show_results
        self.reflow()

    def reflow(self):
        narrow = self.width() < 835
        self.privacy.setVisible(not narrow)
        self.toggle.setVisible(narrow)
        self.toggle.setText("Recording" if self.show_results else "Transcript")
        self.left.setMaximumWidth(16777215 if narrow else 452)
        self.left.setVisible(not narrow or not self.show_results)
        self.right.setVisible(not narrow or self.show_results)

    def header(self):
        top = panel("top")
        top.setFixedHeight(72)
        row = box(top, (22, 0, 22, 0), 10, True)
        row.addWidget(symbol("logo", 37))
        row.addWidget(label("Sonaform", "brand"))
        row.addStretch()
        self.privacy = label("●   On-device processing", "privacy")
        self.privacy.setFixedHeight(32)
        self.privacy.setToolTip("Your recordings stay on this computer.")
        self.toggle = button("Transcript", "file", self.switch_panel, "flat")
        row.addWidget(self.privacy)
        row.addWidget(self.toggle)
        self.help_button = button("Help", "help", self.help_menu, "flat")
        row.addWidget(self.help_button)
        return top

    def settings(self):
        card = panel("card")
        card.setMinimumSize(326, 512)
        col = box(card, (23, 20, 23, 23))
        self.form = col
        title = label("New transcription", "title")
        title.setFixedHeight(36)
        col.addWidget(title)
        col.addSpacing(15)
        self.drop = DropArea()
        self.drop.browse.connect(self.browse)
        self.drop.remove.connect(lambda: self.select(None))
        col.addWidget(self.drop, 3)
        col.addSpacing(18)
        self.lang = Choice("globe")
        self.lang.addItem("Auto-detect", "")
        self.lang.addItem("Mixed languages (beta)", "mixed")
        for code, name in LANGUAGES.items():
            self.lang.addItem(name, code)
        self.lang.setMaxVisibleItems(12)
        self.model = Choice("layers")
        for name, desc in {"tiny": "Fast draft", "base": "Everyday", "small": "Detailed",
                           "turbo": "Large v3 Turbo", "large-v3": "Full model"}.items():
            self.model.addItem(f"{name.title()}   ·   {desc}", name)
        self.model.setCurrentIndex(self.model.findData(self.profile.model))
        self.model.currentIndexChanged.connect(self.model_hint)
        for i, (field, choice) in enumerate([("Spoken language", self.lang),
                                             ("Transcription model", self.model)]):
            if i:
                col.addSpacing(14)
            col.addWidget(label(field, "strong"))
            choice.setAccessibleName(field)
            col.addSpacing(6)
            col.addWidget(choice)
        self.hint = label("", "note")
        col.addSpacing(6)
        col.addWidget(self.hint)
        col.addSpacing(13)
        self.vad = QCheckBox("Filter out silence")
        self.vad.setCursor(Qt.PointingHandCursor)
        self.vad.setChecked(True)
        self.vad.setToolTip("Skip non-speech sections. Turn off for quiet or faint recordings.")
        options = box(horizontal=True, spacing=4)
        options.addWidget(self.vad)
        options.addStretch()
        self.terms = ""
        self.vocabulary = button("Vocabulary", "file", self.set_terms, "flat")
        self.vocabulary.setToolTip("Hint at names or technical terms for this recording")
        self.vocabulary.setFixedHeight(24)
        options.addWidget(self.vocabulary)
        col.addLayout(options)
        col.addSpacing(17)
        self.action = button("Transcribe", "wave", self.run_or_cancel, "primary", "white")
        self.action.setFixedHeight(46)
        self.action.setIconSize(QSize(20, 20))
        self.action.setToolTip("Choose a file to begin")
        self.action.setEnabled(False)
        col.addWidget(self.action)
        return card

    def output(self):
        card = panel("card")
        col = box(card)
        bar = box(margin=(23, 20, 22, 16), spacing=9, horizontal=True)
        bar.addWidget(label("Transcript", "title"))
        bar.addStretch()
        self.copy_btn = button("Copy", "copy", self.copy)
        self.export_btn = button("Export", "save", self.export_menu)
        for w in [self.copy_btn, self.export_btn]:
            w.setFixedHeight(36)
            bar.addWidget(w)
        col.addLayout(bar)
        col.addWidget(divider())
        self.pages = QStackedWidget()
        blank = QWidget()
        center = box(blank, margin=12, spacing=8)
        center.addStretch()
        center.addWidget(Paper(), 0, Qt.AlignHCenter)
        self.empty_title = label("", "lead", True)
        self.empty_note = label("", "muted", True)
        self.empty_note.setWordWrap(True)
        center.addWidget(self.empty_title)
        center.addWidget(self.empty_note)
        center.addSpacing(32)
        center.addStretch()
        self.pages.addWidget(blank)
        results = QWidget()
        rows = box(results, (18, 14, 18, 8), 8)
        tools = box(horizontal=True, spacing=12)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Find in transcript")
        self.search.addAction(icon("search"), QLineEdit.LeadingPosition)
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self.filter_rows)
        tools.addWidget(self.search, 1)
        self.info = label("", "note")
        tools.addWidget(self.info)
        rows.addLayout(tools)
        self.table = TranscriptTable()
        self.table.cellChanged.connect(self.edited)
        rows.addWidget(self.table)
        self.pages.addWidget(results)
        col.addWidget(self.pages, 1)
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(6)
        self.progress.hide()
        col.addWidget(self.progress)
        col.addWidget(divider())
        foot = box(margin=(22, 16, 22, 16), spacing=8, horizontal=True)
        self.state = label("", "note")
        self.state.setWordWrap(True)
        self.duration_text = label("", "note")
        foot.addWidget(self.state, 1)
        foot.addWidget(symbol("clock", 16))
        foot.addWidget(self.duration_text)
        col.addLayout(foot)
        return card

    def help_menu(self):
        menu = QMenu(self)
        menu.addAction("Using Sonaform", self.help)
        menu.addSeparator()
        if self.managed:
            menu.addAction(f"Update through {self.managed}").setEnabled(False)
        else:
            if self.new_version:
                menu.addAction(f"View Sonaform {self.new_version}…", self.view_update)
            menu.addAction("Check for updates…", lambda: self.updates.check(manual=True))
            daily = menu.addAction("Check GitHub daily for updates")
            daily.setCheckable(True)
            daily.setChecked(self.updates.automatic())
            daily.toggled.connect(self.updates.set_automatic)
        menu.exec(self.help_button.mapToGlobal(self.help_button.rect().bottomLeft()))
        menu.deleteLater()

    def update_result(self, version, manual):
        if version is not None:
            self.new_version = version
            self.help_button.setText("Update" if version else "Help")
            self.help_button.setToolTip(f"Sonaform {version} is available" if version else "")
        if not manual:
            return
        if version is None:
            QMessageBox.information(self, "Couldn’t check for updates",
                "GitHub didn’t return a usable release. Try again later. You can keep working offline.")
        elif not version:
            QMessageBox.information(self, "You’re up to date", f"You’re using Sonaform {VERSION}.")
        else:
            self.view_update()

    def view_update(self):
        if not self.new_version:
            return
        note = ("If you use the Sonaform APT repository, update through Ubuntu. "
                if sys.platform == "linux" else "")
        dialog = QMessageBox(self)
        dialog.setWindowTitle("Sonaform update")
        dialog.setText(f"Sonaform {self.new_version} is available")
        dialog.setInformativeText(f"You’re using {VERSION}. {note}Finish transcribing, export your work "
                                  "and close Sonaform before installing. Opening GitHub won’t interrupt this session.")
        view = dialog.addButton("View release on GitHub", QMessageBox.AcceptRole)
        dialog.addButton("Later", QMessageBox.RejectRole)
        dialog.exec()
        if dialog.clickedButton() == view:
            if not QDesktopServices.openUrl(QUrl(f"{RELEASES}/tag/v{self.new_version}")):
                QMessageBox.information(self, "Open GitHub", f"Visit {RELEASES} in your browser.")

    def help(self):
        mod = "Cmd" if sys.platform == "darwin" else "Ctrl"
        QMessageBox.information(self, f"Sonaform {VERSION}",
            f"Recommended for this device  ·  {self.profile.model.title()}  ·  "
            f"{self.profile.threads} CPU threads\n\n"
            f"Open one recording ({mod}+O), select the language or use detection, then press "
            f"Transcribe ({mod}+Enter). For videos Sonaform reads the first audio track.\n\n"
            "Try Base for daily use and Small for a closer review. Turbo and Large-v3 are "
            "large optional downloads that may run slower than playback. Audio stays local.\n\n"
            "Mixed languages rechecks the language across speech windows. Short switches may be missed. "
            "Vocabulary hints can improve spelling or introduce incorrect words. Check the result.\n\n"
            f"Double-click text to edit it. Click outside the row to finish. {mod}+F filters rows. "
            f"Copy and Export always include all nonempty rows. {mod}+S saves plain text.\n\n"
            "Export before closing. Transcripts are kept in memory only.")

    def set_terms(self):
        dialog = QInputDialog(self)
        dialog.setWindowTitle("Vocabulary for this recording")
        dialog.setLabelText("Names and terms, separated by commas (300 characters)\n"
                            "Hints can change unrelated words. Review before export.")
        dialog.setTextValue(self.terms)
        dialog.findChild(QLineEdit).setMaxLength(300)
        if dialog.exec():
            self.terms = dialog.textValue().strip()
            self.vocabulary.setText("Vocabulary ✓" if self.terms else "Vocabulary")

    def model_hint(self):
        name = self.model.currentData()
        note = "Recommended  ·  " if name == self.profile.model else ""
        if name in ("large-v3", "turbo"):
            note = "Heavy  ·  "
        self.hint.setText(note + ("Ready offline" if present(name) else
                                  f"Download on use  ·  {MODELS[name][-1]} MB"))

    def reset(self):
        self.pages.setCurrentIndex(0)
        self.empty_title.setText("Ready when you are" if self.path else "Your transcript starts here")
        self.empty_note.setText("Click Transcribe to turn speech into editable text." if self.path else
                                "Add a recording to get editable text and timestamps.")
        self.table.setRowCount(0)
        self.cues.clear()
        self.search.clear()
        self.language = ""
        self.dirty = False
        self.duration = 0
        self.duration_text.setText("00:00:00")
        self.state.setText("Ready to transcribe" if self.path else "Waiting for a file")
        self.state.setToolTip("")
        self.outputs_enabled(False)

    def outputs_enabled(self, enabled):
        self.export_btn.setEnabled(enabled)
        self.copy_btn.setEnabled(enabled)

    def discard(self):
        return not self.dirty or QMessageBox.question(
            self, "Discard transcript?", "This transcript has unsaved changes. Discard it?",
            QMessageBox.Discard | QMessageBox.Cancel, QMessageBox.Cancel) == QMessageBox.Discard

    def browse(self):
        if self.job:
            return
        path, _ = QFileDialog.getOpenFileName(self, "Select audio or video", "", MEDIA)
        if path:
            self.select(Path(path))

    def select(self, path):
        if self.job:
            return
        try:
            if path and (not path.is_file() or not path.stat().st_size):
                raise ValueError("Choose a nonempty audio or video file.")
            size = path.stat().st_size if path else 0
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, "Cannot open file", str(exc))
            return
        if not self.discard():
            return
        self.path = path
        self.terms = ""
        self.vocabulary.setText("Vocabulary")
        self.show_results = False
        self.reflow()
        self.drop.display(path, size)
        self.action.setEnabled(bool(path))
        self.action.setToolTip("Transcribe (Ctrl+Enter)" if path else "Choose a file to begin")
        self.reset()

    def dragEnterEvent(self, event):
        urls = event.mimeData().urls()
        if not self.job and len(urls) == 1 and urls[0].isLocalFile():
            event.acceptProposedAction()
            self.drop.highlight(True)

    def dragLeaveEvent(self, event):
        self.drop.highlight(False)

    def dropEvent(self, event):
        self.drop.highlight(False)
        event.acceptProposedAction()
        self.select(Path(event.mimeData().urls()[0].toLocalFile()))

    def run_or_cancel(self):
        if self.job:
            self.cancelled = True
            self.job.kill()
        else:
            self.start()

    def start(self):
        if self.job or not self.path:
            return
        model = self.model.currentData()
        if model in {"turbo", "large-v3"} and not present(model):
            answer = QMessageBox.question(
                self, "Download model?",
                f"{model.title()} needs a {MODELS[model][-1]} MB download from Hugging Face. "
                "It can be slow on CPUs and requires several GB of free memory. Continue?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if answer != QMessageBox.Yes:
                return
        if not self.discard():
            return
        self.reset()
        self.empty_title.setText("Processing your recording")
        self.show_results = True
        self.reflow()
        self.empty_note.setText("Text will appear here as speech is recognized.")
        self.state.setText("Starting…")
        self.action.setText("Cancel")
        self.action.setToolTip("Stop processing and keep any completed text")
        self.action.setIcon(icon("x", "white"))
        self.progress.setRange(0, 0)
        self.progress.show()
        for w in [self.drop, self.lang, self.model, self.vad, self.vocabulary]:
            w.setEnabled(False)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.cancelled = self.complete = False
        self.failure = ""
        self.job = QProcess(self)
        self.job.setWorkingDirectory(str(RESOURCES))
        self.job.readyReadStandardOutput.connect(self.receive)
        self.pid = 0
        self.job.started.connect(self.record_pid)
        self.job.finished.connect(self.finish)
        self.job.errorOccurred.connect(self.process_error)
        python, args = worker_command()
        self.job.start(python, [
            *args, str(self.path.absolute()), self.model.currentData(),
            self.lang.currentData(), str(int(self.vad.isChecked())), "--terms-stdin",
        ])
        # Avoid exposing names and jargon in process arguments or on disk.
        self.job.write(self.terms.encode("utf-8"))
        self.job.closeWriteChannel()

    def record_pid(self):
        self.pid = self.job.processId()

    def process_error(self, error):
        if error == QProcess.FailedToStart:
            self.failure = self.job.errorString()
            self.finish(-1)

    def receive(self):
        while self.job and self.job.canReadLine():
            line = bytes(self.job.readLine())
            try:
                event = json.loads(line)
            except ValueError:
                continue
            if "status" in event:
                self.state.setText(event["status"])
            if "duration" in event:
                self.duration = event["duration"]
                self.duration_text.setText(timestamp(self.duration)[:8])
            if "language" in event:
                self.language = LANGUAGES.get(event["language"], event["language"])
            if "cue" in event:
                cue = Cue(**event["cue"])
                self.pages.setCurrentIndex(1)
                self.cues.append(cue)
                self.table.blockSignals(True)
                self.table.append(cue)
                self.table.blockSignals(False)
                self.dirty = True
                if self.search.text():
                    self.filter_rows()
                else:
                    self.update_count(len(self.cues))
            if "position" in event and self.duration:
                pct = min(99, int(100 * event["position"] / self.duration))
                self.progress.setRange(0, 100)
                self.progress.setValue(pct)
                self.state.setText(f"Transcribing…  {pct}%")
            if "error" in event:
                self.failure = event["error"]
            if event.get("complete"):
                self.complete = True

    def finish(self, code, *_):
        self.receive()
        self.cleanup_partials()
        self.job.deleteLater()
        self.job = None
        self.show_results = True
        self.reflow()
        self.progress.hide()
        self.action.setText("Transcribe")
        self.action.setToolTip("Transcribe (Ctrl+Enter)")
        self.action.setIcon(icon("wave", "white"))
        self.model_hint()
        for w in [self.drop, self.lang, self.model, self.vad, self.vocabulary]:
            w.setEnabled(True)
        self.table.setEditTriggers(QAbstractItemView.DoubleClicked | QAbstractItemView.EditKeyPressed)
        self.outputs_enabled(bool(self.cues))
        if self.cancelled:
            self.state.setText("Cancelled · Partial transcript" if self.cues else "Cancelled")
            self.empty_title.setText("Transcription cancelled")
            self.empty_note.setText("Click Transcribe to start again.")
        elif code or self.failure or not self.complete:
            reason = self.failure or f"The worker stopped unexpectedly ({code}). Try Tiny or check the installation."
            self.state.setText("Stopped · Partial transcript" if self.cues else "Could not transcribe")
            self.empty_title.setText("Could not transcribe")
            self.empty_note.setText(reason)
            if self.cues:
                QMessageBox.warning(self, "Incomplete transcript", reason)
        else:
            self.state.setText("Complete  ·  Double-click text to edit")

    def cleanup_partials(self):
        folder = ROOT / self.model.currentData()
        for path in folder.glob(f".{self.pid}-*.part"):
            try:
                path.unlink()
            except OSError:
                pass

    def find(self):
        if self.cues:
            self.search.setFocus()
            self.search.selectAll()

    def update_count(self, count):
        suffix = "segment" if count == 1 else "segments"
        self.info.setText(f"{self.language}  ·  {count} {suffix}")

    def filter_rows(self):
        query = self.search.text().strip().casefold()
        count = 0
        for i, cue in enumerate(self.cues):
            match = query in cue.text.casefold()
            self.table.setRowHidden(i, not match)
            count += match
        self.update_count(count)

    def edited(self, row, column):
        if column == 1:
            self.cues[row].text = self.table.item(row, column).text()
            self.dirty = True
            self.table.resizeRowToContents(row)
            self.outputs_enabled(any(c.text.strip() for c in self.cues))
            self.filter_rows()

    def copy(self):
        QApplication.clipboard().setText(render(self.cues, "txt").rstrip())
        self.copy_btn.setText("Copied")
        QTimer.singleShot(1500, lambda: self.copy_btn.setText("Copy"))

    def export_menu(self):
        menu = QMenu(self)
        for kind, desc in FORMATS.items():
            menu.addAction(f"{desc}  (.{kind})", lambda checked=False, k=kind: self.export(k))
        menu.exec(self.export_btn.mapToGlobal(self.export_btn.rect().bottomLeft()))
        menu.deleteLater()

    def export(self, kind):
        if self.job or not self.cues:
            return
        # Commit an open cell editor before reading the cues on Ctrl+S.
        self.export_btn.setFocus()
        if not self.export_btn.isEnabled():
            return
        default = self.path.with_suffix("." + kind)
        name, _ = QFileDialog.getSaveFileName(self, "Save transcript", str(default),
                                              f"{FORMATS[kind]} (*.{kind})")
        if not name:
            return
        dest = Path(name)
        if dest.suffix.lower() != "." + kind:
            dest = Path(name + "." + kind)
            if dest.exists() and QMessageBox.question(self, "Replace file?",
                    f"Replace {dest.name}?", QMessageBox.Yes | QMessageBox.No,
                    QMessageBox.No) != QMessageBox.Yes:
                return
        try:
            if dest.exists() and self.path.samefile(dest):
                raise ValueError("Choose a different name to protect your original file.")
            file = QSaveFile(str(dest))
            data = render(self.cues, kind).encode("utf-8")
            if (not file.open(QIODevice.WriteOnly) or file.write(data) != len(data)
                    or not file.commit()):
                raise OSError(file.errorString())
        except (ValueError, OSError) as exc:
            QMessageBox.warning(self, "Cannot save transcript", str(exc))
            return
        self.dirty = False
        self.state.setText(f"Saved {kind.upper()}" + ("" if self.complete else "  ·  Partial transcript"))
        self.state.setToolTip(str(dest))

    def closeEvent(self, event):
        if self.job:
            if QMessageBox.question(self, "Stop transcription?",
                    "Stop processing and close? All unsaved text will be lost.",
                    QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
                event.ignore()
                return
            self.cancelled = True
            process = self.job
            process.kill()
            process.waitForFinished(3000)
        elif not self.discard():
            event.ignore()
            return
        event.accept()


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.styleHints().setColorScheme(Qt.ColorScheme.Light)
    window = Window()
    window.show()
    if not window.managed:
        window.updates.start()
    if len(sys.argv) == 2:
        window.select(Path(sys.argv[1]))
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
