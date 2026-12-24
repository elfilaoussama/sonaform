"""Real offline transcription via Qt. Fixtures use local speech and a generated MP4."""
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

import av
import numpy as np
from PySide6.QtCore import Qt, QEventLoop, QTimer
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox

from sona.__main__ import Window, FORMATS, Cue
from sona.models import present

SAMPLE = Path(__file__).resolve().parents[2] / "docs/assets/speech.wav"


def make_video(path, speech=None):
    with av.open(str(path), "w") as output:
        video = output.add_stream("mpeg4", rate=2)
        video.width, video.height, video.pix_fmt = 160, 96, "yuv420p"
        if speech:
            audio = output.add_stream("aac", rate=44100)
            audio.layout = "mono"
        for index in range(20):
            rgb = np.full((96, 160, 3), index * 10, np.uint8)
            frame = av.VideoFrame.from_ndarray(rgb, format="rgb24")
            frame.pts = index
            output.mux(video.encode(frame))
        output.mux(video.encode())
        if speech:
            with av.open(str(speech)) as source:
                for frame in source.decode(audio=0):
                    output.mux(audio.encode(frame))
            output.mux(audio.encode())


class DesktopTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyle("Fusion")
        cls.app.setQuitOnLastWindowClosed(False)

    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder = Path(self.tmp.name)
        storage = patch("sona.library.home", return_value=self.folder / "workspace")
        storage.start()
        self.addCleanup(storage.stop)
        self.w = Window()
        self.w.setAttribute(Qt.WA_DontShowOnScreen)
        self.w.show()
        self.app.processEvents()

    def tearDown(self):
        self.w.dirty = False
        self.w.close()
        self.w.deleteLater()
        self.app.processEvents()

    def transcribe(self, path, cancel=False, terms=""):
        self.w.select(path)
        self.w.terms = terms
        self.w.action.click()
        self.assertIsNotNone(self.w.job)
        if terms:
            self.assertNotIn(terms, " ".join(self.w.job.arguments()))
        loop = QEventLoop()
        timer = QTimer()
        timer.setSingleShot(True)
        timer.timeout.connect(loop.quit)
        self.w.job.finished.connect(loop.quit)
        timer.start(90000)
        if cancel:
            self.assertTrue(self.w.cancel_btn.isVisible())
            self.assertFalse(self.w.paper.isVisible())
            QTimer.singleShot(10, self.w.cancel_btn.click)
        loop.exec()
        if not timer.isActive():
            self.w.job.kill()
            self.w.job.waitForFinished()
            self.fail("Transcription timed out")
        self.assertIsNone(self.w.job)

    def test_optional_download_needs_consent(self):
        job = Mock()
        self.w.job = job
        try:
            with patch("sona.__main__.QSettings") as settings, patch.object(QMessageBox, "question") as ask:
                settings.return_value.value.return_value = False
                self.w.managed = "Store"
                self.w.cancelled = False
                self.w.optional_download(397)
                ask.assert_not_called()
                job.write.assert_called_with(b"no\n")
                self.w.managed = None
                ask.return_value = QMessageBox.Yes
                self.w.optional_download(397)
                job.write.assert_called_with(b"yes\n")
                ask.return_value = QMessageBox.No
                self.w.optional_download(397)
                job.write.assert_called_with(b"no\n")
                settings.return_value.setValue.assert_called_once_with("declined", True)
        finally:
            self.w.job = None

    def test_darija_mode_is_contextual(self):
        choose = lambda code: self.w.lang.setCurrentIndex(self.w.lang.findData(code))
        self.w.managed = None
        with patch("sona.__main__.darija.runtime", return_value=("test.zip", 1, "digest")):
            for code in ("en", "ar", "fr", "mixed", "es", ""):
                choose("ary")
                self.assertEqual(self.w.model.findData("best"), 2)
                self.w.model.setCurrentIndex(2)
                choose(code)
                self.assertEqual(self.w.model.findData("best"), -1)
                self.assertEqual(self.w.model.currentData(), "balanced")
            self.w.model.setCurrentIndex(self.w.model.findData("small"))
            choose("ary")
            choose("en")
            self.assertEqual(self.w.model.currentData(), "small")
        with patch("sona.__main__.darija.runtime", return_value=None):
            choose("ary")
            self.assertEqual(self.w.model.findData("best"), -1)

    def test_controls(self):
        self.assertEqual(self.w.model.currentData(), "balanced")
        self.assertEqual(self.w.model.findData("best"), -1)
        for key in ("fast", "balanced", "tiny", "base", "small", "turbo", "large-v3"):
            self.assertGreaterEqual(self.w.model.findData(key), 0)
        self.w.lang.setCurrentIndex(self.w.lang.findData("ary"))
        self.assertIn("Darija", self.w.hint.text())
        with patch("sona.__main__.darija.runtime", return_value=("test.zip", 1, "digest")):
            self.w.managed = None
            self.w.model_hint()
            self.assertFalse(self.w.vocabulary.isEnabled())
            self.w.model.setCurrentIndex(self.w.model.findData("fast"))
            self.assertTrue(self.w.vocabulary.isEnabled())
        self.assertFalse(self.w.action.isEnabled())
        path = self.folder / "clip.mp3"
        path.write_bytes(b"test")
        with patch.object(QFileDialog, "getOpenFileName", return_value=(str(path), "")):
            self.w.drop.pick.click()
        self.assertTrue(self.w.action.isEnabled())
        wave = self.w.drop.wave
        self.assertTrue(wave.isVisible() and wave.backdrop)
        height = self.w.drop.height()
        self.assertTrue(wave.testAttribute(Qt.WA_TransparentForMouseEvents))
        self.w.drop.clear.click()
        self.assertEqual(height, self.w.drop.height())
        self.assertIsNone(self.w.path)
        self.w.resize(1060, 710)
        self.app.processEvents()
        self.assertTrue(wave.isVisible() and wave.backdrop)
        self.w.resize(860, 590)
        self.app.processEvents()
        self.assertLess(self.w.drop.geometry().bottom(), self.w.lang.y() - 20)

    @unittest.skipUnless(present("tiny") and present("base"), "Prepare both bundled models first")
    def test_default_transcription(self):
        with patch.object(QMessageBox, "question", return_value=QMessageBox.No):
            self.transcribe(SAMPLE)
        self.assertTrue(self.w.complete, self.w.failure)
        self.assertEqual(self.w.language, "English")
        self.assertIn("monday", " ".join(c.text.lower() for c in self.w.cues))

    def test_model_consent(self):
        job = Mock()
        self.w.job = job
        self.w.cancelled = False
        try:
            with patch.object(QMessageBox, "question", return_value=QMessageBox.No) as ask:
                self.w.model_download("small", True)
                self.assertIn("486", ask.call_args.args[2])
                job.write.assert_called_once_with(b"no\n")
                ask.return_value = QMessageBox.Yes
                self.w.model_download("turbo", True)
                job.write.assert_called_with(b"yes\n")
                self.w.model_download("fihria-1.7", True, 1670)
                self.assertIn("fihrIA 1.7B", ask.call_args.args[2])
                self.assertIn("1,670 MB", ask.call_args.args[2])
                self.assertIn("Arabic recognition", ask.call_args.args[2])
                job.write.assert_called_with(b"yes\n")
        finally:
            self.w.job = None

    def test_video_without_audio(self):
        path = self.folder / "silent.mp4"
        make_video(path)
        self.transcribe(path)
        self.assertIn("no audio track", self.w.failure)
        self.assertFalse(self.w.copy_btn.isEnabled())

    def test_large_model_download_is_optional(self):
        self.w.select(SAMPLE)
        self.w.model.setCurrentIndex(self.w.model.findData("large-v3"))
        with patch("sona.__main__.present", return_value=False), patch.object(
                QMessageBox, "question", return_value=QMessageBox.No) as ask:
            self.w.action.click()
            ask.assert_called_once()
            self.assertIsNone(self.w.job)

    @unittest.skipUnless(present("tiny"), "Prepare Tiny first")
    def test_mixed_mode_and_hints(self):
        self.w.lang.setCurrentIndex(self.w.lang.findData("mixed"))
        self.w.model.setCurrentIndex(self.w.model.findData("tiny"))
        self.transcribe(SAMPLE, terms="Monday, notebook")
        self.assertTrue(self.w.complete, self.w.failure)
        self.assertEqual(self.w.language, "Mixed")
        self.w.dirty = False
        self.w.select(None)
        self.assertFalse(self.w.terms)

    def test_active_editor_before_save_and_discard(self):
        w = self.w
        w.select(SAMPLE)
        w.complete = True
        w.pages.setCurrentIndex(1)
        w.table.blockSignals(True)
        w.cues.append(Cue(0, 2, "First"))
        w.table.append(w.cues[0])
        w.table.blockSignals(False)
        w.outputs_enabled(True)
        w.reflow()
        item = w.table.item(0, 1)
        w.table.setCurrentItem(item)
        w.table.editItem(item)
        w.table.indexWidget(w.table.currentIndex()).setPlainText("Bonjour")
        dest = self.folder / "test.txt"
        with patch.object(QFileDialog, "getSaveFileName", return_value=(str(dest), "")):
            w.export("txt")
        self.assertEqual(dest.read_text(encoding="utf-8").strip(), "Bonjour")
        w.table.editItem(item)
        w.table.indexWidget(w.table.currentIndex()).setPlainText("مرحبا")
        with patch.object(QMessageBox, "question", return_value=QMessageBox.Cancel):
            self.assertFalse(w.close())
        self.assertTrue(w.dirty)
        self.assertEqual(w.cues[0].text, "مرحبا")

    def test_cancel_and_retry_corrupt(self):
        self.w.resize(414, 430)
        self.app.processEvents()
        self.assertTrue(self.w.left.rect().contains(self.w.action.geometry()))
        path = self.folder / "démo.mp3"
        path.write_bytes(b"broken audio")
        self.transcribe(path, cancel=True)
        self.assertTrue(self.w.cancelled)
        self.assertFalse(self.w.cancel_btn.isVisible())
        self.transcribe(path)
        self.assertIn("Cannot decode", self.w.failure)

    @unittest.skipUnless(present("base"), "Prepare the Base model first")
    def test_transcribe_edit_export(self):
        speech = Path(os.getenv("SONA_TEST_WAV", SAMPLE))
        self.w.model.setCurrentIndex(self.w.model.findData("base"))
        video = self.folder / "Test vidéo.mp4"
        make_video(video, speech)
        for path in (speech, video):
            with self.subTest(source=path.suffix):
                self.transcribe(path)
                self.assertTrue(self.w.complete, self.w.failure)
                self.assertEqual(self.w.language, "English")
                self.assertGreaterEqual(len(self.w.cues), 2)
                self.assertLessEqual(self.w.cues[-1].end, self.w.duration)
                text = " ".join(cue.text for cue in self.w.cues).lower()
                self.assertIn("meeting", text)
                self.assertIn("monday", text)
                with patch.object(QMessageBox, "question", return_value=QMessageBox.Cancel):
                    self.w.select(None)
                    self.assertEqual(self.w.path, path)
                self.w.table.item(0, 1).setText("Edited · مرحبا")
                self.w.search.setText("edited")
                self.assertTrue(self.w.table.isRowHidden(1))
                self.assertEqual(self.w.info.text(), f"1 of {len(self.w.cues)}")
                self.assertEqual(self.w.copy_btn.text(), "Copy all")
                self.assertEqual(self.w.export_btn.text(), "Export all")
                self.w.resize(414, 430)
                self.w.switch_panel()
                self.assertFalse(self.w.right.isVisible())
                self.w.find()
                self.assertTrue(self.w.search.isVisible())
                self.w.search.setText("no-such-line")
                self.assertTrue(self.w.no_matches.isVisible())
                self.w.search.setText("edited")
                self.assertTrue(self.w.table.isVisible())
                for kind in FORMATS:
                    export = self.folder / f"résultat.{kind}"
                    with patch.object(QFileDialog, "getSaveFileName", return_value=(str(export), "")):
                        self.w.export(kind)
                    data = export.read_text(encoding="utf-8")
                    self.assertIn("Edited · مرحبا", data)
                    if kind == "json":
                        self.assertEqual(len(json.loads(data)), len(self.w.cues))
                self.assertFalse(self.w.dirty)
                self.w.table.item(0, 1).setText("New edit")
                self.assertTrue(self.w.dirty)
                self.assertEqual(self.w.state.text(), "Unsaved edits")
                self.assertFalse(self.w.state.toolTip())
                self.w.dirty = False
