"""Optional pinned fihrIA models. Models and the local CPU engine are separate downloads."""
from contextlib import contextmanager
from dataclasses import dataclass
import os
import hashlib
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory
import time
import wave
import zipfile
from http.client import IncompleteRead

import psutil

from .models import ROOT, fetch, verified

BUILD = "b13538"
ENGINE = ROOT / ("llama-" + BUILD)
APACHE = "cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30"
MIT = "94f29bbed6a22c35b992c5c6ebf0e7c92f13b836b90f36f461c9cf2f0f1d010d"
RUNTIMES = {
    ("win32", "x86_64"): ("win-cpu-x64.zip", 27730813,
                          "39bbe7541cb37939c17f71bbc427ed93ab9d396533d77e041255c5b3fd1eeadd"),
    ("linux", "x86_64"): ("ubuntu-x64.tar.gz", 24803276,
                          "8b9fbe6d4675e6e28211cae1d99606fd490b47ddd547ae29763db376801e7e39"),
    ("darwin", "arm64"): ("macos-arm64.tar.gz", 17870025,
                          "0c52b48eb58dd2535028127c4944a97e65fb2b09fbab3ac47e457269b11d4e2a"),
}


@dataclass(frozen=True)
class Pack:
    size: str
    revision: str
    weights: str
    projector: str
    total: int
    ram: float

    @property
    def folder(self):
        return ROOT / ("fihria-" + self.size)

    @property
    def model(self):
        return self.folder / f"fihria-asr-{self.size}b-Q4_K_M.gguf"

    @property
    def audio(self):
        return self.folder / f"mmproj-fihria-asr-{self.size}b-BF16.gguf"


PACKS = {
    "balanced": Pack("0.6", "9214202587e33a5d26772567df96ab529b5e5343",
                     "1d73087f5eb6089dd232dcd4e5678871ea1344529b462e76b9d206c1f38b2e8d",
                     "2391de296c0ae41d578a3eb9f946e81c245ea52043d9edbb0cb1075e5095ef35",
                     720682240, 2.25),
    "best": Pack("1.7", "954aa95cfc17651e02970357950528c01bfc7fb6",
                 "f7cd488acee8dc3379bf51dedae0e698a7388b44d94e3b327ed22fd839b3850e",
                 "63be5803069b43c290e03b78833e81c2343c75cde5969c6370b826a3341fd65a",
                 1641718560, 3.5),
}


def runtime():
    machine = platform.machine().lower()
    return RUNTIMES.get((sys.platform, "x86_64" if machine == "amd64" else machine))


def files(pack):
    suffix, _, digest = runtime()
    repo = f"https://huggingface.co/fihriaLab/fihrIA-ASR-{pack.size}B-GGUF/resolve/{pack.revision}/"
    archive = f"llama-{BUILD}-bin-{suffix}"
    yield pack.folder / "LICENSE", APACHE, repo + "LICENSE"
    yield ENGINE / "LICENSE-llama", MIT, f"https://raw.githubusercontent.com/ggml-org/llama.cpp/{BUILD}/LICENSE"
    yield ENGINE / archive, digest, f"https://github.com/ggml-org/llama.cpp/releases/download/{BUILD}/{archive}"
    yield pack.model, pack.weights, repo + pack.model.name
    yield pack.audio, pack.projector, repo + pack.audio.name


def ready(pack):
    return bool(runtime()) and all(path.is_file() for path, _, _ in files(pack))


def prepare(mode, profile, ask, report):
    """Offer one download at most. Prefer an installed smaller pack if offline."""
    if mode not in PACKS or not runtime():
        return None
    options = [PACKS[mode]]
    if mode == "best":
        options.append(PACKS["balanced"])
    offered = False
    for pack in options:
        if profile.available_gib < pack.ram or (pack.size == "1.7" and profile.threads < 3):
            continue
        try:
            missing = [(p, h, url) for p, h, url in files(pack) if not verified(p, h)]
            if not missing:
                return pack
            if not ask or offered:
                continue
            ROOT.mkdir(exist_ok=True, parents=True)
            size = pack.total + runtime()[1] + 13000
            if shutil.disk_usage(ROOT).free < size + 512 * 2**20:
                report("Low disk space. Continuing offline…")
                continue
            offered = True
            if not ask("fihria-" + pack.size, True, (size + 999999) // 1000000):
                continue
            for path, digest, url in missing:
                path.parent.mkdir(exist_ok=True, parents=True)

                def progress(count):
                    report(f"Downloading Darija support · {path.name} · {count / 1e6:.1f} MB")
                for attempt in range(2):
                    try:
                        fetch(url, path, digest, progress, timeout=180)
                        break
                    except (OSError, IncompleteRead):
                        if attempt:
                            raise
        except (OSError, IncompleteRead):
            report("Darija download unavailable. Continuing offline…")
            continue
        return pack
    return None


@contextmanager
def engine():
    """Run only files from the checked archive, unpacked into a private job directory."""
    suffix, _, digest = runtime()
    path = ENGINE / f"llama-{BUILD}-bin-{suffix}"
    exe = "llama-mtmd-cli" + (".exe" if sys.platform == "win32" else "")
    with TemporaryDirectory(prefix=f".{os.getpid()}-", dir=ENGINE) as tmp, path.open("rb") as src:
        if hashlib.file_digest(src, "sha256").hexdigest() != digest:
            raise OSError("Darija engine failed verification.")
        src.seek(0)
        folder = Path(tmp)
        zipped = suffix.endswith(".zip")
        with (zipfile.ZipFile(src) if zipped else tarfile.open(fileobj=src, mode="r:gz")) as archive:
            names = archive.namelist() if zipped else archive.getnames()
            for name in names:
                base = Path(name).name
                if not (base == exe or base.startswith("LICENSE") or
                        base.endswith((".dll", ".dylib", ".so")) or ".so." in base):
                    continue
                # Materialize library aliases as ordinary files, never create links.
                with (archive.open(name) if zipped else archive.extractfile(name)) as member:
                    with (folder / base).open("xb") as dst:
                        shutil.copyfileobj(member, dst)
        binary = folder / exe
        binary.chmod(0o700)
        yield binary


def threads_for(profile, busy):
    # Leave CPU capacity for interactive work. Re-evaluate at each speech window.
    cap = min(3, max(1, profile.threads // 2))
    if busy >= 75:
        return 1
    return max(1, cap - 1) if busy >= 45 else cap


def recognise(binary, pack, audio, profile):
    import numpy as np

    if psutil.virtual_memory().available < pack.ram * 2**30:
        raise MemoryError("Close other apps to free memory, or try Fast.")
    threads = str(threads_for(profile, psutil.cpu_percent(interval=.1)))
    path = binary.parent / "speech.wav"
    try:
        with wave.open(str(path), "wb") as out:
            out.setparams((1, 2, 16000, 0, "NONE", "NONE"))
            out.writeframes(np.clip(np.rint(audio * 32768), -32768, 32767).astype("<i2").tobytes())
        args = [str(binary), "-m", str(pack.model.absolute()), "--mmproj", str(pack.audio.absolute()),
                "--audio", path.name, "-p", " ", "--jinja", "--temp", "0",
                "-c", "1536", "-n", "512", "-b", "2048", "-ub", "512",
                "-ctk", "f16", "-ctv", "f16", "-t", threads, "-tb", threads,
                "--poll", "0", "--poll-batch", "0", "--offline", "-ngl", "0",
                "--no-mmproj-offload", "--no-warmup"]
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0)
        env = {k: v for k, v in os.environ.items() if not k.startswith(("LLAMA_", "GGML_"))}
        env["OMP_NUM_THREADS"] = threads
        if sys.platform.startswith("linux"):
            env.pop("LD_LIBRARY_PATH", None)
        with subprocess.Popen(args, cwd=binary.parent, stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                              creationflags=flags, env=env) as child:
            try:
                if sys.platform != "win32":
                    psutil.Process(child.pid).nice(10)
                limit = time.monotonic() + 300
                while True:
                    try:
                        data = child.communicate(timeout=.5)[0]
                        break
                    except subprocess.TimeoutExpired:
                        if time.monotonic() > limit:
                            raise RuntimeError("Darija recognition timed out.")
                        if psutil.virtual_memory().available < 512 * 2**20:
                            raise MemoryError("Memory is running low. Try Fast.")
            finally:
                if child.poll() is None:
                    child.kill()
        if child.returncode:
            raise RuntimeError("Darija recognition could not start on this computer.")
        return parse(data.decode("utf-8"))
    finally:
        path.unlink(missing_ok=True)


def parse(raw):
    import re
    if "<asr_text>" in raw:
        return raw.split("<asr_text>", 1)[1].strip()
    match = re.fullmatch(r"language\s+([a-zA-Z]+)\s*(.*)", raw.strip(), re.S)
    if not match:
        raise ValueError("Unexpected Darija transcript format.")
    return match[2].strip()


def stop_children(pid):
    if pid <= 0:
        return
    try:
        for child in psutil.Process(pid).children():
            if child.name().lower() in ("llama-mtmd-cli", "llama-mtmd-cli.exe"):
                child.kill()
    except psutil.Error:
        pass


def clean_job(pid):
    """Remove per-window audio and scratch files left by a cancelled worker."""
    if pid <= 0:
        return
    for folder in ENGINE.glob(f".{pid}-*"):
        try:
            if not folder.is_dir() or folder.is_symlink() or folder.resolve().parent != ENGINE.resolve():
                continue
            (folder / "speech.wav").unlink(missing_ok=True)
            for file in folder.iterdir():
                file.unlink()
            folder.rmdir()
        except OSError:
            pass
