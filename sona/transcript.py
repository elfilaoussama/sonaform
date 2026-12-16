"""Time values are integer milliseconds throughout the UI and exporters."""
from dataclasses import dataclass
import json


@dataclass
class Cue:
    start: int
    end: int
    text: str


def timestamp(ms, separator="."):
    sec, frac = divmod(ms, 1000)
    mins, sec = divmod(sec, 60)
    hours, mins = divmod(mins, 60)
    return f"{hours:02}:{mins:02}:{sec:02}{separator}{frac:03}"


def render(cues, kind):
    rows = [cue for cue in cues if cue.text.strip()]
    if kind == "txt":
        return "\n".join(cue.text.strip() for cue in rows) + "\n"
    if kind == "json":
        return json.dumps([dict(start_ms=c.start, end_ms=c.end, text=c.text.strip())
                           for c in rows], ensure_ascii=False, indent=2) + "\n"
    if kind not in ("srt", "vtt"):
        raise ValueError("Unsupported format")
    vtt = kind == "vtt"
    sep = "." if vtt else ","
    blocks = ["WEBVTT"] if vtt else []
    for i, cue in enumerate(rows, 1):
        content = " ".join(cue.text.split())
        if vtt:
            content = content.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        timing = f"{timestamp(cue.start, sep)} --> {timestamp(cue.end, sep)}"
        blocks.append(("" if vtt else f"{i}\n") + timing + "\n" + content)
    return "\n\n".join(blocks) + "\n"


def phrases(segment):
    """Keep words together across short pauses and respect tokenizer spacing."""
    if not segment.words:
        yield segment.start, segment.end, segment.text
        return
    group = []
    for word in segment.words:
        if group and (word.start - group[-1].end >= 0.8 or
                      word.end - group[0].start > 7 or
                      sum(len(w.word) for w in group) + len(word.word) > 82 or
                      group[-1].word.endswith((".", "?", "!", "。", "؟", "！", "？"))):
            yield group[0].start, group[-1].end, "".join(w.word for w in group)
            group.clear()
        group.append(word)
    if group:
        yield group[0].start, group[-1].end, "".join(w.word for w in group)


def timed_cues(segments, offset, limit):
    # Hold one cue so words with out-of-range timestamps can be retained
    # without creating overlapping or zero-length subtitles.
    pending = None
    for segment in segments:
        for start, end, text in phrases(segment):
            if not text.strip():
                continue
            if pending and pending.end == limit:
                pending.text += " " + text.strip()
                continue
            last = offset
            if pending:
                yield pending
                last = pending.end
            begin = max(last, min(limit - 1, offset + round(start * 1000)))
            stop = min(limit, max(begin + 1, offset + round(end * 1000)))
            pending = Cue(begin, stop, text.strip()) if stop > begin else None
    if pending:
        yield pending
