"""Automatic transcription choices. Manual selections bypass this policy."""
import shutil

from .models import MODELS, ROOT, prepare, present
from .nano import LANGUAGES

MODES = {"fast": "Fast", "balanced": "Balanced", "best": "Best accuracy"}


def candidates(mode, language, profile, accelerated):
    """Order safe options from preferred to lightest, using live headroom."""
    if mode == "best" and (language in LANGUAGES or language is None):
        mode = "balanced"
    ram, threads = profile.available_gib, profile.threads
    choices = []
    if mode == "best" and ram >= 3.5 and (threads >= 4 or accelerated("turbo")):
        choices.append("turbo")
    detailed = mode == "best" or (mode == "balanced" and language != "en")
    if detailed and ram >= 1.75 and (threads >= 3 or accelerated("small")):
        choices.append("small")
    if ram >= 1 and (mode != "fast" or language != "en"):
        choices.append("base")
    return [*choices, "tiny"]


def has_space(name):
    try:
        ROOT.mkdir(parents=True, exist_ok=True)
        return shutil.disk_usage(ROOT).free >= MODELS[name][-1] * 1_000_000 + 256 * 2**20
    except OSError:
        return False


def installed(choices, report, checked):
    for name in choices:
        if name in checked:
            return name, checked[name]
        if present(name):
            try:
                checked[name] = prepare(name, report, allow_download=False)
                return name, checked[name]
            except OSError:
                continue
    return None


def resolve(choices, report, ask, checked):
    """Ask once for the preferred model. Never fetch a fallback silently."""
    first = choices[0]
    local = installed(choices, report, checked)
    if local and local[0] == first:
        return local
    if ask and has_space(first) and ask(first, bool(local)):
        try:
            return first, prepare(first, report)
        except (OSError, RuntimeError):
            if not local:
                raise
            report("Download unavailable. Continuing offline…")
    if local:
        report("Using a smaller model on this device…")
        return local
    raise RuntimeError("No suitable model is ready. Check free space and install a model to continue.")


def level_volume(audio, language, rate=16000):
    """Lift sustained quiet passages using a smooth local peak envelope."""
    import numpy as np

    if language not in ("en", "fr") or len(audio) < rate:
        return audio
    hop = rate // 5
    # Each gain sees 800 ms on either side. Interpolate one hop at a time
    # to bound scratch memory independently of the length of the window.
    peaks = np.array([np.max(np.abs(audio[max(0, i - 4 * hop):i + 4 * hop]))
                      for i in range(0, len(audio) + hop, hop)])
    quiet = (peaks >= .001) & (peaks < .025)
    if not np.any(np.convolve(quiet, np.ones(5), mode="valid") >= 5):
        return audio
    if peaks.max() >= .025 and peaks.max() < 12 * np.median(peaks[quiet]):
        return audio
    gains = np.clip(.75 / np.maximum(peaks, 1e-6), 1, 180)
    gains[peaks < .0005] = 1
    ramp = np.arange(hop, dtype=np.float32) / hop
    out = np.empty_like(audio)
    for j, start in enumerate(range(0, len(audio), hop)):
        block = audio[start:start + hop]
        out[start:start + hop] = block * (gains[j] + ramp[:len(block)] * (gains[j + 1] - gains[j]))
    return np.clip(out, -1, 1, out=out)
