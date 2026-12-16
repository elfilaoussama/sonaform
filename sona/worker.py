"""Isolated CPU worker. Stdout carries newline-delimited JSON to Qt."""
import itertools
import json
import os
from pathlib import Path
import sys

from .models import prepare
from .runtime import detect
from .transcript import timed_cues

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


def run(path, name, language, filter_silence=True, terms=None):
    import av
    import numpy as np

    mixed = language == "mixed"
    status("Reading audio track…")
    with path.open("rb") as source, av.open(source, metadata_errors="ignore",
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
        model = None
        profile = detect()
        for audio in chunks(media, profile.seconds):
            offset = delay + round(samples * 1000 / RATE)
            samples += len(audio)
            limit = delay + round(samples * 1000 / RATE)
            if np.max(np.abs(audio)) < 1e-5:
                emit(position=limit)
                continue
            if model is None:
                status("Checking model…")
                directory = prepare(name, status)
                status(f"Loading {name.title()} on CPU…")
                from faster_whisper import WhisperModel
                from ctranslate2 import get_supported_compute_types
                precision = "int8" if "int8" in get_supported_compute_types("cpu") else "float32"
                model = WhisperModel(str(directory), device="cpu", compute_type=precision,
                                     cpu_threads=profile.threads,
                                     local_files_only=True)
            status("Transcribing…")
            segments, info = model.transcribe(
                audio, language=None if mixed else language, multilingual=mixed, hotwords=terms,
                beam_size=1 if name == "tiny" else 3, word_timestamps=True,
                vad_filter=filter_silence, vad_parameters={"min_silence_duration_ms": 750},
                condition_on_previous_text=False,
            )
            for cue in timed_cues(segments, offset, limit):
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


def main():
    os.environ.update(OPENBLAS_NUM_THREADS="1", HF_HUB_OFFLINE="1",
                      HF_HUB_DISABLE_TELEMETRY="1", TOKENIZERS_PARALLELISM="false")
    try:
        import av
        terms = None
        if "--terms-stdin" in sys.argv[5:]:
            terms = sys.stdin.buffer.read(1200).decode("utf-8").strip()[:300] or None
        run(Path(sys.argv[1]), sys.argv[2], sys.argv[3] or None, sys.argv[4] == "1", terms)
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
