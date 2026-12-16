"""Make paired clean and 10 dB fixtures from the public LibriSpeech dummy split."""
import hashlib
import io
from pathlib import Path
import ssl
import urllib.request
import wave

import av
import duckdb
import numpy as np

URL = ("https://huggingface.co/datasets/hf-internal-testing/librispeech_asr_dummy/"
       "resolve/5be91486e11a2d616f4ec5db8d3fd248585ac07a/clean/validation-00000-of-00001.parquet")
HASH = "4e69a06fa5edc90921e5e7e39a7084881f8b3ed9c805c574f4f39c6fde27c603"


def prepare():
    directory = Path(".checks")
    directory.mkdir(exist_ok=True)
    source = directory / "clean.parquet"
    if not source.exists():
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        context.load_default_certs()
        with urllib.request.urlopen(URL, context=context, timeout=60) as response:
            source.write_bytes(response.read())
    if hashlib.sha256(source.read_bytes()).hexdigest() != HASH:
        raise ValueError("Dataset checksum mismatch")
    rows = duckdb.execute("SELECT audio.bytes, text, id FROM read_parquet(?) ORDER BY id LIMIT 12",
                          [str(source)]).fetchall()
    parts, texts = [], []
    for blob, text, utterance in rows:
        print(utterance)
        with av.open(io.BytesIO(blob)) as stream:
            for frame in stream.decode(audio=0):
                if frame.sample_rate != 16000 or len(frame.layout.channels) != 1:
                    raise ValueError("Unexpected sample format")
                parts.append(frame.to_ndarray().reshape(-1).astype(np.float64))
        parts.append(np.zeros(4000))
        texts.append(text)
    samples = np.concatenate(parts)
    samples *= .75 / np.max(np.abs(samples))
    noise = np.random.default_rng(42).standard_normal(len(samples))
    noise *= np.sqrt(np.mean(samples**2) / (10 * np.mean(noise**2)))
    for name, data in [("clean", samples), ("noise", samples + noise)]:
        with wave.open(str(directory / f"{name}.wav"), "wb") as wav:
            wav.setparams((1, 2, 16000, 0, "NONE", "NONE"))
            wav.writeframes(np.clip(data * 32767, -32768, 32767).astype("<i2").tobytes())
    (directory / "reference.txt").write_text("\n".join(texts), encoding="utf-8")
    print(len(samples)/16000, "seconds")


if __name__ == "__main__":
    prepare()
