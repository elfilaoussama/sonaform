"""No internet or optional model required."""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch
from zipfile import ZipFile
import hashlib
import numpy as np

from sona import darija, runtime, worker

SAMPLE = Path("docs/assets/speech.wav")
WIN = darija.RUNTIMES["win32", "x86_64"]


class DarijaTests(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        for name, value in (("ROOT", self.root), ("ENGINE", self.root / "engine"),
                            ("runtime", Mock(return_value=WIN))):
            change = patch.object(darija, name, value)
            change.start()
            self.addCleanup(change.stop)
        self.profile = runtime.choose(4, 8, 5)
        self.light = darija.PACKS["balanced"]
        self.heavy = darija.PACKS["best"]

    def test_capacity_and_cpu_headroom(self):
        self.assertEqual(darija.threads_for(self.profile, 10), 2)
        self.assertEqual(darija.threads_for(self.profile, 85), 1)
        ask = Mock(return_value=False)
        with patch.object(darija, "fetch") as fetch:
            self.assertIsNone(darija.prepare("best", runtime.choose(4, 8, 1.6), ask, print))
            ask.assert_not_called()
            self.assertIsNone(darija.prepare("best", runtime.choose(4, 8, 2.9), ask, print))
            self.assertEqual(ask.call_args.args[:2], ("fihria-0.6", True))
            fetch.assert_not_called()

    def test_decline_failure_disk_and_no_network(self):
        ask = Mock(return_value=False)
        with patch.object(darija, "fetch", side_effect=OSError("offline")) as fetch:
            with patch.object(darija.shutil, "disk_usage", return_value=SimpleNamespace(free=1000)):
                self.assertIsNone(darija.prepare("best", self.profile, ask, Mock()))
            ask.assert_not_called()
            self.assertIsNone(darija.prepare("best", self.profile, None, Mock()))
            self.assertIsNone(darija.prepare("best", self.profile, ask, Mock()))
            ask.assert_called_once_with("fihria-1.7", True, 1670)
            fetch.assert_not_called()
            ask.return_value = True
            self.assertIsNone(darija.prepare("balanced", self.profile, ask, Mock()))
            self.assertEqual(fetch.call_count, 2)

    def test_pinned_pairs_and_licenses(self):
        for filename, expected in (("fihrIA-Apache-2.0.txt", darija.APACHE),
                                   ("llama.cpp-MIT.txt", darija.MIT)):
            content = (Path("packaging/licenses") / filename).read_bytes().replace(b"\r\n", b"\n")
            self.assertEqual(hashlib.sha256(content).hexdigest(), expected)
        for pack in (self.light, self.heavy):
            records = list(darija.files(pack))
            self.assertEqual([r[1] for r in records[:2]], [darija.APACHE, darija.MIT])
            self.assertEqual(records[-2][0], pack.model)
            self.assertEqual(records[-1][0], pack.audio)
            for path, digest, url in records:
                self.assertEqual(len(digest), 64)
                self.assertTrue(url.startswith("https://"))
                self.assertIn(pack.revision if path.parent == pack.folder else darija.BUILD, url)
        with patch.object(darija, "verified", return_value=True), patch.object(darija, "fetch") as fetch:
            self.assertEqual(darija.prepare("best", self.profile, None, Mock()), self.heavy)
            fetch.assert_not_called()

    def test_runtime_validation_and_cleanup(self):
        darija.ENGINE.mkdir()
        src = darija.ENGINE / f"llama-{darija.BUILD}-bin-{WIN[0]}"
        with ZipFile(src, "w") as archive:
            archive.writestr("llama-mtmd-cli.exe", b"placeholder")
            archive.writestr("llama-mtmd-cli", b"placeholder")
            archive.writestr("other.exe", b"ignored")
        with self.assertRaises(OSError), darija.engine():
            self.fail("invalid engine was accepted")
        darija.runtime.return_value = WIN[:2] + (hashlib.sha256(src.read_bytes()).hexdigest(),)
        with darija.engine() as binary:
            self.assertTrue(binary.is_file())
            self.assertFalse((binary.parent / "other.exe").exists())
        self.assertFalse(binary.parent.exists())

    def test_decoder_and_abort(self):
        for text in ("language Darija<asr_text>مرحبا", "language Darijaمرحبا"):
            self.assertEqual(darija.parse(text), "مرحبا")
        with self.assertRaises(ValueError):
            darija.parse("unexpected output")
        with patch.object(darija.psutil, "virtual_memory", return_value=SimpleNamespace(available=0)), \
                patch.object(darija.subprocess, "Popen") as launch, self.assertRaises(MemoryError):
            darija.recognise(self.root / "cli", self.heavy, np.zeros(16000), self.profile)
        launch.assert_not_called()

    def test_fallback_keeps_completed_windows_and_retries_only_once(self):
        events = []
        words = [SimpleNamespace(words=None, start=0, end=1, text="second")]
        model = Mock()
        model.transcribe.return_value = (words, SimpleNamespace(language="ar"))
        with patch.object(worker, "chunks", return_value=[np.ones(16000)] * 2), \
                patch.object(darija, "prepare", return_value=self.light), \
                patch.object(darija, "engine"), \
                patch.object(darija, "recognise", side_effect=["first", MemoryError()]), \
                patch.object(worker, "resolve", return_value=("base", Path("base"))) as resolve, \
                patch.object(worker, "load_model", return_value=model), \
                patch.object(worker, "emit", side_effect=lambda **e:events.append(e)):
            worker.run(SAMPLE, "balanced", "ary", filter_silence=False, cpu_only=True, ask_model=Mock())
        self.assertIsNone(resolve.call_args.args[2])
        self.assertEqual([(e["cue"]["text"],e["cue"]["start"]) for e in events if "cue" in e],
                         [("first", 0), ("second", 1000)])
        self.assertTrue(events[-1]["complete"])

    def test_cancel_cleans_only_matching_job(self):
        for pid in (23, 24):
            job = darija.ENGINE / f".{pid}-temp"
            job.mkdir(parents=True)
            (job / "speech.wav").write_bytes(b"")
        darija.clean_job(23)
        self.assertTrue((job / "speech.wav").exists())
        self.assertFalse((darija.ENGINE / ".23-temp").exists())
