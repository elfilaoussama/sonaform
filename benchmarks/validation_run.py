"""Resumable private validation worker. Only this process receives audio."""
import argparse
import hashlib
import json
import os
import random
import sys
import threading
import time
import uuid

import numpy as np
import psutil

from precision_run import load, memory_guard, level_volume
from validation_sources import ROOT

LANGS = ("ar", "en", "fr")


def history(stage):
    path = ROOT/(stage+".jsonl")
    records = {}
    if path.exists():
        with path.open(encoding="utf8") as f:
            for line in f:
                row = json.loads(line)
                if row["id"] in records:
                    raise ValueError("Duplicate prediction")
                records[row["id"]] = row
    return records


def inputs(lang):
    return json.loads((ROOT/(lang+"-inputs.json")).read_text())


def route(items, first):
    for r in items:
        assert r["sha256"] == first[r["id"]]["sha256"]
    return sorted(items, key=lambda r: (-first[r["id"]]["loss"],r["id"]))[:len(items)//3]


def main(stage, languages):
    proc = psutil.Process()
    proc.nice(psutil.BELOW_NORMAL_PRIORITY_CLASS if sys.platform=="win32" else 8)
    threading.Thread(target=memory_guard, daemon=True).start()
    name = "nano" if stage=="nano" else "full"
    done = history(stage)
    first = history("nano") if stage=="review" else {}
    run = uuid.uuid4().hex
    model = None
    rng = random.Random(507)
    for lang in languages:
        for _ in range(180):
            if (ROOT/(lang+"-inputs.json")).exists():
                break
            time.sleep(5)
        items = inputs(lang)
        if stage == "review":
            if not (ROOT/(lang+"-locked")).exists():
                raise RuntimeError("Incomplete corpus")
            items = route(items, first)
        rng.shuffle(items)
        for i, row in enumerate(items):
            key = row["id"]
            if key in done:
                assert done[key]["sha256"] == row["sha256"]
                continue
            if model is None:
                import av
                with av.open("docs/assets/speech.wav") as file:
                    resampler = av.AudioResampler(format="flt",layout="mono",rate=16000)
                    warm = np.concatenate([a.to_ndarray().ravel() for f in file.decode(audio=0)
                                           for a in resampler.resample(f)])[:160000]
                start = time.perf_counter()
                model = load(name)
                setup = time.perf_counter()-start
                assert "meeting" in model(warm,"en")[0].lower()
                print(name, "ready", round(setup,2), flush=True)
            x = np.load(ROOT/"pcm"/(key+".npy"), allow_pickle=False)
            assert hashlib.sha256(x).hexdigest() == row["sha256"]
            start = time.perf_counter()
            cpu = time.process_time()
            error = ""
            try:
                text, loss = model(level_volume(x, lang), lang)
                if not text.strip():
                    error = "empty"
            except (ValueError,RuntimeError) as exc:
                text, loss, error = "", 100., type(exc).__name__
            taken = time.perf_counter()-start
            cpu = time.process_time()-cpu
            mem = proc.memory_info()
            data = dict(**row, run=run, model=name, text=text, loss=loss, setup=setup,
                        error=error, elapsed=taken, cpu=cpu, peak=mem.peak_wset/2**20)
            with (ROOT/(stage+".jsonl")).open("a",encoding="utf8") as stream:
                print(json.dumps(data,allow_nan=False),file=stream)
            if i%100==0 or i+1==len(items):
                print(stage,lang,i+1,len(items),round(taken,2),round(data["peak"]),flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=["nano","review"])
    parser.add_argument("languages", nargs="*", default=LANGS)
    args = parser.parse_args()
    main(args.stage,args.languages)
