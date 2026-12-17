"""Optional, pinned NVIDIA runtime for PCs missing the CUDA math libraries."""
from http.client import HTTPException
import os
import platform
import shutil
import sys
from zipfile import BadZipFile, ZipFile

from .models import fetch
from .runtime import data_home


# NVIDIA's cuBLAS 12.4.5.8 wheels. Keep the download out of the base installer.
WHEELS = {
    "win32": (
        "e2/2a/4f27ca96232e8b5269074a72e03b4e0d43aa68c9b965058b1684d07c6ff8/"
        "nvidia_cublas_cu12-12.4.5.8-py3-none-win_amd64.whl",
        "5a796786da89203a0657eda402bcdcec6180254a8ac22d72213abc42069522dc",
        396895858, ("bin/cublasLt64_12.dll", "bin/cublas64_12.dll")),
    "linux": (
        "ae/71/1c91302526c45ab494c23f61c7a84aa568b8c1f9d196efa5993957faf906/"
        "nvidia_cublas_cu12-12.4.5.8-py3-none-manylinux2014_x86_64.whl",
        "2fc8da60df463fdefa81e323eef2e36489e1c94335b5358bcb38360adf75ac9b",
        363438805, ("lib/libcublasLt.so.12", "lib/libcublas.so.12")),
}


def folder():
    return data_home() / "accelerators/cu12/nvidia/cublas"


def installed():
    return sys.platform in WHEELS and all((folder() / name).is_file()
                                          for name in WHEELS[sys.platform][3])


def preload():
    import ctypes
    if installed():
        for name in WHEELS[sys.platform][3]:
            ctypes.CDLL(str(folder() / name))


def install(ask, status):
    if sys.platform not in WHEELS or platform.machine().lower() not in ("amd64", "x86_64"):
        return False
    url, digest, size, names = WHEELS[sys.platform]
    root = folder()
    archive = root / f".{os.getpid()}-runtime.part"
    part = root / f".{os.getpid()}-library.part"
    try:
        if installed():
            return False
        root.mkdir(parents=True, exist_ok=True)
        if shutil.disk_usage(root).free < 2 * 2**30 or not ask(round(size / 1e6)):
            return False

        def progress(done):
            if done > size:
                raise OSError("Unexpected download size")
            status(f"Preparing faster transcription… {100 * done // size}%")

        fetch("https://files.pythonhosted.org/packages/" + url, archive, digest, progress)
        with ZipFile(archive) as wheel:
            license_file, = [name for name in wheel.namelist() if name.lower().endswith("/license.txt")]
            entries = [(license_file, "License.txt")] + [("nvidia/cublas/" + n, n) for n in names]
            for member, relative in entries:
                target = root / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                with wheel.open(member) as src, part.open("wb") as dst:
                    shutil.copyfileobj(src, dst)
                part.replace(target)
        return True
    except (OSError, HTTPException, BadZipFile, KeyError, ValueError):
        status("Continuing with the standard setup…")
        return False
    finally:
        for tmp in (part, archive):
            try:
                tmp.unlink(missing_ok=True)
            except OSError:
                pass
