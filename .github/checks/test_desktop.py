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

from sona.__main__ import Window, FORMATS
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
            QTimer.singleShot(10, self.w.action.click)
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

    def test_controls(self):
        self.assertFalse(self.w.action.isEnabled())
        path = self.folder / "clip.mp3"
        path.write_bytes(b"test")
        with patch.object(QFileDialog, "getOpenFileName", return_value=(str(path), "")):
            self.w.drop.pick.click()
        self.assertTrue(self.w.action.isEnabled())
        self.w.drop.clear.click()
        self.assertIsNone(self.w.path)
        self.w.resize(860, 590)
        self.app.processEvents()
        self.assertLess(self.w.drop.geometry().bottom(), self.w.lang.y() - 20)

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

    def test_cancel_and_retry_corrupt(self):
        path = self.folder / "démo.mp3"
        path.write_bytes(b"broken audio")
        self.transcribe(path, cancel=True)
        self.assertTrue(self.w.cancelled)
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
                for kind in FORMATS:
                    export = self.folder / f"résultat.{kind}"
                    with patch.object(QFileDialog, "getSaveFileName", return_value=(str(export), "")):
                        self.w.export(kind)
                    data = export.read_text(encoding="utf-8")
                    self.assertIn("Edited · مرحبا", data)
                    if kind == "json":
                        self.assertEqual(len(json.loads(data)), len(self.w.cues))
                self.assertFalse(self.w.dirty)
