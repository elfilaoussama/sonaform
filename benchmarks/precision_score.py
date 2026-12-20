"""Score frozen outputs only. No model, network, or routing decisions need references."""
import json
import os
from pathlib import Path
import re
import sys
import unicodedata as ud

import numpy as np

ROOT = Path(os.environ["BENCH"])
LANGS = ("en", "ar", "fr")


def words(text, lang):
    text = ud.normalize("NFKC", text).casefold().replace("’", "'")
    if lang == "ar":
        text = re.sub("[\u0640\u064b-\u0652\u0670]", "", text)
    cleaned = "".join(str(ud.decimal(c)) if c.isdecimal() else c if
                      ud.category(c)[0] in "LMN" or c == "'" else " " for c in text)
    return re.sub(r"(?<!\w)'|'(?!\w)", " ", cleaned).split()


def distance(a, b):
    prev = list(range(len(b)+1))
    for i, x in enumerate(a, 1):
        row = [i]
        for j, y in enumerate(b, 1):
            row.append(min(prev[j]+1, row[-1]+1, prev[j-1]+(x != y)))
        prev = row
    return prev[-1]


def read(name):
    rows = [json.loads(line) for line in (ROOT/(name+".jsonl")).read_text().splitlines()]
    expected = 6 if name.startswith("second-") else 18
    assert len(rows) == len(set(row["id"] for row in rows)) == expected
    return {row["id"]: row for row in rows}


def score(rows):
    results = {}
    for key, row in rows.items():
        meta = json.loads((ROOT/"clips"/(key+".json")).read_text())
        assert row["sha256"] == meta["sha256"] and row["seconds"] == meta["seconds"]
        ref, hyp = (words(s, key[:2]) for s in (meta["text"], row["text"]))
        a, b = "".join(ref), "".join(hyp)
        results[key] = (len(ref), distance(ref, hyp), len(a), distance(a, b))
    return results


def summarize(name, rows, first, baseline, routed):
    second = name.startswith("second-")
    mixed = second or name.startswith("replay-")
    if second:
        assert set(rows) == routed
    if mixed:
        chosen = {k: rows[k] for k in routed}
        prediction = {**first, **chosen}
    else:
        prediction = rows
        chosen = rows
    assert set(prediction) == set(first)
    counts = score(prediction)
    peak = max(r["peak"] for r in rows.values())
    setup = next(iter(rows.values()))["setup"]
    if mixed:
        peak = max(peak, max(r["peak"] for r in first.values()))
        setup += next(iter(first.values()))["setup"]
    result = {}
    for lang in (*LANGS, "all"):
        ids = sorted(k for k in first if lang == "all" or k.startswith(lang))
        times = sum(chosen[k]["elapsed"] for k in ids if k in chosen)
        if mixed:
            times += sum(first[k]["elapsed"] for k in ids)
        seconds = sum(first[k]["seconds"] for k in ids)
        data = np.array([(*counts[k], baseline[k][1]) for k in ids])
        n, edits, chars, char_edits, base = map(int, data.sum(axis=0))
        rng = np.random.default_rng(507)
        blocks = [np.flatnonzero([k.startswith(l) for k in ids]) for l in LANGS]
        sample = np.concatenate([rng.choice(g, (10000, len(g)), replace=True)
                                 for g in blocks if len(g)], axis=1)
        draws = data[sample].sum(axis=1)
        delta = (draws[:,1]-draws[:,4])*100/draws[:,0]
        ci = np.percentile(delta, [2.5, 97.5]).round(2).tolist()
        result[lang] = dict(words=n, errors=edits, wer=round(100*edits/n,2),
                            cer=round(100*char_edits/chars,2), delta_ci=ci,
                            relative_gain=round(100*(base-edits)/base,2) if base else None,
                            seconds=round(seconds,3), elapsed=round(times,3),
                            rtf=round(times/seconds,3), peak_mib=round(peak),
                            setup_s=round(setup,2))
        print(name, lang, edits, n, result[lang]["wer"], result[lang]["cer"],
              ci, result[lang]["rtf"], round(peak), round(setup,2))
    return result


def main(names):
    first = read("nano")
    baseline = score(first)
    routed = {k for lang in LANGS for k in sorted(
        [k for k in first if k.startswith(lang)], key=lambda k: -first[k]["loss"])[:2]}
    print("Routed", sorted(routed))
    results = {}
    for name in names:
        if name == "qwen-clean":
            # Post-hoc sensitivity only. Preserve original output for primary scoring.
            rows = read("qwen")
            for row in rows.values():
                row["text"] = re.sub(r"^language [A-Za-z]+<asr_text>", "", row["text"])
        else:
            rows = read(name.removeprefix("replay-"))
        results[name] = summarize(name, rows, first, baseline, routed)
    (ROOT/"results.json").write_text(json.dumps(results, indent=2))


if __name__ == "__main__":
    main(sys.argv[1:])
