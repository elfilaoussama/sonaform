"""Stream a fixed FLEURS validation subset. Never redistribute the recordings."""
import hashlib
import io
import json
import os
from pathlib import Path
import ssl
import tarfile
from urllib.request import urlopen

import av
import numpy as np

REV = "70bb2e84b976b7e960aa89f1c648e09c59f894dd"
DATA = Path(os.environ["BENCH"]) / "clips"


def collect(lang, locale):
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.load_default_certs()
    url = f"https://huggingface.co/datasets/google/fleurs/resolve/{REV}/data/{locale}/"
    with urlopen(url+"dev.tsv", context=ctx, timeout=120) as response:
        rows = {r[1]: r for line in response.read().decode().splitlines()
                if len(r := line.split("\t")) == 7}
    seen = set()
    counts = {"MALE": 0, "FEMALE": 0}
    with urlopen(url+"audio/dev.tar.gz", context=ctx, timeout=180) as response, \
            tarfile.open(fileobj=response, mode="r|gz") as archive:
        for member in archive:
            row = rows.get(Path(member.name).name)
            if not row or not member.isfile() or member.size > 2500000:
                continue
            gender = row[6]
            if gender not in counts or counts[gender] >= (6 if lang == "ar" else 3) or row[0] in seen:
                continue
            if not 5*16000 <= int(row[5]) <= 13*16000:
                continue
            with av.open(io.BytesIO(archive.extractfile(member).read())) as wav:
                assert wav.streams.audio[0].rate == 16000
                x = np.concatenate([f.to_ndarray().reshape(-1) for f in wav.decode(audio=0)])
            assert len(x) == int(row[5])
            if x.dtype.kind == "i":
                x = x.astype(float) / (2**(8*x.dtype.itemsize-1))
            audio = x.astype("<f4")
            key = lang + gender[0] + str(counts[gender])
            np.save(DATA / key, audio)
            meta = dict(id=row[0], file=row[1], text=row[3], gender=gender, lang=lang,
                        seconds=len(audio)/16000, sha256=hashlib.sha256(audio).hexdigest())
            (DATA / (key+".json")).write_text(json.dumps(meta), "utf8")
            seen.add(row[0])
            counts[gender] += 1
            print(key, meta["seconds"], flush=True)
            if len(seen) == 6:
                return
    raise RuntimeError(f"Incomplete sample for {locale}")


if __name__ == "__main__":
    DATA.mkdir(parents=True, exist_ok=True)
    for pair in [("en","en_us"), ("ar","ar_eg"), ("fr","fr_fr")]:
        if len(list(DATA.glob(pair[0]+"*.json"))) != 6:
            collect(*pair)
