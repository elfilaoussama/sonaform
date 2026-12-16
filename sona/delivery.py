"""Signed release metadata and resumable transfers. No remote commands or paths."""
import hashlib
import os
import subprocess
import tempfile
import json
from pathlib import Path
import platform
import re
import shutil
import sys
from time import time
from urllib.parse import urlsplit
import zipfile

import requests
from nacl.signing import VerifyKey
from packaging.version import Version

from .runtime import VERSION

PUBLIC_KEY = "7aba3859be245d0d261e8c185d336aa3dc24d9e4ce8fb594831b002556788dd9"
RELEASES = "https://github.com/elfilaoussama/sonaform/releases"
PACKAGE = "SonaformDesktop"
MAX_METADATA = 256 * 1024
NUMBER = r"(?:0|[1-9]\d{0,4})"
HOSTS = {"release-assets.githubusercontent.com", "objects.githubusercontent.com",
         "github-releases.githubusercontent.com"}


def version(value, beta=False):
    pattern = rf"{NUMBER}\.{NUMBER}\.{NUMBER}" + (rf"(?:-beta\.{NUMBER})?" if beta else "")
    if not isinstance(value, str) or not re.fullmatch(pattern, value, re.ASCII):
        raise ValueError("Invalid version")
    return Version(value)


def channel():
    if sys.platform == "darwin":
        return "osx-" + platform.machine().lower()
    return "win" if sys.platform == "win32" else "linux"


def native():
    folder = Path(sys.executable).parent
    if sys.platform == "win32":
        return (folder / "sq.version").is_file() and (folder.parent / "Update.exe").is_file()
    if sys.platform == "darwin":
        return (folder / "UpdateMac").is_file()
    return sys.platform == "linux" and Path(sys.executable).resolve() == Path("/opt/sonaform/Sonaform")


def canonical(data):
    return json.dumps(data, sort_keys=True, separators=(",", ":")).encode()


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def content_digest(path):
    # A delta can reconstruct the same app using different ZIP compression.
    hashes = {}
    with zipfile.ZipFile(path) as archive:
        for entry in archive.infolist():
            if entry.is_dir():
                continue
            if entry.filename in hashes:
                raise ValueError("Duplicate package entry")
            with archive.open(entry) as stream:
                hashes[entry.filename] = hashlib.file_digest(stream, "sha256").hexdigest()
    return hashlib.sha256(canonical(hashes)).hexdigest()


def authenticate(raw, target, current=VERSION, beta=False, platform_id=None):
    if len(raw) > MAX_METADATA or version(target, beta) <= version(current, True):
        raise ValueError("Invalid upgrade")
    envelope = json.loads(raw)
    data = envelope["release"]
    VerifyKey(bytes.fromhex(PUBLIC_KEY)).verify(canonical(data), bytes.fromhex(envelope["signature"]))
    if (data["channel"] != (platform_id or channel()) or data["version"] != target
            or not data["issued"] - 86400 <= time() < data["expires"]):
        raise ValueError("Wrong platform, version or time")
    files = data["assets"]
    if data.get("base") and version(data["base"], True) >= version(target, beta):
        raise ValueError("Invalid delta base")
    if [a["Type"] for a in files] not in (["Full"], ["Full", "Delta"]):
        raise ValueError("Invalid package set")
    for a in files:
        name = a["FileName"]
        if (not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{1,160}\.(?:nupkg|deb)", name)
                or name != Path(name).name or a["Version"] != target or a["PackageId"] != PACKAGE
                or not re.fullmatch("[a-fA-F0-9]{64}", a["SHA256"])
                or type(a["Size"]) is not int or not 0 < a["Size"] <= 2**31):
            raise ValueError("Invalid package")
    return data


def connect(url, offset=0):
    for _ in range(4):
        parsed = urlsplit(url)
        if parsed.scheme != "https" or not (url.startswith(RELEASES + "/download/")
                                            or parsed.netloc in HOSTS):
            raise ValueError("Unexpected download location")
        headers = {"Accept-Encoding": "identity", "User-Agent": "Sonaform-Updater"}
        if offset:
            headers["Range"] = f"bytes={offset}-"
        r = requests.get(url, timeout=(5, 15), headers=headers, stream=True, allow_redirects=False)
        if not r.is_redirect:
            if r.status_code not in (200, 206):
                r.close()
                raise OSError("Download unavailable")
            return r
        url = r.headers["Location"]
        r.close()
    raise ValueError("Too many redirects")


def receive(folder, target, asset, progress, cancelled):
    path = folder / asset["FileName"]
    size = asset["Size"]
    expected = asset["SHA256"].lower()
    if path.exists() and path.stat().st_size == size and digest(path) == expected:
        return path
    partial = path.with_suffix(path.suffix + ".part")
    offset = partial.stat().st_size if partial.exists() else 0
    if offset >= size:
        offset = 0
    if shutil.disk_usage(folder).free < size - offset + 64 * 1024**2:
        raise OSError("Insufficient space")
    with connect(f"{RELEASES}/download/v{target}/{path.name}", offset) as response:
        if response.status_code == 200:
            offset = 0
        elif response.headers.get("Content-Range") != f"bytes {offset}-{size-1}/{size}":
            raise ValueError("Invalid range")
        with partial.open("ab" if offset else "wb") as stream:
            for block in response.iter_content(256 * 1024):
                if cancelled():
                    raise InterruptedError()
                offset += len(block)
                if offset > size:
                    raise ValueError("Oversize package")
                stream.write(block)
                progress(offset, size)
    if offset < size:
        raise OSError("Interrupted download")
    if digest(partial) != expected:
        partial.unlink()
        raise ValueError("Package verification failed")
    partial.replace(path)
    return path


def probe(package, target):
    # Launch the authenticated payload before touching the installed app.
    with tempfile.TemporaryDirectory(prefix="sonaform-check-") as tmp:
        with zipfile.ZipFile(package) as archive:
            for name in archive.namelist():
                if name.startswith("lib/app/"):
                    archive.extract(name, tmp)
        exe = Path(tmp) / "lib/app/Sonaform.exe"
        env = dict(os.environ, QT_QPA_PLATFORM="offscreen", PYINSTALLER_RESET_ENVIRONMENT="1")
        subprocess.run([str(exe), "--update-probe", target], cwd=exe.parent, env=env,
                       timeout=45, check=True)


def stamp(path):
    s = path.stat()
    return s.st_size, s.st_mtime_ns, s.st_ctime_ns, s.st_ino


def prepare(folder, target, beta, progress, cancelled, current=VERSION, locator=None):
    version(target, beta)
    folder.mkdir(parents=True, exist_ok=True)
    manifest = folder / "signed.json"
    if manifest.exists():
        raw = manifest.read_bytes()
    else:
        with connect(f"{RELEASES}/download/v{target}/Sonaform-{channel()}.json") as response:
            raw = response.raw.read(MAX_METADATA + 1)
    try:
        data = authenticate(raw, target, current, beta)
    except Exception:
        manifest.unlink(missing_ok=True)
        raise
    if not manifest.exists():
        tmp = manifest.with_suffix(".tmp")
        tmp.write_bytes(raw)
        tmp.replace(manifest)
    full = data["assets"][0]
    if channel() == "linux":
        staged = receive(folder, target, full, progress, cancelled)
        return staged, stamp(staged), None
    import velopack
    manager = velopack.UpdateManager(str(folder), locator=locator)
    if manager.get_app_id() != PACKAGE or manager.get_current_version() != current:
        raise ValueError("Unexpected installation")
    assets = data["assets"]
    if data.get("base") != current:
        assets = [full]
    while True:
        (folder / f"releases.{channel()}.json").write_bytes(canonical({"Assets": assets}))
        info = manager.check_for_updates()
        if not info or info.IsDowngrade or info.TargetFullRelease.Version != target:
            raise ValueError("Unexpected update")
        delta = len(assets) == 2 and len(info.DeltasToTarget) == 1
        try:
            receive(folder, target, assets[-1] if delta else full, progress, cancelled)
            if cancelled():
                raise InterruptedError()
            progress(0, 0)
            manager.download_updates(info)
            packages = (Path.home() / "Library/Caches/velopack" / PACKAGE / "packages"
                        if sys.platform == "darwin" else Path(sys.executable).parent.parent / "packages")
            staged = (locator.PackagesDir if locator else packages) / full["FileName"]
            fingerprint = stamp(staged)
            if digest(staged) != full["SHA256"].lower() and content_digest(staged) != data["content"]:
                staged.unlink(missing_ok=True)
                raise ValueError("Staged files do not match")
        except InterruptedError:
            raise
        except Exception:
            if not delta:
                raise
            assets = [full]
            continue
        if cancelled():
            raise InterruptedError()
        if sys.platform == "win32":
            probe(staged, target)
        if stamp(staged) != fingerprint:
            raise ValueError("Package changed")
        return staged, fingerprint, (manager, info)
