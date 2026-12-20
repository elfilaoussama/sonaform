import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch

import numpy as np

from sona import nano, runtime, worker


class NanoTests(TestCase):
    def test_consent_integrity_repair_and_offline_reuse(self):
        files = {s: (hashlib.sha256(s.encode()).hexdigest(), len(s)) for s in ("a", "b")}
        with TemporaryDirectory() as tmp, patch.object(nano, "ROOT", Path(tmp)), \
                patch.object(nano, "FILES", files), patch.object(nano.models, "fetch") as fetch, \
                patch.object(nano.shutil, "disk_usage") as usage:
            ask = Mock(return_value=False)
            usage.return_value.free = 1
            self.assertFalse(nano.prepare(ask, Mock()))
            ask.assert_not_called()
            usage.return_value.free = 2**30
            self.assertFalse(nano.prepare(ask, Mock()))
            fetch.assert_not_called()
            (Path(tmp) / "a").write_bytes(b"a")
            (Path(tmp) / "b").write_bytes(b"x")
            self.assertFalse(nano.prepare(None, Mock()))
            ask.return_value = True
            fetch.side_effect = OSError()
            self.assertFalse(nano.prepare(ask, Mock()))
            self.assertEqual(fetch.call_count, 2)
            fetch.reset_mock()
            fetch.side_effect = lambda url, path, *args, **kw: path.write_bytes(b"b")
            self.assertTrue(nano.prepare(ask, Mock()))
            self.assertTrue(nano.prepare(None, Mock()))
            fetch.assert_called_once()
            self.assertEqual(fetch.call_args.args[1].name, "b")

    def exercise(self, mode, language, nano_expected, fail=False, terms=None, ram=6):
        events = []
        profile = runtime.choose(4, 8, ram)
        audio = np.ones(16000, dtype=np.float32)
        with patch.object(worker, "chunks", return_value=[audio, audio]), \
                patch.object(worker, "detect", return_value=profile), \
                patch.object(worker, "emit", side_effect=lambda **kw: events.append(kw)), \
                patch.object(worker, "identify", return_value=("en", "tiny", Mock())), \
                patch.object(worker, "resolve", return_value=("base", Path("."))) as resolve, \
                patch.object(worker, "load_model") as load, \
                patch.object(worker, "timed_cues", side_effect=lambda _, a, b: [worker.Cue(a,b,"backup")]), \
                patch.object(nano, "prepare", return_value=True) as prepare, \
                patch.object(nano, "Recognizer") as create:
            create.return_value.transcribe.side_effect = ["first", RuntimeError() if fail else "second"]
            load.return_value.transcribe.return_value = ([], Mock(language="en"))
            worker.run(Path("docs/assets/speech.wav"), mode, language, False, terms,
                       cpu_only=True, ask_model=Mock(), allow_engine=False)
            self.assertEqual(prepare.call_count, int(nano_expected))
            self.assertEqual(create.call_count, int(nano_expected))
            if nano_expected:
                self.assertEqual(create.return_value.transcribe.call_args.args[1], language or "en")
                if fail:
                    self.assertIsNone(resolve.call_args.args[2])
                    self.assertIn({"nano_fallback": True}, events)
                else:
                    resolve.assert_not_called()
            cues = [e["cue"] for e in events if "cue" in e]
            self.assertEqual([c["start"] for c in cues], [0, 1000])
            self.assertEqual(cues[-1]["text"], "second" if nano_expected and not fail else "backup")
            self.assertTrue(events[-1]["complete"])

    def test_routing(self):
        for language in ("en", "ar", "fr", None):
            for mode in ("best", "balanced"):
                self.exercise(mode, language, True)
        for language in ("mixed", "es", "ary"):
            self.exercise("balanced", language, False)
        self.exercise("fast", "ar", False)
        self.exercise("balanced", "fr", False, terms="Paris")
        self.exercise("best", "en", False, ram=1)
        self.exercise("best", "ar", True, fail=True)
