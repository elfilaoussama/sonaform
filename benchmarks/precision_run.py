"""One isolated CPU worker per candidate. Predictions stay outside the repository."""
import hashlib
import json
import os
from pathlib import Path
import random
import sys
import threading
import time

import numpy as np
import psutil
from sona import nano, runtime
from sona.quality import level_volume

ROOT = Path(os.environ["BENCH"])
DATA = ROOT / "clips"
THREADS = 3
CLOCK = time.perf_counter
nano.ROOT = Path(os.environ["NANO_DIR"])


class Confidence:
    """Observe the existing greedy decoder without changing token selection."""
    def __init__(self, decoder, eos):
        self.session = decoder
        self.eos = eos
        self.loss = []

    def run(self, *args):
        result = self.session.run(*args)
        logits = result[0].reshape(-1, 16384)[-1]
        if logits.argmax() != self.eos:
            self.loss.append(float(np.log(np.exp(logits - logits.max()).sum())))
        return result


def load(name):
    if name == "nano":
        assert nano.prepare(None, print)
        model = nano.Recognizer(runtime.choose(4, 8, 6))
        decoder = Confidence(model.decoder, model.ids["<|endoftext|>"])
        model.decoder = decoder

        def decode(x, lang):
            decoder.loss.clear()
            text = model.transcribe(x, lang)
            return text, float(np.mean(decoder.loss)) if decoder.loss else 100.
    elif name in ("large-v3", "turbo"):
        from faster_whisper import WhisperModel
        path = ROOT / name if name == "large-v3" else Path("models/turbo")
        model = WhisperModel(str(path), device="cpu", compute_type="int8",
                             cpu_threads=THREADS, num_workers=1, local_files_only=True)

        def decode(x, lang):
            parts, _ = model.transcribe(x, language=lang, beam_size=3, temperature=0.,
                                        condition_on_previous_text=False, vad_filter=False)
            return " ".join(p.text.strip() for p in parts), None
    elif name == "qwen":
        sys.path.insert(0, str(ROOT / "lib"))
        import sherpa_onnx as so
        base = ROOT / name
        model = so.OfflineRecognizer.from_qwen3_asr(
            encoder=str(base/"encoder.int8.onnx"), decoder=str(base/"decoder.int8.onnx"),
            conv_frontend=str(base/"conv_frontend.onnx"), tokenizer=str(base/"tokenizer"),
            num_threads=THREADS, feature_dim=128, max_new_tokens=256)

        def decode(x, lang):
            stream = model.create_stream()
            stream.accept_waveform(16000, x)
            model.decode_stream(stream)
            return stream.result.text, None
    elif name == "full":
        from precision_full import Full
        model = Full(ROOT/"full", nano.ROOT, THREADS)

        def decode(x, lang):
            return model.transcribe(x, lang), None
    else:
        raise ValueError(name)
    return decode


def schedule():
    rng = random.Random(507)
    groups = [sorted(DATA.glob(lang+"*.npy")) for lang in ("en", "ar", "fr")]
    for group in groups:
        assert len(group) == 6
        rng.shuffle(group)
    return [item for batch in zip(*groups) for item in batch]


def memory_guard():
    """End only the benchmark worker if the machine stays under pressure."""
    low = 0
    while True:
        low = low + 1 if psutil.virtual_memory().available < 384*2**20 else 0
        if low >= 8:
            print("Stopped for low system memory", file=sys.stderr, flush=True)
            os._exit(75)
        time.sleep(0.5)


def main(name, run):
    import av
    from av.audio.resampler import AudioResampler
    proc = psutil.Process()
    proc.nice(psutil.BELOW_NORMAL_PRIORITY_CLASS if sys.platform == "win32" else 8)
    if name in ("qwen", "full", "large-v3"):
        threading.Thread(target=memory_guard, daemon=True).start()
    output = ROOT / (run+".jsonl")
    if output.exists():
        raise FileExistsError(output)
    with av.open("docs/assets/speech.wav") as wav:
        resampler = AudioResampler(format="flt", layout="mono", rate=16000)
        warm = np.concatenate([a.to_ndarray().ravel() for f in wav.decode(audio=0)
                               for a in resampler.resample(f)])[:160000]
    t = CLOCK()
    decode = load(name)
    setup = CLOCK()-t
    t = CLOCK()
    check = decode(warm, "en")[0]
    print("Warmup", name, round(setup,2), check[:100], flush=True)
    warmup = CLOCK()-t
    paths = schedule()
    if run.startswith("second-"):
        first = [json.loads(s) for s in (ROOT/"nano.jsonl").read_text().splitlines()]
        assert len(first) == 18
        routed = {r["id"] for lang in ("en","ar","fr")
                  for r in sorted([v for v in first if v["id"].startswith(lang)],
                                  key=lambda v: -v["loss"])[:2]}
        paths = [p for p in paths if p.stem in routed]
    for path in paths:
        x = np.load(path, allow_pickle=False)
        lang = path.stem[:2]
        digest = hashlib.sha256(x).hexdigest()
        before = psutil.virtual_memory().available
        t = CLOCK()
        text, loss = decode(level_volume(x, lang), lang)
        elapsed = CLOCK()-t
        mem = proc.memory_info()
        row = dict(model=name, id=path.stem, sha256=digest, seconds=len(x)/16000,
                   text=text, loss=loss, setup=setup, warmup=warmup, elapsed=elapsed,
                   peak=mem.peak_wset/2**20, free=before/2**20)
        with output.open("a", encoding="utf8") as f:
            print(json.dumps(row, allow_nan=False), file=f)
        print(name, path.stem, round(elapsed,2), round(row["peak"]), flush=True)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else sys.argv[1])
