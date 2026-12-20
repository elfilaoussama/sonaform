"""Fetch pinned evaluation files into the private data directory."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import ssl
import urllib.request
from concurrent.futures import ThreadPoolExecutor

ROOT = Path(os.environ["VAL"])
CV = "fsicoli/common_voice_22_0"
REVISIONS = {
    CV: "ae911de250fe9375d08e2daa2105b671d659d446",
    "linagora/SUMM-RE": "47cb4ec3437ef5497b6092b8c6d1e0b5b1d86dc0",
    "UBC-NLP/Casablanca": "8951b1b88e28c1107142ced57967b8d16350951d",
    "philgzl/demand": "29f46e613920cc05db198fd4ad7992e874e7f60f",
    "edinburghcstr/ami": "46f28f2503e2ec48f8867a84eef356c70476beab",
}
FILES = [(CV, f"transcript/{l}/test.tsv", l+".tsv") for l in ("ar","fr","en")]
FILES += [(CV, f"audio/{l}/test/{l}_test_0.tar", l+".tar") for l in ("ar","fr","en")]
FILES += [("philgzl/demand", "data/16k-000-000000.parquet", "noise.parquet"),
          ("edinburghcstr/ami", "ihm/test-00000-of-00004.parquet", "en.parquet"),
          ("UBC-NLP/Casablanca", "Egypt/test-00000-of-00002.parquet", "ar.parquet"),
          ("linagora/SUMM-RE", "data/test/test-00000-of-00028.parquet", "fr.parquet")]


def fetch(spec):
    repo, path, dest = spec
    meta = json.loads((ROOT/(repo.replace("/", "_")+".json")).read_text())
    if meta["sha"] != REVISIONS[repo]:
        raise ValueError("Unexpected data revision")
    item = next(s for s in meta["siblings"] if s["rfilename"] == path)
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.load_default_certs()
    url = f"https://huggingface.co/datasets/{repo}/resolve/{meta['sha']}/{path}?download=true"
    out = ROOT / dest
    def valid(file):
        if not file.exists() or file.stat().st_size != item["size"]:
            return False
        with file.open("rb") as stream:
            if "lfs" in item:
                return hashlib.file_digest(stream,"sha256").hexdigest() == item["lfs"]["sha256"]
            return hashlib.sha1(f"blob {item['size']}\0".encode()+stream.read()).hexdigest() == item["blobId"]
    if valid(out):
        return
    temp = ROOT/(dest+".part")
    for attempt in range(3):
        try:
            with urllib.request.urlopen(url,context=ctx,timeout=180) as src, temp.open("wb") as dst:
                shutil.copyfileobj(src,dst,524288)
            if not valid(temp):
                raise ValueError("Digest mismatch")
            temp.replace(out)
            print("Verified",dest,flush=True)
            return
        except Exception:
            if attempt == 2:
                raise


if __name__ == "__main__":
    ROOT.mkdir(parents=True, exist_ok=True)
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.load_default_certs()
    for name, revision in REVISIONS.items():
        path = ROOT/(name.replace("/", "_")+".json")
        if not path.exists():
            url = f"https://huggingface.co/api/datasets/{name}/revision/{revision}?blobs=true"
            with urllib.request.urlopen(url, context=context, timeout=60) as response:
                path.write_text(json.dumps(json.load(response)))
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(fetch, FILES))
