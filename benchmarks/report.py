"""Build one aggregate table from the frozen, aggregate-only study files."""
import csv
from pathlib import Path

HERE = Path(__file__).resolve().parent
COLUMNS = ("study","language","condition","configuration","words","edits",
           "wer_pct","cer_pct","audio_s","processing_s","rtf","peak_mib","timing")


def read(name):
    with (HERE/name).open(encoding="utf-8-sig", newline="") as f:
        yield from csv.DictReader(f)


def row(study, lang, condition, name, n, edits, cer, duration, seconds, peak, timing):
    n, edits, duration, seconds = int(n), int(edits), float(duration), float(seconds)
    if n <= 0 or edits < 0 or duration <= 0 or seconds <= 0 or int(peak) <= 0:
        raise ValueError((study, lang, name))
    return (study, lang, condition, name, n, edits, f"{100*edits/n:.2f}",
            f"{float(cer):.2f}" if cer else "", f"{duration:.3f}", f"{seconds:.3f}",
            f"{seconds/duration:.3f}", int(peak), timing)


def records():
    for v in read("validation.csv"):
        for system, prefix, edits, time, peak in (
            ("nano","nano","base_edits","nano_wall",1082),
            ("nano+full","review","candidate_edits","combined_wall",2465),
        ):
            yield row("validation",v["language"],v["subset"],system,v["words"],v[edits],
                      v[prefix+"_cer"],v["seconds"],v[time],peak,"inference")
    for v in read("precision-summary.csv"):
        name = v["configuration"]
        if name in ("nano-repeat","qwen-clean"):
            continue
        yield row("pilot",v["language"],"read", "nano+full" if name=="second-full" else name,
                  v["words"],v["edits"],v["cer_pct"],v["audio_s"],v["processing_s"],
                  v["worker_peak_mib"],"replay" if name.startswith("replay-") else "inference")
    for v in read("historical.csv"):
        yield row(v["study"],v["language"],v["condition"],v["configuration"],v["words"],
                  v["edits"],v["cer_pct"],v["audio_s"],v["processing_s"],v["peak_mib"],v["timing"])


if __name__ == "__main__":
    with (HERE/"results.csv").open("w",encoding="utf8",newline="") as out:
        writer = csv.writer(out,lineterminator="\n")
        writer.writerow(COLUMNS)
        writer.writerows(records())
