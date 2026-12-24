"""Hardware policy shared by the desktop and the isolated worker."""
from dataclasses import dataclass
import os
from pathlib import Path
import sys

import psutil

FROZEN = getattr(sys, "frozen", False)
RESOURCES = Path(__file__).resolve().parent.parent
VERSION = "1.5.0"


def data_home():
    home = Path.home()
    if sys.platform == "darwin":
        base = home / "Library" / "Application Support"
    elif sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA", home / "AppData" / "Local"))
    else:
        base = Path(os.environ.get("XDG_DATA_HOME", home / ".local" / "share"))
    return base / "Sonaform"


def model_home():
    return data_home() / "models" if FROZEN else RESOURCES / "models"


@dataclass(frozen=True)
class Profile:
    model: str
    threads: int
    seconds: int
    available_gib: float = 1.0


def choose(physical, logical, available_gib):
    threads = max(1, min(6, physical, logical - 1))
    constrained = threads <= 2 or available_gib < 2.5
    return Profile("tiny" if constrained else "base", threads, 45 if constrained else 90,
                   available_gib)


def detect():
    logical = os.cpu_count() or 1
    try:
        logical = len(psutil.Process().cpu_affinity())
    except (AttributeError, OSError, psutil.Error):
        pass
    try:
        cores = psutil.cpu_count(logical=False) or max(1, logical // 2)
        free = psutil.virtual_memory().available / 2**30
    except (OSError, psutil.Error):
        cores, free = 2, 1
    return choose(cores, logical, free)


def worker_command():
    python = Path(sys.executable)
    if FROZEN:
        return str(python), ["--worker"]
    if python.name.lower() == "pythonw.exe":
        python = python.with_name("python.exe")
    return str(python), ["-m", "sona.worker"]
