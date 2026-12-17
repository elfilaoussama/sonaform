"""Choose an inference device inside the worker, once per recording."""
from dataclasses import dataclass
import os
from pathlib import Path
import subprocess
import sys

import psutil

from . import acceleration


@dataclass(frozen=True)
class Device:
    kind: str
    precision: str
    index: int = 0


# Conservative starting budgets in MiB, including inference workspace and
# display headroom. Live free memory matters more than the card's capacity.
BUDGET = {"tiny": 768, "base": 1024, "small": 1792, "turbo": 3072, "large-v3": 5120}


def gpu_load(count):
    """Match physical cards in PCI order only when CUDA visibility is unmodified."""
    if os.getenv("CUDA_VISIBLE_DEVICES") is not None:
        return {}
    tool = (Path(os.environ.get("SystemRoot", "C:/Windows")) / "System32/nvidia-smi.exe"
            if sys.platform == "win32" else Path("/usr/bin/nvidia-smi"))
    try:
        text = subprocess.check_output(
            [str(tool), "--query-gpu=pci.bus_id,memory.free,utilization.gpu",
             "--format=csv,noheader,nounits"], text=True, timeout=2,
            stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        rows = sorted(line.split(",") for line in text.splitlines())
        if len(rows) == count and (count == 1 or os.getenv("CUDA_DEVICE_ORDER") == "PCI_BUS_ID"):
            return {i: (int(free), int(load)) for i, (_, free, load) in enumerate(rows)}
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    return {}


def cpu(engine):
    types = engine.get_supported_compute_types("cpu")
    return Device("cpu", "int8" if "int8" in types else "float32")


def choose_device(engine, name, duration_ms, *, cpu_only=False, threads=4):
    fallback = cpu(engine)
    if cpu_only or (name in ("tiny", "base") and 0 < duration_ms < 10_000):
        return fallback
    try:
        if sys.platform == "darwin":
            if (getattr(engine, "get_mps_device_count", lambda: 0)()
                    and psutil.virtual_memory().available // 2**20 >= BUDGET[name] + 1536
                    and "float16" in engine.get_supported_compute_types("mps")):
                return Device("mps", "float16")
            return fallback
        count = engine.get_cuda_device_count()
        if not count:
            return fallback
        load = gpu_load(count)
        for i in sorted(range(count), key=lambda idx: load.get(idx, (0, 0))[0], reverse=True):
            if i in load:
                free, busy = load[i]
                if free < BUDGET[name] or busy >= 90:
                    continue
            elif name not in ("tiny", "base"):
                continue
            types = engine.get_supported_compute_types("cuda", i)
            for precision in ("int8_float16", "float16", "int8_float32"):
                # A legacy GPU without fast half precision can lose to a
                # multi-core CPU on the smaller models, even for long files.
                if precision == "int8_float32" and threads >= 3 and name in ("tiny", "base"):
                    continue
                if precision in types:
                    return Device("cuda", precision, i)
    except (RuntimeError, ValueError, OSError, psutil.Error):
        pass
    return fallback


def load_model(directory, device, threads):
    from faster_whisper import WhisperModel

    if device.kind == "cuda":
        acceleration.preload()
    return WhisperModel(str(directory), device=device.kind, device_index=device.index,
                        compute_type=device.precision, cpu_threads=threads, local_files_only=True)
