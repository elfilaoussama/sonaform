import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import wave

import av
import numpy as np

from sona import models, worker
from sona.transcript import Cue, render, timed_cues, timestamp


class ExportTests(unittest.TestCase):
    def setUp(self):
        self.cues = [Cue(1234, 2678, "Bonjour !"), Cue(3000, 4000, " "),
                     Cue(4545, 5169, "مرحباً <&>")]

    def test_timestamps(self):
        self.assertEqual(timestamp(360000000 + 60030), "100:01:00.030")

    def test_formats(self):
        self.assertEqual(render(self.cues, "txt"), "Bonjour !\nمرحباً <&>\n")
        self.assertEqual(json.loads(render(self.cues, "json"))[1]["start_ms"], 4545)
        self.assertIn("2\n00:00:04,545 --> 00:00:05,169", render(self.cues, "srt"))
        vtt = render(self.cues, "vtt")
        self.assertTrue(vtt.startswith("WEBVTT\n\n00:00:01.234"))
        self.assertIn("&lt;&amp;&gt;", vtt)

    def test_clamping(self):
        segment = SimpleNamespace(start=-0.1, end=12, text="  hello ", words=[])
        self.assertEqual(list(timed_cues([segment], 81000, 89000)),
                         [Cue(81000, 89000, "hello")])

    def test_word_timing(self):
        words = [SimpleNamespace(start=i, end=i+.75, word=text)
                 for i, text in enumerate([" How", " are", " you?", " Good."])]
        self.assertEqual(list(timed_cues([SimpleNamespace(words=words)], 0, 4000)),
                         [Cue(0, 2750, "How are you?"), Cue(3000, 3750, "Good.")])
        self.assertEqual(list(timed_cues([SimpleNamespace(words=words)], 0, 2600)),
                         [Cue(0, 2600, "How are you? Good.")])


class MediaTests(unittest.TestCase):
    def test_chunk_boundaries(self):
        pcm = np.random.default_rng(32).integers(-4096, 4096, 95 * worker.RATE, dtype=np.int16)
        pcm[84 * worker.RATE:85 * worker.RATE] = 0
        buffer = io.BytesIO()
        with wave.open(buffer, "wb") as wav:
            wav.setparams((1, 2, worker.RATE, 0, "NONE", "NONE"))
            wav.writeframes(pcm.tobytes())
        buffer.seek(0)
        with av.open(buffer) as media:
            parts = list(worker.chunks(media))
        self.assertEqual(len(parts), 2)
        self.assertTrue(84 <= len(parts[0]) / worker.RATE < 85)
        np.testing.assert_array_equal(np.concatenate(parts), pcm / 32768)

    def test_corrupt_model_rejected(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "model.bin"
            with patch.object(models, "urlopen", return_value=io.BytesIO(b"truncated")):
                with self.assertRaises(OSError):
                    models.fetch("unused", path, "bad-hash", lambda _: None)
            self.assertFalse(list(Path(folder).iterdir()))

    def test_silence(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "empty.wav"
            with wave.open(str(path), "wb") as wav:
                wav.setparams((1, 2, worker.RATE, 0, "NONE", "NONE"))
                wav.writeframes(bytes(32000))
            with patch.object(worker, "emit"), self.assertRaisesRegex(ValueError, "No speech"):
                worker.run(path, "base", None)
