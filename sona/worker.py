"""Isolated transcription worker. Stdout carries newline-delimited JSON to Qt."""
import itertools
from contextlib import ExitStack
import json
import os
from pathlib import Path
import sys

from . import acceleration, darija, nano
from .compute import choose_device, cpu, load_model
from .models import prepare
from .quality import MODES, candidates, installed, level_volume, resolve
from .runtime import detect
from .transcript import Cue, timed_cues

RATE = 16000
WINDOW = 90


def emit(**event):
    print(json.dumps(event, ensure_ascii=True), flush=True)


def status(message):
    emit(status=message)


def split_point(samples):
    """Prefer a low-energy 80 ms interval in the last 10 seconds."""
    import numpy as np

    width = RATE * 80 // 1000
    tail = samples[-10 * RATE:].reshape(-1, width)
    energy = np.mean(tail * tail, axis=1)
    # Prefer the last minimum when silence extends over many frames.
    return len(samples) - int(energy[::-1].argmin()) * width - width // 2


def chunks(container, seconds=WINDOW):
    import av
    import numpy as np

    resampler = av.AudioResampler(format="flt", layout="mono", rate=RATE)
    pending = np.empty(RATE * seconds, dtype=np.float32)
    filled = 0
    for frame in itertools.chain(container.decode(audio=0), [None]):
        if frame is not None:
            frame.pts = None
        for block in resampler.resample(frame):
            data = block.to_ndarray().reshape(-1)
            while data.size:
                take = min(data.size, pending.size - filled)
                pending[filled:filled + take] = data[:take]
                filled += take
                data = data[take:]
                if filled == pending.size:
                    cut = split_point(pending)
                    yield pending[:cut].copy()
                    filled -= cut
                    pending[:filled] = pending[cut:]
    if filled:
        yield pending[:filled].copy()


def identify(audio, profile, engine, checked, filter_silence):
    """Use only bundled or verified local weights for the language preview."""
    import numpy as np

    if filter_silence:
        from faster_whisper.vad import get_speech_timestamps
        speech = get_speech_timestamps(audio)
        if not speech:
            return None
        audio = np.concatenate([audio[s["start"]:s["end"]] for s in speech])
    options = ["base", "tiny"] if profile.available_gib >= 1 else ["tiny"]
    local = installed(options, status, checked)
    if local:
        try:
            probe = load_model(local[1], cpu(engine), profile.threads)
            code, probability, _ = probe.detect_language(audio=audio[:30 * RATE])
            return (code if probability >= .65 else None), local[0], probe
        except (RuntimeError, ValueError, MemoryError, OSError):
            pass
    return None, None, None


def run(path, name, language, filter_silence=True, terms=None, *, cpu_only=False, ask=None,
        ask_model=None, leveling=None, download_confirmed=False, allow_engine=True):
    import av
    import numpy as np

    mixed = language == "mixed"
    dialect = language == "ary"
    if dialect:
        language = "ar"
    mode = name if name in MODES else None
    if leveling is None:
        leveling = mode is not None
    status("Reading audio track…")
    with ExitStack() as stack, path.open("rb") as source, av.open(source, metadata_errors="ignore",
                                            options={"protocol_whitelist": "pipe"}) as media:
        if not media.streams.audio:
            raise ValueError("This file has no audio track. Choose a recording with speech.")
        stream = media.streams.audio[0]
        delay = max(0, round(1000 * (float((stream.start_time or 0) * stream.time_base)
                                     - (media.start_time or 0) / av.time_base)))
        duration = (round(stream.duration * stream.time_base * 1000) + delay
                    if stream.duration else round((media.duration or 0) / 1000))
        emit(duration=duration)
        samples = 0
        count = 0
        model = device = None
        profile = detect()
        specialist = dialect and mode in darija.PACKS and allow_engine and bool(darija.runtime())
        binary = pack = recognizer = None
        consider_nano = (not dialect and not terms and mode in ("balanced", "best")
                         and (language is None or language in nano.LANGUAGES))
        # A short, silence-aware window bounds the audio token count and KV cache.
        for audio in chunks(media, 25 if specialist else 30 if consider_nano else profile.seconds):
            offset = delay + round(samples * 1000 / RATE)
            samples += len(audio)
            limit = delay + round(samples * 1000 / RATE)
            if np.max(np.abs(audio)) < 1e-5:
                emit(position=limit)
                continue
            if specialist and device is None:
                start, end = 0, len(audio)
                if filter_silence:
                    from faster_whisper.vad import get_speech_timestamps
                    spans = get_speech_timestamps(audio)
                    if not spans:
                        emit(position=limit)
                        continue
                    start, end = spans[0]["start"], spans[-1]["end"]
                try:
                    if pack is None:
                        status("Checking Darija support…")
                        pack = darija.prepare(mode, profile, ask_model, status)
                    if pack:
                        if binary is None:
                            binary = stack.enter_context(darija.engine())
                            emit(selected_model="fihria-" + pack.size)
                        status("Transcribing Darija…")
                        # Retain quiet consonants and context around VAD boundaries.
                        # The speech bounds are used only to time the subtitle.
                        text = darija.recognise(binary, pack, audio, profile)
                        if not text:
                            raise ValueError("Empty Darija transcript.")
                        if count == 0:
                            emit(language="Moroccan Darija")
                        count += 1
                        cue = Cue(offset + round(start / 16), min(limit, offset + round(end / 16)), text)
                        emit(cue=vars(cue), position=limit)
                        continue
                except (RuntimeError, ValueError, MemoryError, OSError) as exc:
                    status(f"Darija unavailable ({type(exc).__name__}). Continuing offline…")
                # Retry only the unfinished window. Never request another download.
                specialist = False
                mode = "fast" if pack else "balanced"
                ask_model = ask = None
                profile = detect()
                status("Continuing with local Arabic recognition…")
                emit(darija_fallback="Arabic")
            if device is None and recognizer is None:
                os.environ.setdefault("CUDA_DEVICE_ORDER", "PCI_BUS_ID")
                import ctranslate2

                def device_for(candidate):
                    return choose_device(ctranslate2, candidate, duration - delay,
                                         cpu_only=cpu_only, threads=profile.threads)

                checked = {}
                probe_name = None
                if language is None and (mode or leveling):
                    status("Detecting spoken language…")
                    preview = identify(audio, profile, ctranslate2, checked, filter_silence)
                    if preview is None:
                        emit(position=limit)
                        continue
                    language, probe_name, model = preview
                    del preview
                status("Preparing transcription…")
                if consider_nano and language in nano.LANGUAGES:
                    model = None
                    consider_nano = False
                    mode = "balanced"
                    try:
                        if profile.available_gib >= nano.MIN_RAM and nano.prepare(ask_model, status):
                            status("Loading Nano…")
                            recognizer = nano.Recognizer(profile)
                            emit(selected_model="nano")
                    except (OSError, RuntimeError, ValueError, MemoryError, ImportError):
                        status("Nano unavailable. Continuing offline…")
                    ask_model = ask = None
                    if recognizer is None:
                        emit(nano_fallback=True)
                elif mode == "best" and (language in nano.LANGUAGES or language is None):
                    mode = "balanced"
            if recognizer is not None:
                try:
                    section = level_volume(audio, language) if leveling else audio
                    start, end = 0, len(section)
                    if filter_silence:
                        from faster_whisper.vad import get_speech_timestamps
                        spans = get_speech_timestamps(section)
                        if not spans:
                            emit(position=limit)
                            continue
                        start, end = spans[0]["start"], spans[-1]["end"]
                    status("Transcribing…")
                    text = recognizer.transcribe(section, language)
                    if not text:
                        raise ValueError("Empty transcript")
                    if not count:
                        emit(language=language)
                    count += 1
                    cue = Cue(offset + round(start / 16), min(limit, offset + round(end / 16)), text)
                    emit(cue=vars(cue), position=limit)
                    continue
                except (RuntimeError, ValueError, MemoryError, OSError, KeyError):
                    recognizer = None
                    profile = detect()
                    emit(nano_fallback=True)
            if device is None:
                if mode:
                    choices = candidates(mode, language, profile,
                                         lambda key: device_for(key).kind != "cpu")
                    if probe_name != choices[0]:
                        model = None
                    name, directory = resolve(choices, status, ask_model, checked)
                elif ask_model and not download_confirmed:
                    # A selected model may be present but fail its integrity check.
                    directory = resolve([name], status, ask_model, checked)[1]
                else:
                    directory = checked.get(name) or prepare(name, status)
                device = device_for(name)
                if name != probe_name or device.kind != "cpu":
                    model = None
                emit(selected_model=name)
            if leveling:
                audio = level_volume(audio, language)
            while True:
                try:
                    if model is None:
                        status("Loading speech recognition…")
                        model = load_model(directory, device, profile.threads)
                    status("Transcribing…")
                    segments, info = model.transcribe(
                        audio, language=None if mixed else language, multilingual=mixed, hotwords=terms,
                        beam_size=1 if name == "tiny" else 3, word_timestamps=True,
                        vad_filter=filter_silence, vad_parameters={"min_silence_duration_ms": 750},
                        condition_on_previous_text=False,
                    )
                    # GPU errors can surface during lazy decoding. Commit a window
                    # only after it succeeds so a retry never duplicates subtitles.
                    cues = timed_cues(segments, offset, limit)
                    if device.kind != "cpu":
                        cues = list(cues)
                    break
                except (RuntimeError, ValueError, MemoryError, OSError) as exc:
                    if device.kind == "cpu":
                        raise
                    model = None
                    if (ask and device.kind == "cuda" and "cublas" in str(exc).lower()
                            and any(word in str(exc).lower() for word in ("not found", "cannot", "could not"))):
                        installed = acceleration.install(ask, status)
                        ask = None
                        if installed:
                            continue
                    device = cpu(ctranslate2)
            for cue in cues:
                if count == 0:
                    language = "Mixed" if mixed else info.language
                    emit(language=language)
                count += 1
                emit(cue=vars(cue), position=cue.end)
            emit(position=limit)
        if not samples:
            raise ValueError("The audio track is empty or could not be decoded.")
        if not count:
            raise ValueError("No speech detected. Check the recording or try turning off the silence filter.")
        emit(duration=limit, complete=True)


def ask_download(size):
    emit(optional_download=size)
    return sys.stdin.buffer.readline(16).strip() == b"yes"


def ask_model_download(name, fallback, size=None):
    emit(model_download=name, fallback=fallback, size=size)
    return sys.stdin.buffer.readline(16).strip() == b"yes"


def main():
    os.environ.update(OPENBLAS_NUM_THREADS="1", HF_HUB_OFFLINE="1",
                      HF_HUB_DISABLE_TELEMETRY="1", TOKENIZERS_PARALLELISM="false")
    try:
        import av
        terms = None
        interactive = "--interactive" in sys.argv[5:]
        if interactive:
            terms = json.loads(sys.stdin.buffer.readline(8192)).strip()[:300] or None
        elif "--terms-stdin" in sys.argv[5:]:
            terms = sys.stdin.buffer.read(1200).decode("utf-8").strip()[:300] or None
        run(Path(sys.argv[1]), sys.argv[2], sys.argv[3] or None, sys.argv[4] == "1", terms,
            cpu_only="--cpu-only" in sys.argv[5:], ask=ask_download if interactive else None,
            ask_model=ask_model_download if interactive else None,
            download_confirmed="--download-confirmed" in sys.argv[5:],
            allow_engine="--no-external-engine" not in sys.argv[5:],
            leveling="--level" in sys.argv[5:] or sys.argv[2] in MODES)
    except Exception as exc:
        if isinstance(exc, (FileNotFoundError, PermissionError)):
            message = f"Check file access and model folder permissions. {exc}"
        elif isinstance(exc, MemoryError):
            message = "Not enough memory. Close other programs or select Tiny."
        elif "av" in locals() and isinstance(exc, av.error.FFmpegError):
            message = "Cannot decode this recording. Try a valid audio file or a video with audio."
        else:
            message = str(exc) or type(exc).__name__
        emit(error=message)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
