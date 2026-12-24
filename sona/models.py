"""Immutable model revisions. No Hugging Face API or login is required."""
import hashlib
import os
import shutil
import ssl
from http.client import IncompleteRead
from pathlib import Path
from tempfile import NamedTemporaryFile
from time import sleep
from urllib.request import urlopen

from .runtime import model_home, RESOURCES

ROOT = model_home()
BUNDLED = RESOURCES / "models"
# revision, config digest, weight digest, size in MB
MODELS = {
    "tiny": ("d90ca5fe260221311c53c58e660288d3deb8d356",
             "a73a28cdfe1c43ccc7202fa333d1f89c202477271407ae9a7f19afa52039cac8",
             "dcb76c6586fc06cbdac6dd21f14cfd129cc4cdd9dce19bf4ffa62e59cbe6e6d1", 78),
    "base": ("ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66",
             "56a6d8110d311f19c8f0471e562832c7527f146b567275bfca59fcf7c184da9a",
             "d01c3014881c9c6f3133c182f3d2887eb6ca1c789a7538c5c007196857a0a6a9", 148),
    "small": ("536b0662742c02347bc0e980a01041f333bce120",
              "b55496ac7940a7ae47d2c01eab40edfd8701feec1229d9cce3b40014383fb828",
              "3e305921506d8872816023e4c273e75d2419fb89b24da97b4fe7bce14170d671", 486),
    "turbo": ("0a363e9161cbc7ed1431c9597a8ceaf0c4f78fcf",
              "b0253ea6c0d3bea6b1e19e91a02acfd3b53f4467362efcb5a3e6b16c9b3a9b7e",
              "e76620f83d5f5b69efd3d87e3dc180c1bd21df9fbebacfd4335e5e1efcc018da", 1622),
    "large-v3": ("edaa852ec7e145841d8ffdb056a99866b5f0a478",
                 "a9306624f5ec14270a014b647e5c316b6e03a662c369758d1b90697a7b0655b9",
                 "69f74147e3334731bc3a76048724833325d2ec74642fb52620eda87352e3d4f1", 3091),
}
COMMON = {
    "tokenizer.json": "fb7b63191e9bb045082c79fd742a3106a12c99513ab30df4a0d47fa6cb6fd0ab",
    "vocabulary.txt": "34ce3fe1c5041027b3f8d42912270993f986dbc4bb34cf27f951e34a1e453913",
}


def manifest(name):
    _, config, weights, _ = MODELS[name]
    files = COMMON
    if name in ("turbo", "large-v3"):
        files = {
            "preprocessor_config.json": "7ccc62c6f2765af1f3b46c00c9b5894426835a05021c8b9c01eecb6dfb542711",
            "tokenizer.json": ("297b13372ac43916285644fb9687add3cc62ee2a1adb60da3dc25cc94c1871fd"
                               if name == "turbo" else
                               "6d8cbd7cd0d8d5815e478dac67b85a26bbe77c1f5e0c6d76d1ce2abc0e5f21ca"),
            "vocabulary.json": "c69260f2ab26d659b7c398f9a2b2b48ed0df16c3b47d7326782fd9cba71690c1",
        }
    return {**files, "config.json": config, "model.bin": weights}


def present(name):
    return any(all((folder / name / f).is_file() for f in manifest(name))
               for folder in (BUNDLED, ROOT))


def verified(path, expected):
    if not path.is_file():
        return False
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest() == expected


def fetch(url, path, digest, progress, *, timeout=30):
    with NamedTemporaryFile(dir=path.parent, prefix=f".{os.getpid()}-", suffix=".part",
                            delete=False) as stream:
        tmp = Path(stream.name)
    try:
        # Verify with the OS trust store, without inheriting TLS key logging.
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        context.load_default_certs()
        with urlopen(url, timeout=timeout, context=context) as response, tmp.open("wb") as out:
            while chunk := response.read(512 * 1024):
                out.write(chunk)
                progress(out.tell())
        if not verified(tmp, digest):
            raise OSError("The download did not pass verification.")
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def prepare(name, report, *, allow_download=True):
    revision, _, _, size = MODELS[name]
    files = manifest(name)
    repo = ("mobiuslabsgmbh/faster-whisper-large-v3-turbo" if name == "turbo"
            else f"Systran/faster-whisper-{name}")
    if BUNDLED != ROOT and all(verified(BUNDLED / name / f, h) for f, h in files.items()):
        return BUNDLED / name
    directory = ROOT / name
    if allow_download:
        directory.mkdir(parents=True, exist_ok=True)
    done = 0
    for filename, digest in files.items():
        path = directory / filename
        if not verified(path, digest):
            if not allow_download:
                raise FileNotFoundError(f"{name.title()} is missing or damaged.")
            if shutil.disk_usage(directory).free < max(0, size * 1_000_000 - done) + 100_000_000:
                raise OSError(f"Free up space in Drafts and storage before downloading {name.title()}.")
            url = f"https://huggingface.co/{repo}/resolve/{revision}/{filename}"

            def progress(count):
                report(f"Downloading {name.title()} model · {(done + count) / 1e6:.1f} / {size} MB")

            for attempt in range(3):
                progress(0)
                try:
                    fetch(url, path, digest, progress)
                    break
                except (OSError, IncompleteRead) as exc:
                    if attempt == 2:
                        raise RuntimeError(f"Could not download {name.title()}. Check your connection "
                                           f"and free disk space, then retry. {exc}") from exc
                    sleep(1 + attempt)
        done += path.stat().st_size
    return directory


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("model", nargs="?", choices=MODELS, default="base")
    print(prepare(parser.parse_args().model, print))
