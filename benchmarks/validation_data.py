"""Create a private, reference-separated validation set. No audio leaves this host."""
from collections import Counter, defaultdict
import csv
import hashlib
import io
import json
from pathlib import Path
import random
import tarfile

import av
import numpy as np

from validation_sources import ROOT
from precision_score import words

RATE = 16000
AUDIO = ROOT / "pcm"


def decode(data):
    with av.open(io.BytesIO(data)) as file:
        resampler = av.AudioResampler(format="flt", layout="mono", rate=RATE)
        arrays = [a.to_ndarray().ravel() for f in file.decode(audio=0) for a in resampler.resample(f)]
        arrays.extend(a.to_ndarray().ravel() for a in resampler.resample(None))
    return np.concatenate(arrays)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def candidates(lang, rng):
    with (ROOT / (lang+".tsv")).open(encoding="utf-8-sig") as fd:
        rows = list(csv.DictReader(fd, delimiter="\t", quoting=csv.QUOTE_NONE))
    rng.shuffle(rows)
    by_accent = defaultdict(list)
    pool = []
    for row in rows:
        if not row["client_id"].strip() or int(row["up_votes"]) < 2:
            continue
        if len(words(row["sentence"], lang)) < 6:
            continue
        pool.append(row)
        if row["accents"].strip():
            by_accent[row["accents"].strip()].append(row)
    while pool:
        for group in list(by_accent.values()):
            if group:
                yield group.pop()
            if pool:
                yield pool.pop()
        if not by_accent:
            yield pool.pop()


def background():
    import pyarrow.parquet as pq
    data = pq.ParquetFile(ROOT/"noise.parquet")
    result = defaultdict(list)
    for batch in data.iter_batches(batch_size=50):
        for row in batch.to_pylist():
            name, channel = row["name"].split("/")
            if channel.startswith("ch01_"):
                result[name].append(decode(row["audio"]))
    return {name:np.concatenate(arrays) for name,arrays in result.items()}


def mix(signal, noise, rng):
    start = rng.randrange(len(noise)-len(signal))
    bg = noise[start:start+len(signal)]
    gain = np.sqrt(np.mean(signal**2) / (10*np.mean(bg**2)))
    combined = signal + gain*bg
    return combined/max(1., np.max(np.abs(combined))/.99)


class Corpus:
    def __init__(self, lang):
        self.lang = lang
        self.seen = set()
        self.refs = []
        self.text = set()

    def add(self, audio, text, condition, cluster, accent="", source="", noise=None, rng=None):
        normalized = tuple(words(text, self.lang))
        key = digest(audio)
        if not normalized or normalized in self.text or key in self.seen:
            return 0
        if not RATE <= len(audio) <= 28*RATE or not np.all(np.isfinite(audio)) or np.max(abs(audio)) < 1e-5:
            return 0
        self.seen.add(key)
        self.text.add(normalized)
        scene = ""
        if noise is not None:
            scene = sorted(noise)[(len(self.refs)//5)%len(noise)]
            audio = mix(audio, noise[scene], rng).astype(np.float32)
        name = self.lang + f"{len(self.refs):05}"
        np.save(AUDIO/name,audio)
        self.refs.append(dict(id=name, seconds=len(audio)/RATE, sha256=digest(audio),
                              condition=condition, cluster=digest(cluster.encode()),
                              accent=accent, text=text, source=source, scene=scene))
        return len(normalized)

    def read(self):
        lang = self.lang
        noise = background()
        rng = random.Random(507)
        total = 0
        speakers = Counter()
        with tarfile.open(ROOT/(lang+".tar"),"r:") as archive:
            index = {Path(m.name).name:m for m in archive if m.isfile()}
            used = set()
            for row in candidates(lang, rng):
                speaker = row["client_id"]
                if row["path"] in used or speakers[speaker] >= 10:
                    continue
                used.add(row["path"])
                if row["path"] not in index:
                    continue
                signal = decode(archive.extractfile(index[row["path"]]).read())
                noisy = len(self.refs)%5 == 4
                count = self.add(signal, row["sentence"], "noise" if noisy else "read",
                                 speaker, row["accents"].strip(), row["path"],
                                 noise if noisy else None, rng)
                if count:
                    total += count
                    speakers[speaker] += 1
                if total >= 10000 and len(speakers) >= 30:
                    break
        print(lang, "read", total, "contributors",len(speakers),flush=True)
        if total < 10000 or len(speakers) < 30:
            raise ValueError("Read sample too small")

    def conversation(self):
        total = 0
        for audio, text, group, source in conversation_rows(self.lang):
            total += self.add(audio, text, "conversation", group, source=source)
            if total >= 1000:
                break
        print(self.lang, "conversation", total,flush=True)
        if total < 1000:
            raise ValueError("Conversation sample too small")

    def save(self):
        for kind in ("read","noise","conversation"):
            sample = [r for r in self.refs if r["condition"]==kind]
            print(self.lang,kind,len(sample),round(sum(r["seconds"] for r in sample),1),
                  len(set(r["accent"] for r in sample if r["accent"])),flush=True)
        (ROOT/(self.lang+"-refs.json")).write_text(json.dumps(self.refs),"utf8")
        public = [{k:r[k] for k in ("id","seconds","sha256")} for r in self.refs]
        tmp = ROOT/(self.lang+"-inputs.tmp")
        tmp.write_text(json.dumps(public),"utf8")
        tmp.replace(ROOT/(self.lang+"-inputs.json"))


def conversation_rows(lang):
    import pyarrow.parquet as pq
    rng = random.Random(508)
    file = pq.ParquetFile(ROOT/(lang+".parquet"))
    if lang == "fr":
        clips = []
        for batch in file.iter_batches(batch_size=1):
            item = batch.to_pylist()[0]
            x = decode(item["audio"]["bytes"])
            for seg in item["segments"]:
                start, end = round(seg["start"]*RATE), round(seg["end"]*RATE)
                if 3*RATE <= end-start <= 24*RATE and end <= len(x):
                    clips.append((x[start:end].copy(),seg["transcript"],item["meeting_id"],
                                  item["audio_id"]+"-"+str(start)))
            del item,x
        rng.shuffle(clips)
        yield from clips
    else:
        rows = file.read().to_pylist()
        rng.shuffle(rows)
        for item in rows:
            if lang == "en":
                text, group, source = item["text"],item["meeting_id"],item["audio_id"]
            else:
                text, group, source = item["transcription"],"Egypt",item["seg_id"]
            if len(words(text,lang)) >= 5:
                yield decode(item["audio"]["bytes"]),text,group,source


def extend(lang):
    if (ROOT/(lang+"-locked")).exists():
        return
    corpus = Corpus(lang)
    corpus.refs = json.loads((ROOT/(lang+"-refs.json")).read_text())
    assert all(r["condition"] != "conversation" for r in corpus.refs)
    corpus.seen = {r["sha256"] for r in corpus.refs}
    corpus.text = {tuple(words(r["text"], lang)) for r in corpus.refs}
    corpus.conversation()
    corpus.save()
    (ROOT/(lang+"-locked")).write_text(digest((ROOT/(lang+"-refs.json")).read_bytes()))


if __name__ == "__main__":
    AUDIO.mkdir(exist_ok=True)
    for language in ("ar","en","fr"):
        if not (ROOT/(language+"-refs.json")).exists():
            sample = Corpus(language)
            sample.read()
            sample.save()
        extend(language)
