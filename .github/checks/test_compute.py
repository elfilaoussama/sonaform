from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
from zipfile import ZipFile

from sona import acceleration, compute, worker


class ComputeTests(unittest.TestCase):
    def setUp(self):
        self.engine = Mock()
        self.engine.get_supported_compute_types.side_effect = lambda kind, *args: {
            "cpu": {"int8"}, "cuda": {"float16", "int8_float16"}, "mps": {"float16"}
        }[kind]
        self.engine.get_cuda_device_count.return_value = 2
        self.engine.get_mps_device_count.return_value = 1

    def select(self, name="base", duration=60000, **kw):
        return compute.choose_device(self.engine, name, duration, **kw)

    @patch("sys.platform", "linux")
    @patch("sona.compute.gpu_load", return_value={0: (8192, 95), 1: (3600, 22)})
    def test_busy_device_and_memory_budget(self, monitor):
        self.assertEqual(self.select("turbo"), compute.Device("cuda", "int8_float16", 1))
        self.assertEqual(self.select("large-v3").kind, "cpu")
        monitor.return_value = {}
        self.assertEqual(self.select("turbo").kind, "cpu")

    @patch("sys.platform", "win32")
    @patch("sona.compute.gpu_load", return_value={0: (1450, 5)})
    def test_legacy_gpu_and_cpu_headroom(self, monitor):
        self.engine.get_cuda_device_count.return_value = 1
        self.engine.get_supported_compute_types.side_effect = None
        self.engine.get_supported_compute_types.return_value = {"int8", "int8_float32"}
        self.assertEqual(self.select().kind, "cpu")
        self.assertEqual(self.select(threads=2).kind, "cuda")
        self.assertEqual(self.select("small", threads=2).kind, "cpu")

    @patch("sys.platform", "linux")
    def test_short_clips_retry_and_missing_driver(self):
        self.assertEqual(self.select(duration=3000).kind, "cpu")
        self.assertEqual(self.select(cpu_only=True).kind, "cpu")
        self.engine.get_cuda_device_count.assert_not_called()
        self.engine.get_cuda_device_count.side_effect = RuntimeError("Driver unavailable")
        self.assertEqual(self.select().kind, "cpu")

    @patch("sys.platform", "darwin")
    @patch("sona.compute.psutil.virtual_memory")
    def test_mac_shared_memory_and_intel(self, memory):
        memory.return_value.available = 8 * 2**30
        self.assertEqual(self.select("turbo"), compute.Device("mps", "float16"))
        memory.return_value.available = 2**30
        self.assertEqual(self.select().kind, "cpu")
        memory.return_value.available = 8 * 2**30
        self.engine.get_mps_device_count.return_value = 0
        self.assertEqual(self.select().kind, "cpu")

    @patch("sona.worker.prepare", return_value=Path("models/base"))
    @patch("sona.worker.choose_device", return_value=compute.Device("cuda", "float16"))
    def test_retry_partial_window_without_repeating_cues(self, choice, prepare):
        import numpy as np
        info = SimpleNamespace(language="en")
        def lines(text):
            for i in range(3):
                yield SimpleNamespace(words=None, start=i, end=i+1, text=text)
        def interrupted():
            yield from lines("discard")
            raise RuntimeError("out of memory")
        gpu, cpu = Mock(), Mock()
        gpu.transcribe.side_effect = [(lines("first"), info), (interrupted(), info)]
        cpu.transcribe.side_effect = [(lines("second"), info), (lines("third"), info)]
        events = []
        with patch.object(worker, "load_model", side_effect=[gpu, cpu]) as load, \
                patch.object(worker, "chunks", return_value=[np.ones(3 * worker.RATE)] * 3), \
                patch.object(worker, "emit", side_effect=lambda **e: events.append(e)):
            worker.run(Path("docs/assets/speech.wav"), "base", None, terms="example")
        self.assertEqual([call.args[1].kind for call in load.call_args_list], ["cuda", "cpu"])
        cues = [e["cue"] for e in events if "cue" in e]
        self.assertEqual([c["text"] for c in cues], ["first"] * 3 + ["second"] * 3 + ["third"] * 3)
        self.assertEqual([c["start"] for c in cues], list(range(0, 9000, 1000)))
        self.assertEqual(cpu.transcribe.call_args.kwargs["hotwords"], "example")
        self.assertTrue(events[-1]["complete"])

    @patch("sona.worker.prepare", return_value=Path("models/base"))
    @patch("sona.worker.choose_device", return_value=compute.Device("mps", "float16"))
    def test_cpu_failure_is_final(self, choice, prepare):
        with patch.object(worker, "load_model", side_effect=[OSError("GPU"), RuntimeError("CPU")]), \
                patch.object(worker, "emit"), self.assertRaisesRegex(RuntimeError, "CPU"):
            worker.run(Path("docs/assets/speech.wav"), "base", None)


class AccelerationTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        for name, value in (("sona.acceleration.folder", self.folder),
                            ("platform.machine", "AMD64"),
                            ("shutil.disk_usage", SimpleNamespace(free=3 * 2**30))):
            mocked = patch(name, return_value=value)
            mocked.start()
            self.addCleanup(mocked.stop)

    @patch("sys.platform", "win32")
    @patch("sona.acceleration.fetch")
    def test_decline_low_space_and_connection_failure(self, fetch):
        self.assertFalse(acceleration.install(lambda mb: False, Mock()))
        ask = Mock(return_value=True)
        with patch("shutil.disk_usage", return_value=SimpleNamespace(free=400)):
            self.assertFalse(acceleration.install(ask, Mock()))
        ask.assert_not_called()
        fetch.assert_not_called()
        fetch.side_effect = OSError("offline")
        self.assertFalse(acceleration.install(ask, Mock()))
        ask.assert_called_once_with(397)
        self.assertEqual(list(self.folder.iterdir()), [])

    def test_only_pinned_runtime_members_are_installed(self):
        for system, (url, digest, size, names) in acceleration.WHEELS.items():
            def download(source, path, sha, progress):
                self.assertEqual(source, "https://files.pythonhosted.org/packages/" + url)
                self.assertEqual(sha, digest)
                with ZipFile(path, "w") as wheel:
                    wheel.writestr("dist-info/License.txt", "license")
                    wheel.writestr("unexpected.exe", "extra")
                    for name in names:
                        wheel.writestr("nvidia/cublas/" + name, "mock")
                progress(size)
            with patch("sys.platform", system), patch.object(acceleration, "fetch", download):
                self.assertTrue(acceleration.install(lambda mb: True, Mock()))
                self.assertTrue(acceleration.installed())
                self.assertFalse((self.folder / "unexpected.exe").exists())
                self.assertFalse(list(self.folder.glob("*.part")))
                self.assertEqual((self.folder / "License.txt").read_text(), "license")
