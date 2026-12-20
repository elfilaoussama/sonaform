from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

import numpy as np

from sona import models, quality, runtime, worker


class QualityTests(TestCase):
    def options(self, mode, language, ram=6, cores=4, gpu=False):
        return quality.candidates(mode, language, runtime.choose(cores, 8, ram), lambda _: gpu)

    def test_language_and_mode(self):
        self.assertEqual(self.options("fast", "en"), ["tiny"])
        self.assertEqual(self.options("balanced", "en"), ["base", "tiny"])
        for lang in ("ar", "fr", "hi", "zh", "es", "mixed", None):
            self.assertEqual(self.options("fast", lang)[0], "base")
            self.assertEqual(self.options("balanced", lang)[0], "small")
        self.assertEqual(self.options("best", "en"), ["base", "tiny"])
        for lang in ("en", "ar", "fr", None):
            self.assertNotIn("turbo", self.options("best", lang))

    def test_low_memory_and_acceleration(self):
        for mode in quality.MODES:
            self.assertEqual(self.options(mode, "ar", .8, gpu=True), ["tiny"])
        self.assertEqual(self.options("best", "ar", 1.25)[0], "base")
        self.assertEqual(self.options("best", "ar", 2)[0], "small")
        self.assertEqual(self.options("best", "ar", 6, 2)[0], "base")
        self.assertEqual(self.options("best", "ar", 6, 2, gpu=True)[0], "small")

    @patch("sona.quality.present", return_value=False)
    @patch("sona.quality.has_space", return_value=True)
    @patch("sona.quality.prepare")
    def test_offline_decline_disk_failure_and_consent(self, prepare, space, present):
        choices = self.options("best", "es")
        cache = {"base": Path("base")}
        ask = Mock(return_value=False)
        def select(prompt):
            return quality.resolve(choices, Mock(), prompt, cache)[0]
        self.assertEqual(select(None), "base")
        space.return_value = False
        self.assertEqual(select(ask), "base")
        ask.assert_not_called()
        space.return_value = True
        self.assertEqual(select(ask), "base")
        ask.assert_called_once_with("turbo", True)
        prepare.assert_not_called()
        ask.return_value = True
        prepare.side_effect = RuntimeError("offline")
        self.assertEqual(select(ask), "base")
        prepare.side_effect = None
        self.assertEqual(select(ask), "turbo")
        self.assertEqual(prepare.call_args.args[0], "turbo")

    def test_corrupt_weights_never_repaired_without_consent(self):
        with TemporaryDirectory() as tmp, patch.object(models, "ROOT", Path(tmp)), \
                patch.object(models, "BUNDLED", Path(tmp)), patch.object(models, "fetch") as fetch:
            (Path(tmp) / "small").mkdir()
            for file in models.manifest("small"):
                (Path(tmp) / "small" / file).write_bytes(b"broken")
            result = quality.resolve(["small", "base"], Mock(), None, {"base": Path("base")})
            self.assertEqual(result[0], "base")
            fetch.assert_not_called()

    def test_leveling_is_bounded_and_preserves_timing_and_input(self):
        x = np.sin(np.arange(7 * worker.RATE + 1, dtype=np.float32) * .05)
        x[:3 * worker.RATE] *= .004
        x[-worker.RATE:] = 0
        original = x.copy()
        for lang in ("en", "fr"):
            y = quality.level_volume(x, lang)
            self.assertEqual(y.shape, x.shape)
            self.assertEqual(y.dtype, x.dtype)
            self.assertGreater(max(y[:worker.RATE]), .5)
            self.assertLessEqual(np.max(np.abs(y)), 1)
            self.assertFalse(y[-worker.RATE:].any())
            np.testing.assert_array_equal(x, original)
        for lang in ("ar", "mixed", "zh", None):
            self.assertIs(quality.level_volume(x, lang), x)
        for audio in (x[:300], np.zeros_like(x), np.full_like(x, .0002), np.full_like(x, .2)):
            self.assertIs(quality.level_volume(audio, "en"), audio)

    def test_auto_detect_reuses_base_and_does_not_pin_weak_guess(self):
        model = Mock()
        for confidence, expected in ((.92, "en"), (.21, None)):
            model.detect_language.return_value = ("en", confidence, [])
            with patch.object(worker, "installed", return_value=("base", Path("base"))), \
                    patch.object(worker, "load_model", return_value=model):
                result = worker.identify(np.ones(worker.RATE), runtime.choose(4, 8, 5),
                                         Mock(get_supported_compute_types=lambda _: {"int8"}), {}, False)
                self.assertEqual(result, (expected, "base", model))

    def test_darija_uses_arabic_and_mixed_stays_multilingual(self):
        for selection, code in (("ary", "ar"), ("mixed", None)):
            model = Mock()
            segment = SimpleNamespace(words=None, start=0, end=1, text="speech")
            model.transcribe.return_value = ([segment], SimpleNamespace(language="ar"))
            with patch.object(worker.darija, "prepare", return_value=None), \
                    patch.object(worker, "detect", return_value=runtime.choose(4, 8, 6)), \
                    patch.object(worker, "resolve", return_value=("small", Path("small"))) as resolve, \
                    patch.object(worker, "load_model", return_value=model), patch.object(worker, "emit"):
                worker.run(Path("docs/assets/speech.wav"), "balanced", selection, cpu_only=True)
            self.assertEqual(resolve.call_args.args[0][0], "small")
            self.assertEqual(model.transcribe.call_args.kwargs["language"], code)
            self.assertEqual(model.transcribe.call_args.kwargs["multilingual"], selection == "mixed")
