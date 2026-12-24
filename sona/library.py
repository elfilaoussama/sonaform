"""Local-only recovery and allowlisted storage management."""
from contextlib import contextmanager
from datetime import datetime
import json
from pathlib import Path
import re
import sys
import time
from uuid import uuid4

import psutil
from PySide6.QtCore import QLockFile, QSaveFile, QIODevice, Qt, QTimer, QSettings
from PySide6.QtWidgets import QDialog, QListWidget, QMessageBox, QCheckBox, QTabWidget, QWidget

from . import acceleration, darija, models, nano, runtime
from .transcript import Cue, timestamp
from .widgets import box, button, label


def home():
    return runtime.data_home() if runtime.FROZEN else runtime.RESOURCES / ".checks" / "workspace"


def drafts():
    return home() / "drafts"


def new_path():
    return drafts() / (uuid4().hex + ".json")


def write(path, window):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    rows = [[c.start, c.end, c.text] for c in window.cues]
    editor = window.table.indexWidget(window.table.currentIndex())
    if editor is not None and window.table.currentRow() >= 0:
        rows[window.table.currentRow()][2] = editor.toPlainText()
    payload = json.dumps(dict(source=str(window.path.absolute()), language=window.language,
                              duration=window.duration, complete=window.complete, rows=rows),
                         ensure_ascii=False).encode("utf8")
    file = QSaveFile(str(path))
    if not file.open(QIODevice.WriteOnly) or file.write(payload) != len(payload) or not file.commit():
        raise OSError(file.errorString())


def read(path):
    data = json.loads(path.read_text("utf8"))
    cues = [Cue(int(start), int(end), str(text)) for start, end, text in data["rows"]]
    if not cues or not isinstance(data["source"], str):
        raise ValueError("Invalid draft")
    return (Path(data["source"]), str(data["language"]), int(data["duration"]),
            bool(data["complete"]), cues)


def recent(expire_only=False):
    items = []
    for path in drafts().glob("*.json"):
        if not re.fullmatch("[0-9a-f]{32}", path.stem) or path.is_symlink():
            continue
        try:
            stamp = path.stat().st_mtime
            if stamp < time.time() - 30 * 86400:
                path.unlink()
                continue
            if expire_only:
                continue
            # The source is the first field. Avoid parsing long transcripts on startup.
            with path.open(encoding="utf8") as stream:
                raw = stream.read(4096)
            try:
                name = Path(json.JSONDecoder().raw_decode(raw, len('{"source": '))[0]).name
            except (ValueError, TypeError):
                name = "Recovered draft"
            items.append((stamp, name, path))
        except (OSError, UnicodeError):
            continue
    return sorted(items, reverse=True)


def bundles():
    for name in models.MODELS:
        if name not in ("tiny", "base"):
            yield name.title(), [models.ROOT / name / f for f in models.manifest(name)]
    yield "Cohere Nano", [nano.ROOT / f for f in nano.FILES]
    for pack in darija.PACKS.values():
        yield "Darija " + pack.size + "B", [pack.model, pack.audio, pack.folder / "LICENSE"]
    if sys.platform in acceleration.WHEELS:
        yield "NVIDIA acceleration", [acceleration.folder() / f for f in acceleration.WHEELS[sys.platform][3]]


def safe(path):
    # Never follow a redirect out of an app-owned folder.
    return path.is_file() and path.resolve() == path.absolute() and not path.is_symlink()


def stale():
    folders = {models.ROOT / name for name in models.MODELS}
    folders.update((darija.ENGINE, nano.ROOT, acceleration.folder()))
    folders.update(pack.folder for pack in darija.PACKS.values())
    for folder in folders:
        for path in folder.glob(".*-*.part"):
            match = re.fullmatch(r"\.(\d{1,10})-[\w-]+\.part", path.name)
            if match and safe(path) and time.time() - path.stat().st_mtime > 7 * 86400:
                pid = int(match[1])
                if 0 < pid < 2**31 and not psutil.pid_exists(pid):
                    yield path


def inventory():
    result = {}
    for title, paths in [*bundles(), ("Abandoned downloads", list(stale()))]:
        files = [p for p in paths if safe(p)]
        if files:
            result[title] = (files, sum(p.stat().st_size for p in files))
    return result


@contextmanager
def exclusive():
    home().mkdir(parents=True, exist_ok=True)
    lock = QLockFile(str(home() / "storage.lock"))
    lock.setStaleLockTime(0)
    if not lock.tryLock(0):
        raise OSError("Storage is busy. Try again after transcription finishes.")
    try:
        yield
    finally:
        lock.unlock()


def remove(title, expected):
    with exclusive():
        for lease in home().glob("worker-*.lock"):
            guard = QLockFile(str(lease))
            guard.setStaleLockTime(0)
            if not guard.tryLock(0):
                raise OSError("Finish transcription in all windows first.")
            guard.unlock()
        if inventory().get(title) != expected:
            raise OSError("Storage has changed. Check the list and try again.")
        for path in expected[0]:
            if safe(path):
                path.unlink()


def worker_lock():
    with exclusive():
        lease = QLockFile(str(home() / f"worker-{uuid4().hex}.lock"))
        if not lease.tryLock(0):
            raise OSError("Cannot reserve local storage.")
        return lease


class Library(QDialog):
    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self.setWindowTitle("Drafts and storage")
        self.setObjectName("library")
        self.resize(510, 440)
        layout = box(self, 18, 12)
        tabs = QTabWidget()
        layout.addWidget(tabs)
        for name in ("Drafts", "Storage"):
            page = QWidget()
            tabs.addTab(page, name)
            col = box(page, 14, 12)
            listing = QListWidget()
            listing.setAccessibleName(name)
            row = box(horizontal=True, spacing=8)
            if name == "Drafts":
                self.history = listing
                self.auto = QCheckBox("Autosave on this computer")
                self.auto.setChecked(window.autosave)
                self.auto.setEnabled(not window.job)
                self.auto.clicked.connect(window.set_autosave)
                col.addWidget(self.auto)
                motion = QCheckBox("Reduce motion")
                motion.setChecked(window.property("reduceMotion"))
                motion.clicked.connect(window.set_motion)
                col.addWidget(motion)
                note = label("Drafts include text, timing and the source path. They expire after "
                             "30 days without changes. Turn off autosave for private work. "
                             "Existing drafts remain until deleted or expired.", "note")
                self.open_btn = button("Open draft", "file", self.restore, "primary", "white")
                self.open_btn.setEnabled(not window.job)
                row.addWidget(self.open_btn)
                row.addWidget(button("Delete", "x", self.erase))
                listing.itemDoubleClicked.connect(lambda _: self.open_btn.click())
            else:
                self.storage = listing
                note = label("Remove optional files to free space. Models can be downloaded again. "
                             "Removing NVIDIA acceleration may slow processing. Bundled models, "
                             "updates and recordings are protected.", "note")
                self.total = label("", "title")
                col.addWidget(self.total)
                self.remove_btn = button("Remove selected", "x", self.clean)
                self.remove_btn.setEnabled(not window.job)
                row.addWidget(self.remove_btn)
            note.setWordWrap(True)
            col.addWidget(note)
            col.addWidget(listing, 1)
            col.addLayout(row)
        layout.addWidget(button("Done", "arrow", self.accept), 0, Qt.AlignRight)
        self.refresh()

    def refresh(self):
        self.history.clear()
        self.storage.clear()
        self.items = recent()
        for stamp, name, path in self.items:
            self.history.addItem(f"{datetime.fromtimestamp(stamp):%d %b  %H:%M}    {name}")
        self.history.setCurrentRow(0)
        self.open_btn.setEnabled(bool(self.items) and not self.window.job)
        try:
            self.files = inventory()
        except OSError:
            self.total.setText("Storage unavailable")
            return
        size = sum(n for _, n in self.files.values())
        self.total.setText(f"{size / 1e6:,.1f} MB removable" if size else "No optional files")
        for title, (_, count) in self.files.items():
            self.storage.addItem(f"{title}    {count / 1e6:,.1f} MB")

    def clean(self):
        i = self.storage.currentRow()
        if i < 0 or self.window.job:
            return
        title = list(self.files)[i]
        files = self.files[title]
        if QMessageBox.question(self, "Remove files?", f"Remove {title} ({files[1]/1e6:.1f} MB)?",
                                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) == QMessageBox.Yes:
            try:
                remove(title, files)
            except OSError as exc:
                QMessageBox.warning(self, "Cannot remove files", str(exc))
            self.window.model_hint()
            self.refresh()

    def erase(self):
        i = self.history.currentRow()
        if i < 0:
            return
        path = self.items[i][2]
        if path == self.window.draft and self.window.job:
            return
        if QMessageBox.question(self, "Delete draft?", "Permanently delete this saved draft?",
                                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) == QMessageBox.Yes:
            try:
                path.unlink(missing_ok=True)
                if path == self.window.draft:
                    self.window.checkpoint.stop()
                    self.window.draft = new_path()
                    self.window.state.setText("Draft deleted. New edits will save again.")
            except OSError as exc:
                QMessageBox.warning(self, "Cannot delete draft", str(exc))
            self.refresh()

    def restore(self):
        i = self.history.currentRow()
        if i < 0 or self.window.job:
            return
        try:
            data = read(self.items[i][2])
        except (ValueError, OSError, KeyError, TypeError, OverflowError):
            QMessageBox.warning(self, "Cannot open draft", "This draft is damaged or unavailable.")
            return
        if self.window.restore(data):
            self.accept()


class Workspace:
    def init_workspace(self):
        self.preferences = QSettings(str(home() / "workspace.ini"), QSettings.IniFormat)
        self.autosave = self.preferences.value("autosave", True, type=bool)
        self.setProperty("reduceMotion", self.preferences.value("reduceMotion", False, type=bool))
        self.checkpoint = QTimer(self, interval=850, singleShot=True)
        self.checkpoint.timeout.connect(self.save_draft)
        self.lease = None
        # Apply retention even when the user never opens the library.
        recent(expire_only=True)

    def set_motion(self, reduced):
        self.setProperty("reduceMotion", reduced)
        self.preferences.setValue("reduceMotion", reduced)

    def view_library(self):
        if self.checkpoint.isActive():
            self.save_draft()
        dialog = Library(self)
        dialog.exec()
        dialog.deleteLater()

    def set_autosave(self, enabled):
        self.autosave = enabled
        self.preferences.setValue("autosave", enabled)
        self.preferences.sync()
        self.privacy.setText("Drafts saved locally" if enabled else "Private mode")
        self.checkpoint.stop()
        if not enabled:
            self.draft = new_path()
        if enabled and self.cues:
            self.save_draft()

    def queue_save(self):
        if self.autosave and self.cues and not self.checkpoint.isActive():
            self.checkpoint.start()

    def editor_closed(self, editor, hint):
        from PySide6.QtWidgets import QAbstractItemDelegate
        if hint == QAbstractItemDelegate.RevertModelCache and self.autosave:
            self.save_draft()

    def save_work(self):
        self.table.commit_edit()
        if not self.autosave:
            return self.export("txt")
        if self.cues and self.save_draft() and not self.job:
            self.state.setText("Draft saved on this computer")
            self.dirty = False

    def save_draft(self):
        self.checkpoint.stop()
        if not self.autosave or not self.cues or not self.path:
            return False
        try:
            write(self.draft, self)
            return True
        except OSError:
            self.state.setText("Autosave failed. Export your work.")
            self.dirty = True
            return False

    def restore(self, data):
        if self.job or not self.discard():
            return False
        path, language, duration, complete, cues = data
        self.path = path
        self.reset()
        self.terms = ""
        self.vocabulary.setText("Vocabulary")
        try:
            size = path.stat().st_size if path.is_file() else 0
        except OSError:
            size = 0
        self.drop.display(path, size)
        self.action.setEnabled(bool(size))
        self.language, self.duration, self.complete = language, duration, complete
        self.cues = cues
        self.table.blockSignals(True)
        for cue in cues:
            self.table.append(cue)
        self.table.blockSignals(False)
        self.pages.setCurrentIndex(1)
        self.footer.show()
        self.show_results = True
        self.reflow()
        self.update_count(len(cues))
        self.outputs_enabled(True)
        self.emphasize_export(True)
        self.duration_text.setText(timestamp(duration)[:8])
        self.state.setText("Draft opened" if size else "Draft opened. Source unavailable.")
        self.model_hint()
        return True

    def discard(self):
        self.table.commit_edit()
        if not self.dirty:
            return True
        message = ("Save this transcript to local drafts? Discard deletes this working draft."
                   if self.autosave else "Export this private transcript as plain text before leaving?")
        choice = QMessageBox.question(self, "Keep your transcript?", message,
                                     QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel,
                                     QMessageBox.Save)
        if choice == QMessageBox.Save:
            self.save_work()
            return not self.dirty
        if choice != QMessageBox.Discard:
            return False
        self.checkpoint.stop()
        if self.autosave:
            try:
                self.draft.unlink(missing_ok=True)
            except OSError as exc:
                QMessageBox.warning(self, "Cannot discard draft", str(exc))
                return False
        return True
