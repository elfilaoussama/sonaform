from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from sona import runtime, models


class RuntimeTests(TestCase):
    def test_thread_limits(self):
        self.assertEqual(runtime.choose(1, 1, 8).threads, 1)
        self.assertEqual(runtime.choose(4, 4, 8).threads, 3)
        self.assertEqual(runtime.choose(32, 64, 32).threads, 6)

    def test_recommendations(self):
        self.assertEqual(runtime.choose(8, 8, 1).model, "tiny")
        self.assertEqual(runtime.choose(2, 4, 8).seconds, 45)
        self.assertEqual(runtime.choose(4, 8, 6).model, "base")

    def test_read_only_bundle(self):
        if not models.present("tiny"):
            self.skipTest("Tiny model is not installed")
        with TemporaryDirectory() as temp:
            dest = Path(temp) / "cache"
            with patch.object(models, "ROOT", dest), patch.object(models, "fetch") as fetch:
                self.assertEqual(models.prepare("tiny", print), models.BUNDLED / "tiny")
                fetch.assert_not_called()
                self.assertFalse(dest.exists())

    def test_frozen_worker(self):
        with patch.object(runtime, "FROZEN", True):
            self.assertEqual(runtime.worker_command()[1], ["--worker"])
            self.assertNotEqual(runtime.model_home(), runtime.RESOURCES / "models")
