import unittest
from benchmarks.check import compare
from benchmarks.measure import words, distance
from sona.models import MODELS, manifest


class BenchmarkTests(unittest.TestCase):
    def test_daily_targets_and_missing_data(self):
        point = dict(wer_pct=10, rtf=0.6, peak_mib=1536, valid_cue_times=True,
                     seconds=45, reference_words=80)
        clean = {"base": point}
        self.assertEqual(list(compare(clean, clean)), [("base", [])])
        bad = dict(point, wer_pct=16, rtf=1.2)
        self.assertEqual(list(compare(clean, {"base": bad})),
                         [("base", ["noisy WER", "speed"])])
        with self.assertRaises(ValueError):
            list(compare(clean, {}))

    def test_edit_operations(self):
        for a, b in [("a b", "a c"), ("a b", "a"), ("a", "a b"), ("a", "")]:
            self.assertEqual(distance(words(a), words(b)), 1)
        self.assertEqual(distance([], []), 0)

    def test_normalization_does_not_hide_misspellings(self):
        self.assertEqual(words("L’ÉCOLE, １２! مرحبا"), ["l'école", "12", "مرحبا"])
        self.assertNotEqual(words("Jon"), words("John"))
        self.assertNotEqual(words("15"), words("fifteen"))

    def test_model_artifacts(self):
        for name in MODELS:
            files = manifest(name)
            self.assertIn("model.bin", files)
            self.assertIn("tokenizer.json", files)
            for digest in files.values():
                self.assertRegex(digest, "^[0-9a-f]{64}$")
            if name in {"turbo", "large-v3"}:
                self.assertIn("preprocessor_config.json", files)
                self.assertIn("vocabulary.json", files)
            else:
                self.assertIn("vocabulary.txt", files)
