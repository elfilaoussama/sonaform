"""Local Cohere Transcribe 2 Nano inference using the pinned 8-bit ONNX export."""
from http.client import IncompleteRead
import shutil
from functools import wraps
import sys

import psutil

from . import models

LANGUAGES = {"en", "ar", "fr"}
ROOT = models.ROOT / "cohere-nano"
REVISION = "c0ae7fc1dd08f12e7bc4a381a08b271e0e9a7632"
URL = f"https://huggingface.co/AugmentedHearing/cohere-transcribe-2.0-nano-onnx/resolve/{REVISION}/"
FILES = {
    "LICENSE": ("cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30", 11358),
    "NOTICE": ("5d788fe643e184268ac38e68040f9a6d9e9bc7226187fdd47107b461e7bcc50a", 462),
    "vocab.txt": ("21ab6cd6f8e45f78021764f2e904e66434ff3a82508463a7f0a218eada320899", 207432),
    "preprocessor.onnx": ("af35125d4b94b6425f222d1d85c11fe839b66c709770177ad1c174ce347d548d", 1190501),
    "decoder.int8.onnx": ("ded4bc9fe0c527307fd2a14413a23a423ce09e5fc6e987dff6209898acca3ce6", 152210239),
    "encoder.int8.onnx": ("b06b9cb352dad7695657fd8e37c3d11f4a156e87297aaf41b208bbe8d72b6b98", 569336058),
}
MIN_RAM = 2.25


def ready():
    return all((ROOT / f).is_file() for f in FILES)


def prepare(ask, report):
    missing = [f for f, (digest, _) in FILES.items() if not models.verified(ROOT / f, digest)]
    if not missing:
        return True
    if not ask:
        return False
    ROOT.mkdir(exist_ok=True, parents=True)
    total = sum(FILES[f][1] for f in missing)
    if shutil.disk_usage(ROOT).free < total + 256 * 2**20:
        report("Low disk space. Continuing offline…")
        return False
    if not ask("nano", True, (total + 999999) // 1000000):
        return False
    done = 0
    for filename in missing:
        def progress(n):
            report(f"Downloading Nano · {(done+n)/1e6:.1f} / {total/1e6:.1f} MB")
        for attempt in range(2):
            try:
                models.fetch(URL + filename + "?download=true", ROOT / filename,
                             FILES[filename][0], progress, timeout=180)
                break
            except (OSError, IncompleteRead):
                if attempt:
                    report("Download interrupted. Continuing offline…")
                    return False
        done += FILES[filename][1]
    return True


def runtime_errors(call):
    """ONNX Runtime defines its own exception classes outside RuntimeError."""
    @wraps(call)
    def wrapped(*args, **kwargs):
        try:
            return call(*args, **kwargs)
        except Exception as exc:
            if not type(exc).__module__.startswith("onnxruntime"):
                raise
            raise RuntimeError("Nano could not process this recording.") from exc
    return wrapped


class Recognizer:
    @runtime_errors
    def __init__(self, profile):
        import onnxruntime as ort
        from tokenizers.decoders import ByteFallback

        if psutil.virtual_memory().available < MIN_RAM * 2**30:
            raise MemoryError
        try:
            process = psutil.Process()
            if sys.platform == "win32":
                process.nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
            else:
                process.nice(max(process.nice(), 8))
        except (OSError, psutil.Error):
            pass
        cfg = ort.SessionOptions()
        cfg.intra_op_num_threads = max(1, min(3, profile.threads - 1))
        cfg.inter_op_num_threads = 1
        cfg.add_session_config_entry("session.intra_op.allow_spinning", "0")

        def load(name):
            return ort.InferenceSession(str(ROOT / name), sess_options=cfg,
                                        providers=["CPUExecutionProvider"])

        self.prep = load("preprocessor.onnx")
        self.encoder = load("encoder.int8.onnx")
        self.decoder = load("decoder.int8.onnx")
        rows = (ROOT / "vocab.txt").read_text("utf8").splitlines()
        self.vocab = {int(idx): token for token, idx in (r.rsplit(" ", 1) for r in rows if r.strip())}
        self.ids = {token: idx for idx, token in self.vocab.items()}
        self.bytes = ByteFallback()

    @runtime_errors
    def transcribe(self, audio, language):
        import numpy as np

        if psutil.virtual_memory().available < 512 * 2**20:
            raise MemoryError
        features = self.prep.run(None, {"waveform": audio[None, :]})[0]
        k, v, _ = self.encoder.run(None, {"features": features})
        a = b = np.zeros((4, 1, 4, 0, 128), np.float32)
        prompt = ["▁", "<|startofcontext|>", "<|startoftranscript|>", "<|pnc|>",
                  "<|verbatim|>", f"<|{language}|>"]
        tokens = [self.ids[piece] for piece in prompt]
        words = []
        for _ in range(512 - len(prompt)):
            logits, a, b = self.decoder.run(None, {
                "input_ids": np.array([tokens], dtype=np.int64), "past_k": a,
                "past_v": b, "cross_k": k, "cross_v": v})
            token = int(logits.reshape(-1, 16384)[-1].argmax())
            if token == self.ids["<|endoftext|>"]:
                return self.bytes.decode(words).replace("▁", " ").strip()
            tokens = [token]
            piece = self.vocab[token]
            if not piece.startswith("<|"):
                words.append(piece)
        raise ValueError("Speech section too long for Nano.")
