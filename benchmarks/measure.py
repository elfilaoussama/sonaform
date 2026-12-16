"""Measure the production worker, including startup, VAD, decoding and alignment."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryFile
import time
import unicodedata

import psutil

from sona.models import MODELS, present
from sona.runtime import detect


def words(text):
    normalized = unicodedata.normalize("NFKC", text).casefold().replace("’", "'")
    return re.findall(r"[^\W_]+(?:'[^\W_]+)*", normalized)


def distance(reference, predicted):
    # Unit cost substitutions, deletions and insertions. Only retain one row.
    row = list(range(len(predicted) + 1))
    for i, a in enumerate(reference, 1):
        next_row = [i]
        for j, b in enumerate(predicted, 1):
            next_row.append(min(row[j] + 1, next_row[-1] + 1, row[j-1] + (a != b)))
        row = next_row
    return row[-1]


def measure(path, reference, model, language):
    if not present(model):
        raise ValueError(f"Install the model first with python -m sona.models {model}")
    cmd = [sys.executable, "-m", "sona.worker", str(path.resolve()), model, language, "1"]
    peak = 0
    with TemporaryFile() as stdout:
        start = time.perf_counter()
        with subprocess.Popen(cmd, stdout=stdout) as child:
            process = psutil.Process(child.pid)
            while child.poll() is None:
                try:
                    processes = [process, *process.children(recursive=True)]
                    peak = max(peak, sum(p.memory_info().rss for p in processes))
                except psutil.Error:
                    pass
                if time.perf_counter() - start > 3600:
                    child.kill()
                    raise TimeoutError("Worker exceeded an hour")
                time.sleep(.05)
        elapsed = time.perf_counter() - start
        stdout.seek(0)
        events = [json.loads(line) for line in stdout if line.strip()]
    if not events or child.returncode or not events[-1].get("complete"):
        raise RuntimeError(events[-1].get("error", "Worker failed") if events else "No results")
    cues = [e["cue"] for e in events if "cue" in e]
    duration = events[-1]["duration"] / 1000
    truth = words(reference)
    if not truth:
        raise ValueError("Supply a non-empty reference transcript")
    errors = distance(truth, words(" ".join(c["text"] for c in cues)))
    valid = all(0 <= c["start"] < c["end"] <= events[-1]["duration"] and
                (i == 0 or cues[i-1]["end"] <= c["start"]) for i, c in enumerate(cues))
    return dict(model=model, seconds=round(duration, 3), reference_words=len(truth),
                edits=errors, wer_pct=round(100 * errors / len(truth), 2),
                elapsed_s=round(elapsed, 2), rtf=round(elapsed / duration, 3),
                peak_mib=round(peak / 2**20), valid_cue_times=valid)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("media", type=Path)
    parser.add_argument("reference", type=Path)
    parser.add_argument("--language", default="en")
    parser.add_argument("--models", choices=MODELS, nargs="+", default=["tiny", "base"])
    args = parser.parse_args()
    print(json.dumps({"profile": vars(detect())}), flush=True)
    for model in args.models:
        print(json.dumps(measure(args.media, args.reference.read_text("utf-8"),
                                 model, args.language)), flush=True)
