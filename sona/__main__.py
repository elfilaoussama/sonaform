"""Sona desktop application. Run with python -m sona."""
import json
from pathlib import Path
import sys

from PySide6.QtCore import Qt, QProcess, QSettings, QTimer, QSaveFile, QIODevice, QSize
from PySide6.QtGui import QShortcut, QKeySequence
from PySide6.QtWidgets import (
    QApplication, QWidget, QCheckBox, QProgressBar, QStackedWidget, QLineEdit,
    QMessageBox, QFileDialog, QMenu, QAbstractItemView, QScrollArea, QFrame, QInputDialog,
)

from .art import Choice, Paper, icon
from . import acceleration, darija, nano, library
from .models import MODELS, ROOT, present
from .quality import MODES
from .runtime import RESOURCES, worker_command
from .updates import Updates, managed_install
from .update_panel import UpdatePanel, show_history
from .help_menu import help_button
from .transcript import Cue, timestamp, render
from .widgets import (label, symbol, button, box, panel, divider, DropArea,
                      TranscriptTable, LANGUAGES, fade_in)

MEDIA = ("Audio and video (*.wav *.mp3 *.m4a *.aac *.ogg *.oga *.opus *.flac *.wma "
         "*.aif *.aiff *.mp4 *.m4v *.mov *.mkv *.webm *.avi *.mpeg *.mpg *.wmv "
         "*.mpga *.3gp *.3gpp *.mts *.ts *.amr *.m4b *.caf *.weba);;All files (*)")
FORMATS = {"txt": "Plain text", "srt": "SubRip subtitles", "vtt": "WebVTT subtitles",
           "json": "Timestamped JSON"}


class Window(QWidget, library.Workspace):
    def __init__(self):
        super().__init__()
        self.setObjectName("root")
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
        self.init_workspace()
        self.setStyleSheet(Path(__file__).with_name("style.qss").read_text(encoding="utf-8"))
        layout = box(self)
        self.managed = managed_install()
        self.new_version = ""
        self.updates = Updates(self)
        self.updates.completed.connect(self.update_result)
        self.top = self.header()
        self.update_panel = None
        self.updates.changed.connect(self.update_badge)
        layout.addWidget(self.top)
        body = box(margin=(26, 24, 26, 26), spacing=20, horizontal=True)
        self.body = body
        self.left = panel("card")
        source = box(self.left)
        self.scroll = QScrollArea()
        self.scroll.setObjectName("sourceScroll")
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setWidget(self.settings())
        source.addWidget(self.scroll, 1)
        self.action_row = box()
        self.action_row.addWidget(self.action)
        source.addLayout(self.action_row)
        self.left.setMinimumWidth(338)
        self.right = self.output()
        body.addWidget(self.left, 2)
        body.addWidget(self.right, 3)
        layout.addLayout(body, 1)
        self.model_hint()
        self.reset()
        QShortcut(QKeySequence.Open, self, activated=self.browse)
        self.table.itemDelegateForColumn(1).typing.connect(self.queue_save)
        self.table.itemDelegateForColumn(1).closeEditor.connect(self.editor_closed)
        QShortcut(QKeySequence.Save, self, activated=self.save_work)
        QShortcut(QKeySequence("Ctrl+Shift+S"), self, activated=lambda: self.export("txt"))
        QShortcut(QKeySequence.Find, self, activated=self.find)
        QShortcut(QKeySequence("Ctrl+Return"), self, activated=self.start)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        compact = self.height() < 710
        self.top.setFixedHeight(54 if compact else 72)
        outer = (20, 10, 20, 12) if compact else (26, 24, 26, 26)
        side = 19 if compact else 23
        self.body.setContentsMargins(*outer)
        self.form.setContentsMargins(side, 10 if compact else 20, side, 4)
        self.action_row.setContentsMargins(side, 8, side, 14 if compact else 23)
        short = self.height() < 590
        self.drop.compact(compact, short)
        self.paper.setVisible(not short)
        self.recording_title.setVisible(not short)
        self.reflow()

    def switch_panel(self):
        self.show_results = not self.show_results
        self.reflow()
        fade_in(self.right if self.show_results else self.left)

    def reflow(self):
        narrow = self.width() < 835
        inset = 8 if self.width() < 475 else 22
        self.top.layout().setContentsMargins(inset, 0, inset, 0)
        self.top.layout().setSpacing(5 if self.width() < 475 else 10)
        self.privacy.setVisible(not narrow)
        self.brand.setVisible(self.width() >= 475 or not (self.show_results or self.cues or self.job))
        self.library_btn.setText("Drafts" if self.width() >= 625 else "")
        self.help_button.setText("" if self.width() < 590 else "Help")
        self.update_badge()
        self.toggle.setVisible(narrow and (self.show_results or bool(self.cues) or bool(self.job)))
        action = "Source" if self.show_results else "Transcript"
        self.toggle.setText(action)
        self.toggle.setIcon(icon("folder" if self.show_results else "file"))
        self.toggle.setToolTip(action)
        self.toggle.setAccessibleName(action)
        self.left.setMaximumWidth(16777215 if narrow else 452)
        self.left.setVisible(not narrow or not self.show_results)
        self.right.setVisible(not narrow or self.show_results)
        self.cancel_btn.setVisible(narrow and bool(self.job))
        for control in (self.copy_btn, self.export_btn):
            control.setVisible(bool(self.cues) and not self.job)

    def header(self):
        top = panel("top")
        top.setFixedHeight(72)
        row = box(top, (22, 0, 22, 0), 10, True)
        row.addWidget(symbol("logo", 37))
        self.brand = label("Sonaform", "brand")
        row.addWidget(self.brand)
        row.addStretch()
        self.privacy = label("Drafts saved locally" if self.autosave else "Private mode", "note")
        self.privacy.setToolTip("Your recordings stay on this computer. Manage autosave in Drafts.")
        self.library_btn = button("Drafts", "clock", self.view_library, "flat")
        self.library_btn.setAccessibleName("Drafts and storage")
        self.library_btn.setToolTip("Drafts, private mode and storage")
        self.toggle = button("Transcript", "file", self.switch_panel, "flat")
        row.addWidget(self.privacy)
        row.addWidget(self.toggle)
        row.addWidget(self.library_btn)
        self.help_button = help_button(self)
        self.update_button = button("Updates", "refresh", self.view_update, "flat")
        self.update_button.setAccessibleName("Software updates")
        row.addWidget(self.update_button)
        row.addWidget(self.help_button)
        return top

    def settings(self):
        card = QWidget()
        col = box(card, (23, 20, 23, 23))
        self.form = col
        self.recording_title = label("Audio or video", "title")
        self.recording_title.setFixedHeight(51)
        self.recording_title.setContentsMargins(0, 0, 0, 15)
        col.addWidget(self.recording_title)
        self.drop = DropArea()
        self.drop.browse.connect(self.browse)
        self.drop.remove.connect(lambda: self.select(None))
        col.addWidget(self.drop)
        col.addSpacing(18)
        self.lang = Choice("globe")
        self.lang.addItem("Auto-detect", "")
        self.lang.addItem("Mixed languages (beta)", "mixed")
        for code, name in LANGUAGES.items():
            self.lang.addItem(name, code)
            if code == "ar":
                self.lang.addItem("Moroccan Darija (beta)", "ary")
        self.lang.setMaxVisibleItems(12)
        self.model = Choice("layers")
        for mode in ("fast", "balanced"):
            title = MODES[mode]
            self.model.addItem(title, mode)
        self.model.insertSeparator(self.model.count())
        for name in MODELS:
            self.model.addItem(f"{name.title()}   ·   Manual", name)
        self.model.setCurrentIndex(self.model.findData("balanced"))
        self.model.currentIndexChanged.connect(self.model_hint)
        self.lang.currentIndexChanged.connect(self.language_changed)
        for i, (field, choice) in enumerate([("Spoken language", self.lang),
                                             ("Transcription mode", self.model)]):
            if i:
                col.addSpacing(14)
            col.addWidget(label(field, "strong"))
            choice.setAccessibleName(field)
            col.addSpacing(6)
            col.addWidget(choice)
        self.hint = label("", "note")
        self.hint.setWordWrap(True)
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
        self.vocabulary.setFixedHeight(32)
        options.addWidget(self.vocabulary)
        col.addLayout(options)
        col.addStretch()
        self.action = button("Transcribe", "wave", self.run_or_cancel, "primary", "white")
        self.action.setFixedHeight(46)
        self.action.setIconSize(QSize(20, 20))
        self.action.setToolTip("Choose a file to begin")
        self.action.setEnabled(False)
        return card

    def output(self):
        card = panel("card")
        col = box(card)
        bar = box(margin=(23, 20, 22, 16), spacing=9, horizontal=True)
        bar.addWidget(label("Transcript", "title"))
        bar.addStretch()
        self.copy_btn = button("Copy", "copy", self.copy)
        self.export_btn = button("Export", "save", self.export_menu)
        self.cancel_btn = button("Cancel", "x", self.cancel_job)
        self.cancel_btn.hide()
        bar.addWidget(self.cancel_btn)
        self.copy_btn.setToolTip("Copy the full transcript as plain text")
        self.export_btn.setToolTip("Save the full transcript or subtitles")
        self.copy_timer = QTimer(self, singleShot=True, interval=1500)
        self.copy_timer.timeout.connect(self.output_labels)
        for w in [self.copy_btn, self.export_btn]:
            w.setFixedHeight(36)
            bar.addWidget(w)
        col.addLayout(bar)
        col.addWidget(divider())
        self.pages = QStackedWidget()
        blank = QWidget()
        center = box(blank, margin=12, spacing=8)
        center.addStretch()
        self.paper = Paper()
        center.addWidget(self.paper, 0, Qt.AlignHCenter)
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
        self.search.setPlaceholderText("Filter transcript")
        self.search.setAccessibleName("Filter transcript")
        self.search.addAction(icon("search"), QLineEdit.LeadingPosition)
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self.filter_rows)
        tools.addWidget(self.search, 1)
        self.info = label("", "note")
        tools.addWidget(self.info)
        rows.addLayout(tools)
        self.no_matches = QWidget()
        empty = box(self.no_matches, spacing=12)
        empty.addStretch()
        empty.addWidget(label("No matching lines", "lead", True))
        empty.addWidget(button("Clear filter", "x", self.search.clear), 0, Qt.AlignCenter)
        empty.addStretch()
        self.no_matches.hide()
        rows.addWidget(self.no_matches, 1)
        self.table = TranscriptTable()
        self.table.cellChanged.connect(self.edited)
        rows.addWidget(self.table)
        self.pages.addWidget(results)
        col.addWidget(self.pages, 1)
        self.progress = QProgressBar()
        self.progress.setAccessibleName("Transcription progress")
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(6)
        self.progress.hide()
        col.addWidget(self.progress)
        self.footer = QWidget()
        foot = box(self.footer, margin=(22, 16, 22, 16), spacing=8, horizontal=True)
        self.state = label("", "note")
        self.state.setWordWrap(True)
        self.duration_text = label("", "note")
        foot.addWidget(self.state, 1)
        foot.addWidget(symbol("clock", 16))
        foot.addWidget(self.duration_text)
        col.addWidget(self.footer)
        return card

    def whats_new(self):
        show_history(self, self.updates)

    def update_badge(self):
        ready = self.updates.phase == "ready"
        title = "Update" if self.new_version or ready else "Updates"
        self.update_button.setVisible(not self.managed)
        self.update_button.setText("" if self.width() < 590 else title)
        self.update_button.setIcon(icon("refresh", "#bf401b" if self.new_version else "#515974"))
        self.update_button.setToolTip(f"Sonaform {self.new_version} available" if self.new_version else "Software updates")

    def update_result(self, version, manual):
        if version is not None:
            self.new_version = version
        self.update_badge()

    def view_update(self):
        if self.update_panel is None:
            self.update_panel = UpdatePanel(self)
        self.update_panel.refresh()
        self.update_panel.show()
        self.update_panel.raise_()
        self.update_panel.activateWindow()

    def restart_for_update(self):
        self.table.commit_edit()
        if self.job or self.dirty:
            QMessageBox.information(self.update_panel, "Finish your work first",
                "Finish your transcription and export any unsaved changes before updating.")
            return
        if self.updates.apply(True):
            self.update_panel.hide()
            self.close()

    def set_terms(self):
        dialog = QInputDialog(self)
        dialog.setWindowTitle("Vocabulary for this recording")
        dialog.setLabelText("Names and terms, separated by commas (300 characters)\n"
                            "Hints can change unrelated words. Review before export.")
        dialog.setTextValue(self.terms)
        dialog.findChild(QLineEdit).setMaxLength(300)
        if dialog.exec():
            self.terms = dialog.textValue().strip()
            self.model_hint()
            self.vocabulary.setText("Vocabulary ✓" if self.terms else "Vocabulary")

    def language_changed(self):
        # Only Darija has a distinct, tested higher-accuracy desktop option.
        available = self.lang.currentData() == "ary" and not self.managed and darija.runtime()
        index = self.model.findData("best")
        if available and index < 0:
            self.model.insertItem(2, MODES["best"], "best")
        elif not available and index >= 0:
            if self.model.currentData() == "best":
                self.model.setCurrentIndex(self.model.findData("balanced"))
            self.model.removeItem(index)
        self.model_hint()

    def model_hint(self):
        name = self.model.currentData()
        specialized = (self.lang.currentData() == "ary" and name in darija.PACKS
                       and darija.runtime() and not self.managed)
        self.vocabulary.setEnabled(not specialized and not self.job)
        self.vocabulary.setToolTip("Choose Fast for vocabulary hints with Arabic recognition."
                                   if specialized else "Hint at names or technical terms for this recording")
        if name in MODES:
            note = {"fast": "Quick draft with less processing",
                    "balanced": "Adapts to your language and device",
                    "best": "More detail, longer processing"}[name]
            if name != "fast" and self.lang.currentData() in nano.LANGUAGES and not self.terms:
                note = "Nano · Ready offline" if nano.ready() else "Optional 723 MB download for English, Arabic and French"
                self.hint.setText(note)
                self.hint.setToolTip("Balanced uses Nano for English, Arabic and French. "
                                     "Choose Fast for shorter subtitles. Vocabulary hints use Whisper.")
                return
            if self.lang.currentData() == "ary":
                note = "Uses Arabic recognition for Darija"
                if specialized:
                    pack = darija.PACKS[name]
                    note = ("Darija · Ready offline" if darija.ready(pack) else
                            "Darija · Larger download, slower" if name == "best" else
                            "Optional Darija model · Arabic backup")
                    self.hint.setToolTip("Uses speech-window timing for Darija. Choose Fast "
                                         "for Arabic recognition with vocabulary hints and shorter subtitles.")
                    self.hint.setText(note)
                    return
            self.hint.setToolTip("")
            self.hint.setText(note)
            return
        self.hint.setToolTip("")
        note = "Heavy  ·  " if name in ("large-v3", "turbo") else ""
        self.hint.setText(note + ("Ready offline" if present(name) else
                                  f"Download on use  ·  {MODELS[name][-1]} MB"))

    def reset(self):
        self.checkpoint.stop()
        self.draft = library.new_path()
        self.complete = False
        self.table.heights.clear()
        self.pages.setCurrentIndex(0)
        self.empty_title.setText("Ready to transcribe" if self.path else "No recording selected")
        self.empty_note.setText("Choose Transcribe to start. You can edit each line here." if self.path else
                                "Open an audio or video file to create text or subtitles.")
        if self.autosave:
            self.empty_note.setText(self.empty_note.text() + "\nAutosave is on. Manage local copies in Drafts.")
        self.footer.hide()
        self.copy_timer.stop()
        self.action.setText("Transcribe")
        self.action.setIcon(icon("wave", "white" if self.path else "#656575"))
        self.emphasize_export(False)
        self.table.setRowCount(0)
        self.cues.clear()
        self.search.clear()
        self.output_labels()
        self.language = ""
        self.dirty = False
        self.duration = 0
        self.duration_text.setText("00:00:00")
        self.state.setText("Ready to transcribe" if self.path else "Waiting for a file")
        self.state.setToolTip("")
        self.outputs_enabled(False)
        self.reflow()

    def outputs_enabled(self, enabled):
        self.export_btn.setEnabled(enabled)
        self.copy_btn.setEnabled(enabled)

    def emphasize_export(self, ready):
        for control, primary in ((self.export_btn, ready), (self.action, not ready)):
            control.setObjectName("primary" if primary else "")
            control.style().unpolish(control)
            control.style().polish(control)
        self.export_btn.setIcon(icon("save", "white" if ready else "#515974"))
        if ready:
            self.action.setIcon(icon("wave"))
            self.action.setText("Transcribe again")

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
        self.model_hint()
        self.show_results = False
        self.reflow()
        self.drop.display(path, size)
        self.drop.compact(self.height() < 710, self.height() < 590)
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
            self.cancel_job()
        else:
            self.start()

    def cancel_job(self):
        if self.job:
            self.cancelled = True
            darija.stop_children(self.pid)
            self.job.kill()

    def start(self):
        if self.job or not self.path or not self.action.isEnabled():
            return
        model = self.model.currentData()
        self.download_confirmed = False
        if model in MODELS and not present(model):
            answer = QMessageBox.question(
                self, "Download model?",
                f"{model.title()} needs a {MODELS[model][-1]} MB download. "
                "Your recordings stay on this computer. Continue?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if answer != QMessageBox.Yes:
                return
            self.download_confirmed = True
        if not self.discard():
            return
        try:
            self.lease = library.worker_lock()
        except OSError as exc:
            QMessageBox.warning(self, "Cannot start", str(exc))
            return
        self.reset()
        self.empty_title.setText("Processing your recording")
        self.footer.show()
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
        self.darija_backup = False
        self.nano_backup = False
        self.failure = ""
        self.launch_worker()

    def launch_worker(self, cpu_only=False):
        self.cpu_only = cpu_only
        self.job = QProcess(self)
        self.reflow()
        self.job.setWorkingDirectory(str(RESOURCES))
        self.job.readyReadStandardOutput.connect(self.receive)
        self.pid = 0
        self.job.started.connect(self.record_pid)
        self.job.finished.connect(self.finish)
        self.job.errorOccurred.connect(self.process_error)
        python, args = worker_command()
        self.job.start(python, [
            *args, str(self.path.absolute()), self.model.currentData(),
            self.lang.currentData(), str(int(self.vad.isChecked())), "--terms-stdin", "--interactive",
            "--level",
            *(["--no-external-engine"] if self.managed else []),
            *(["--download-confirmed"] if self.download_confirmed else []),
            *(["--cpu-only"] if cpu_only else []),
        ])
        # Avoid exposing names and jargon in process arguments or on disk.
        self.job.write((json.dumps(self.terms) + "\n").encode("ascii"))

    def model_download(self, name, fallback, size=None):
        job = self.job
        if self.cancelled:
            return
        alternative = ("Choose No to continue with a smaller model already on this computer."
                       if fallback else "Choose No to stop without downloading.")
        if name == "nano":
            title = "Add English, Arabic and French?"
            message = (f"Download {size:,} MB for Cohere Nano? One download covers all three languages "
                       "and works offline. Recordings stay on this computer.\n\n"
                       "Nano times longer sections of speech. Choose No to use an installed model.")
        elif name.startswith("fihria-"):
            title = "Add Moroccan Darija?"
            message = (f"Download up to {size:,} MB for fihrIA {name[7:]}B and its local speech engine? "
                       "Recordings stay on your computer.\n\n"
                       "Darija uses longer subtitle sections and skips vocabulary hints. "
                       "Choose No to use an installed model, including Arabic recognition.")
        else:
            title = "Download for better accuracy?"
            message = (f"Download {MODELS[name][-1]:,} MB once for better speech recognition? "
                       f"Your recording stays on this computer.\n\n{alternative}")
        answer = QMessageBox.question(
            self, title, message,
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if self.job is job and not self.cancelled:
            job.write(b"yes\n" if answer == QMessageBox.Yes else b"no\n")

    def optional_download(self, size):
        settings = QSettings("Sonaform", "Performance")
        accept = False
        job = self.job
        if not self.managed and not self.cancelled and not settings.value("declined", False, type=bool):
            answer = QMessageBox.question(
                self, "Speed up longer recordings?",
                f"Download a one-time {size} MB add-on from NVIDIA via PyPI? "
                "Your recordings stay on this computer. You can keep transcribing without it.",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            accept = answer == QMessageBox.Yes
            if not accept:
                settings.setValue("declined", True)
        if self.job is job and not self.cancelled:
            job.write(b"yes\n" if accept else b"no\n")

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
            if "model_download" in event:
                self.model_download(event["model_download"], event["fallback"], event.get("size"))
                continue
            if "darija_fallback" in event:
                self.darija_backup = True
            if "nano_fallback" in event:
                self.nano_backup = True
            if "optional_download" in event:
                self.optional_download(event["optional_download"])
                continue
            if "status" in event:
                self.state.setText(event["status"])
                if not self.cues:
                    self.empty_note.setText(event["status"])
            if "duration" in event:
                self.duration = event["duration"]
                self.duration_text.setText(timestamp(self.duration)[:8])
            if "language" in event:
                self.language = LANGUAGES.get(event["language"], event["language"])
            if "cue" in event:
                cue = Cue(**event["cue"])
                self.pages.setCurrentIndex(1)
                if not self.cues:
                    fade_in(self.table)
                self.cues.append(cue)
                self.table.blockSignals(True)
                self.table.append(cue)
                self.table.blockSignals(False)
                self.dirty = True
                self.queue_save()
                if self.search.text():
                    match = self.search.text().strip().casefold() in cue.text.casefold()
                    self.table.setRowHidden(len(self.cues) - 1, not match)
                    self.update_count(self.matches + int(match))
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
        retry = (self.job.exitStatus() == QProcess.CrashExit and not self.cpu_only
                 and not self.cancelled and not self.cues and not self.failure and not self.complete)
        self.job.deleteLater()
        self.job = None
        if retry:
            self.launch_worker(cpu_only=True)
            return
        if self.lease:
            self.lease.unlock()
            self.lease = None
        self.show_results = True
        self.reflow()
        self.progress.hide()
        self.action.setText("Transcribe")
        self.action.setToolTip("Transcribe (Ctrl+Enter)")
        self.action.setIcon(icon("wave", "white"))
        self.model_hint()
        for w in [self.drop, self.lang, self.model, self.vad]:
            w.setEnabled(True)
        self.table.setEditTriggers(QAbstractItemView.DoubleClicked | QAbstractItemView.EditKeyPressed)
        self.outputs_enabled(bool(self.cues))
        self.emphasize_export(bool(self.cues))
        if self.cancelled:
            self.state.setText("Cancelled · Partial transcript" if self.cues else "Cancelled")
            self.empty_title.setText("Transcription cancelled")
            self.empty_note.setText("Click Transcribe to start again.")
        elif not self.cues and (self.failure.startswith("No speech detected") or
                                (self.complete and not code and not self.failure)):
            self.state.setText("Finished")
            self.empty_title.setText("No speech detected")
            self.empty_note.setText("Check the recording and language, or turn off Filter out silence and try again.")
        elif code or self.failure or not self.complete:
            reason = self.failure or f"The worker stopped unexpectedly ({code}). Try Tiny or check the installation."
            self.state.setText("Stopped · Partial transcript" if self.cues else "Could not transcribe")
            self.empty_title.setText("Could not transcribe")
            self.empty_note.setText(reason)
            if self.cues:
                QMessageBox.warning(self, "Incomplete transcript", reason)
        else:
            self.state.setText("Complete  ·  Arabic fallback used" if self.darija_backup else
                               "Complete  ·  Local backup used" if self.nano_backup else
                               "Complete  ·  Double-click text to edit")
        if self.cues:
            self.save_draft()

    def cleanup_partials(self):
        darija.clean_job(self.pid)
        for folder in [*(ROOT / name for name in MODELS), acceleration.folder(),
                       nano.ROOT, darija.ENGINE, *(pack.folder for pack in darija.PACKS.values())]:
            for path in folder.glob(f".{self.pid}-*.part"):
                try:
                    path.unlink()
                except OSError:
                    pass

    def find(self):
        if self.cues:
            self.show_results = True
            self.reflow()
            self.search.setFocus()
            self.search.selectAll()

    def update_count(self, count):
        self.matches = count
        self.table.schedule_visible()
        suffix = "segment" if count == 1 else "segments"
        filtering = bool(self.search.text().strip())
        self.info.setText(f"{count} of {len(self.cues)}" if filtering else
                          f"{self.language}  ·  {count} {suffix}")
        self.no_matches.setVisible(filtering and not count)
        self.table.setVisible(not filtering or bool(count))

    def output_labels(self):
        filtering = bool(self.search.text().strip())
        self.copy_btn.setText("Copy all" if filtering else "Copy")
        self.export_btn.setText("Export all" if filtering else "Export")

    def filter_rows(self):
        self.output_labels()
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
            self.queue_save()
            self.dirty = True
            self.state.setText("Unsaved edits" + ("" if self.complete else "  ·  Partial transcript"))
            self.state.setToolTip("")
            self.table.resizeRowToContents(row)
            self.outputs_enabled(any(c.text.strip() for c in self.cues))
            if self.search.text().strip():
                self.filter_rows()

    def copy(self):
        QApplication.clipboard().setText(render(self.cues, "txt").rstrip())
        self.copy_btn.setText("Copied")
        self.copy_timer.start()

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
        self.table.commit_edit()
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
        if self.autosave and not self.save_draft():
            return
        self.state.setText(f"Saved {kind.upper()}" + ("" if self.complete else "  ·  Partial transcript"))
        self.state.setToolTip(str(dest))

    def closeEvent(self, event):
        self.table.commit_edit()
        safe = not self.job and not self.dirty
        if self.job:
            if QMessageBox.question(self, "Stop transcription?",
                    ("Stop and keep completed lines in Drafts?" if self.autosave else
                     "Stop processing and close? All unsaved text will be lost."),
                    QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
                event.ignore()
                return
            self.cancelled = True
            process = self.job
            darija.stop_children(self.pid)
            process.kill()
            process.waitForFinished(3000)
            if self.job or (self.autosave and self.cues and not self.save_draft()):
                event.ignore()
                return
        elif not self.discard():
            event.ignore()
            return
        if (safe and self.updates.phase == "ready" and sys.platform != "linux"
                and self.updates.settings.value("onExit", False, type=bool)):
            if not self.updates.apply(False):
                event.ignore()
                self.view_update()
                return
        self.updates.cancel.set()
        if self.update_panel:
            self.update_panel.hide()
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
