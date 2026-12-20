"""Download exact benchmark exports into BENCH. No remote model code is imported."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import ssl
from urllib.request import urlopen

from sona import models, nano

ROOT = Path(os.environ["BENCH"])
FULL = ("onnx-community/cohere-transcribe-2.0-ONNX",
        "03597dd031704c6ca168d70cfe7026176dd952b5")
QWEN = ("thieunv-asilla/sherpa-onnx-qwen3-asr-1.7B-int8",
        "69eb686fd94a4a865bb5340a3d6ac0d7f1fec0d5")


def verified(path, item):
    if not path.is_file() or path.stat().st_size != item["size"]:
        return False
    if "lfs" in item:
        with path.open("rb") as fd:
            return hashlib.file_digest(fd, "sha256").hexdigest() == item["lfs"]["sha256"]
    prefix = ("blob "+str(item["size"])+"\0").encode()
    return hashlib.sha1(prefix+path.read_bytes()).hexdigest() == item["blobId"]


def download(folder, source, include):
    name, revision = source
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.load_default_certs()
    url = f"https://huggingface.co/api/models/{name}/revision/{revision}?blobs=true"
    with urlopen(url, timeout=60, context=ctx) as response:
        info = json.load(response)
    if info["sha"] != revision:
        raise ValueError("Unexpected model revision")
    for item in sorted(info["siblings"], key=lambda s: s["size"]):
        file = item["rfilename"]
        if not include(file):
            continue
        dest = ROOT / folder / file
        if not dest.resolve().is_relative_to((ROOT / folder).resolve()):
            raise ValueError("Unexpected model path")
        if verified(dest, item):
            continue
        dest.parent.mkdir(exist_ok=True, parents=True)
        if shutil.disk_usage(ROOT).free < item["size"] + 4*2**30:
            raise OSError("Insufficient space with a 4 GiB reserve")
        part = dest.with_suffix(dest.suffix+".part")
        url = f"https://huggingface.co/{name}/resolve/{revision}/{file}?download=true"
        with urlopen(url, timeout=180, context=ctx) as src, part.open("wb") as out:
            shutil.copyfileobj(src, out, 512*1024)
        if not verified(part, item):
            raise OSError(f"Failed verification for {file}")
        part.replace(dest)


if __name__ == "__main__":
    ROOT.mkdir(exist_ok=True, parents=True)
    nano.ROOT = Path(os.environ["NANO_DIR"])
    if not nano.prepare(lambda *_: True, print):
        raise OSError("Nano download failed")
    models.prepare("turbo", print)
    models.ROOT = ROOT
    models.BUNDLED = ROOT
    models.prepare("large-v3", print)
    download("qwen", QWEN, lambda f: f.endswith(".onnx") or f.startswith("tokenizer/"))
    download("full", FULL, lambda f: "_q4." in f or f in {
        "tokenizer.json", "preprocessor_config.json", "processor_config.json",
        "config.json", "generation_config.json"})
