"""Local data recovery, layout and cleanup safeguards with disposable files."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox
from sona import library
from sona.__main__ import Window, Cue


class WorkspaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setQuitOnLastWindowClosed(False)

    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.enterContext(patch.object(library, "home", return_value=self.root))
        self.w = Window()
        self.w.setAttribute(Qt.WA_DontShowOnScreen)
        self.w.show()
        self.app.processEvents()
        self.file = self.root / "sample.wav"
        self.file.write_bytes(b"fixture")

    def tearDown(self):
        self.w.dirty = False
        self.w.checkpoint.stop()
        self.w.close()
        self.w.deleteLater()
        self.app.processEvents()

    def open(self):
        self.w.restore((self.file, "English", 1500, False, [Cue(0, 1500, "First")]))

    def test_checkpoint_active_editor_and_restore_without_source(self):
        self.open()
        w = self.w
        w.table.setCurrentCell(0, 1)
        w.table.editItem(w.table.item(0, 1))
        w.table.indexWidget(w.table.currentIndex()).setPlainText("تجربة café")
        QTest.qWait(1100)
        data = library.read(w.draft)
        self.assertEqual(data[-1][0], Cue(0, 1500, "تجربة café"))
        self.file.unlink()
        with patch.object(QMessageBox, "question", return_value=QMessageBox.Save):
            self.assertTrue(w.restore(data))
        self.assertFalse(w.action.isEnabled())
        self.assertTrue(w.export_btn.isEnabled())
        self.assertFalse(w.complete)

    def test_private_and_save_failure(self):
        self.w.set_autosave(False)
        self.open()
        self.w.table.item(0, 1).setText("private")
        self.assertFalse(self.w.checkpoint.isActive())
        self.assertFalse(self.w.save_draft())
        self.assertEqual(library.recent(), [])
        with patch.object(library, "write", side_effect=OSError("full")):
            self.w.set_autosave(True)
            with patch.object(QMessageBox, "question", return_value=QMessageBox.Save):
                self.assertFalse(self.w.close())
        self.assertTrue(self.w.dirty)

    def test_retention_and_discard(self):
        self.open()
        self.w.table.item(0, 1).setText("corrected")
        self.assertTrue(self.w.save_draft())
        with patch.object(QMessageBox, "question", return_value=QMessageBox.Cancel):
            self.assertFalse(self.w.discard())
        self.assertTrue(self.w.draft.exists())
        with patch.object(QMessageBox, "question", return_value=QMessageBox.Discard):
            self.assertTrue(self.w.discard())
        self.assertFalse(self.w.draft.exists())
        self.w.save_draft()
        os.utime(self.w.draft, (1, 1))
        self.assertFalse(library.recent())
        self.assertFalse(self.w.draft.exists())
        self.assertTrue(self.file.exists())

    def test_stable_layout(self):
        for size in [(414, 430), (860, 590), (1110, 750)]:
            self.w.resize(*size)
            ys = []
            for path in (None, self.file, None):
                self.w.select(path)
                QTest.qWait(30)
                self.assertTrue(self.w.drop.wave.backdrop)
                self.assertEqual(self.w.drop.wave.height(), self.w.drop.height())
                ys.append(self.w.lang.mapTo(self.w, self.w.lang.rect().topLeft()).y())
            self.assertEqual(len(set(ys)), 1)

    def test_optional_removal_excludes_unrelated_files_and_active_workers(self):
        model = self.root / "small" / "model.bin"
        model.parent.mkdir()
        model.write_bytes(b"model")
        other = model.with_name("interview.wav")
        other.write_bytes(b"unrelated")
        with patch.object(library.models, "ROOT", self.root):
            expected = library.inventory()["Small"]
            lease = library.worker_lock()
            try:
                with self.assertRaises(OSError):
                    library.remove("Small", expected)
            finally:
                lease.unlock()
            self.assertTrue(model.exists())
            library.remove("Small", expected)
            self.assertFalse(model.exists())
            self.assertTrue(other.exists())

    def test_cleanup_excludes_active_recent_and_unknown(self):
        folder = self.root / "small"
        folder.mkdir()
        for name in (".12345-old.part", ".12345-new.part", ".55-live.part", "mine.part"):
            f = folder / name
            f.write_bytes(b"sample")
            if "new" not in name:
                os.utime(f, (1, 1))
        with patch.object(library.models, "ROOT", self.root), patch.object(
                library.psutil, "pid_exists", side_effect=lambda pid: pid == 55):
            self.assertEqual([p for p in library.stale() if folder in p.parents],
                             [folder / ".12345-old.part"])
