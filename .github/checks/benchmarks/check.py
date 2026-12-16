"""Check two paired benchmark runs against the proposed laptop point targets."""
import argparse
import json
from pathlib import Path


def load(path):
    results = {}
    for line in path.read_text("utf-8-sig").splitlines():
        row = json.loads(line)
        if "profile" in row:
            continue
        name = row["model"]
        if name in results:
            raise ValueError(f"Provide one observation per model, duplicate {name}")
        results[name] = row
    return results


def compare(clean, noise):
    if not clean or set(clean) != set(noise):
        raise ValueError("Both conditions must include the same set of models")
    for name, quiet in clean.items():
        noisy = noise[name]
        for key in ("seconds", "reference_words"):
            if quiet[key] != noisy[key]:
                raise ValueError(f"{name} does not have paired measurements")
        failed = []
        if quiet["wer_pct"] > 10:
            failed.append("clean WER")
        if noisy["wer_pct"] > 15:
            failed.append("noisy WER")
        if max(quiet["rtf"], noisy["rtf"]) > 0.60:
            failed.append("speed")
        if max(quiet["peak_mib"], noisy["peak_mib"]) > 1536:
            failed.append("memory")
        if not all(r["valid_cue_times"] for r in (quiet, noisy)):
            failed.append("cue structure")
        yield name, failed


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("clean", type=Path)
    parser.add_argument("noise", type=Path)
    args = parser.parse_args()
    print("Daily-use point targets only. Single samples do not establish release readiness.")
    for name, failures in compare(load(args.clean), load(args.noise)):
        print(name, "missed " + ", ".join(failures) if failures else "met all point targets")
