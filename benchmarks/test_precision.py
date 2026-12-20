"""Check the metric and sampling contract without downloading weights or audio."""
import os
from unittest import TestCase
from unittest.mock import patch

import numpy as np

with patch.dict(os.environ, {"BENCH": ".", "NANO_DIR": "."}):
    import precision_score as score


class PrecisionScoreTests(TestCase):
    def test_edit_distance(self):
        self.assertEqual(score.distance([], ["a"]), 1)
        self.assertEqual(score.distance(["a", "b"], ["b"]), 1)
        self.assertEqual(score.distance(["a"], ["b"]), 1)
        self.assertEqual(score.distance(["a", "b"], ["a", "b"]), 0)

    def test_normalization_preserves_meaningful_differences(self):
        self.assertEqual(score.words("L’été, c'est ٢.", "fr"), ["l'été", "c'est", "2"])
        self.assertEqual(score.words("مَــرْحَبًا، ١٠", "ar"), ["مرحبا", "10"])
        self.assertNotEqual(score.words("إلى", "ar"), score.words("الى", "ar"))
        self.assertNotEqual(score.words("no", "en"), score.words("yes", "en"))

    def test_route_cost_and_corpus_weighting(self):
        ids = [f"{lang}{i}" for lang in score.LANGS for i in range(6)]
        first = {k: dict(elapsed=2, peak=4, setup=1, seconds=10) for k in ids}
        routed = {k for k in ids if int(k[-1]) < 2}
        next_pass = {k: dict(elapsed=5, peak=6, setup=3) for k in routed}
        base = {k: (5 if k in routed else 10, 1, 25, 1) for k in ids}
        fixed = {k: (5, 0, 25, 0) if k in routed else base[k] for k in ids}
        with patch.object(score, "score", return_value=fixed), patch("builtins.print"):
            result = score.summarize("second-full", next_pass, first, base, routed)
        self.assertEqual(result["all"]["wer"], 8)
        self.assertEqual(result["all"]["setup_s"], 4)
        self.assertEqual(result["all"]["elapsed"], 66)
        self.assertEqual(result["all"]["peak_mib"], 6)
        self.assertEqual(result["en"]["words"], 50)
        self.assertTrue(np.isfinite(result["en"]["delta_ci"]).all())
