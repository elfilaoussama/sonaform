"""Aggregate frozen validation predictions without exporting any speech or transcripts."""
from collections import Counter, defaultdict
import csv
import hashlib
import json

import numpy as np

from precision_score import distance, words
from validation_run import LANGS, ROOT, history, inputs, route


def audit_tokens(lang, tokens):
    """Post-hoc screening flags only. These do not measure semantic mistakes."""
    negatives = {"en": {"no","not","never","nothing","without","neither","nor"},
                 "ar": {"لم","لن","لا","ليس","ليست","مش","بدون"},
                 "fr": {"pas","jamais","rien","aucun","aucune","sans","ni"}}
    return {"digits": [w for w in tokens if w.isdecimal()],
            "negation": [w for w in tokens if w in negatives[lang]
                         or (lang=="en" and w.endswith("n't"))]}


def cluster_interval(records, seed=507):
    totals = defaultdict(lambda: np.zeros(3,dtype=np.int64))
    for row in records:
        totals[row["cluster"]] += [row["n"],row["base"],row["candidate"]]
    values = np.stack(list(totals.values()))
    rng = np.random.default_rng(seed)
    stats = []
    for _ in range(100):
        draw = rng.integers(len(values),size=(100,len(values)))
        sums = values[draw].sum(axis=1)
        stats.extend(100*(sums[:,2]-sums[:,1])/sums[:,0])
    return np.percentile(stats,[2.5,97.5]).tolist()


def metrics(records, bootstrap=False):
    def total(key):
        return sum(r[key] for r in records)
    n = total("n")
    base, candidate = total("base"),total("candidate")
    seconds = total("seconds")
    return dict(clips=len(records), words=n, seconds=seconds,
                base_edits=base, candidate_edits=candidate,
                nano_wer=100*base/n, review_wer=100*candidate/n,
                nano_cer=100*total("base_char")/total("chars"),
                review_cer=100*total("candidate_char")/total("chars"),
                gain=100*(base-candidate)/base if base else None,
                improved=sum(r["candidate"]<r["base"] for r in records),
                worsened=sum(r["candidate"]>r["base"] for r in records),
                routed=total("routed"),reviewed_seconds=total("reviewed_seconds"),
                nano_wall=total("wall"),combined_wall=total("wall")+total("extra"),
                nano_cpu=total("cpu"),combined_cpu=total("cpu")+total("extra_cpu"),
                nano_rtf=total("wall")/seconds,
                combined_rtf=(total("wall")+total("extra"))/seconds,
                interruptions=total("stalls"),
                ci=cluster_interval(records) if bootstrap else None)


def evaluate(lang, first, second):
    file = ROOT/(lang+"-refs.json")
    assert hashlib.sha256(file.read_bytes()).hexdigest()==(ROOT/(lang+"-locked")).read_text()
    refs = json.loads(file.read_text())
    expected = {r["id"] for r in route(inputs(lang),first)}
    assert {k for k in second if k.startswith(lang)} == expected
    assert {k for k in first if k.startswith(lang)} == {r["id"] for r in refs}
    assert len(refs) == len({r["sha256"] for r in refs})
    records = []
    audit = Counter()
    for ref in refs:
        k = ref["id"]
        a,b = first[k],second.get(k,first[k])
        assert a["sha256"]==b["sha256"]==ref["sha256"]
        assert a["seconds"]==b["seconds"]==ref["seconds"]
        target,x,y = [words(row["text"],lang) for row in (ref,a,b)]
        chars = "".join(target)
        selected = k in expected
        if selected:
            t,p,q = [audit_tokens(lang,z) for z in (target,x,y)]
            for field in t:
                if p[field] == t[field] != q[field]:
                    audit[field+"_new_mismatch"] += 1
                if q[field] == t[field] != p[field]:
                    audit[field+"_corrected"] += 1
        records.append(dict(cluster=ref["cluster"],condition=ref["condition"],
                            labeled=bool(ref["accent"]),scene=ref["scene"],
                            n=len(target),chars=len(chars),base=distance(target,x),
                            candidate=distance(target,y),base_char=distance(chars,"".join(x)),
                            candidate_char=distance(chars,"".join(y)),
                            seconds=ref["seconds"],routed=selected,
                            reviewed_seconds=ref["seconds"] if selected else 0,
                            wall=a["elapsed"],extra=b["elapsed"] if selected else 0,
                            cpu=a["cpu"],extra_cpu=b["cpu"] if selected else 0,
                            stalls=sum(s["elapsed"]>max(60,5*s["cpu"]) for s in
                                       ([a,b] if selected else [a]))))
    original = [r for r in records if r["condition"]!="conversation"]
    result = dict(audit=dict(audit),all=metrics(records),cv=metrics(original,True),
                  contributors=len({r["cluster"] for r in original}),
                  labeled=metrics([r for r in original if r["labeled"]]))
    assert result["cv"]["words"]>=10000 and result["contributors"]>=30
    for name in ("read","noise","conversation"):
        result[name]=metrics([r for r in records if r["condition"]==name])
    assert result["conversation"]["words"]>=1000
    result["scenes"] = {s:metrics([r for r in records if r["scene"]==s])
                        for s in sorted({r["scene"] for r in records if r["scene"]})}
    return result


def main():
    first,second = history("nano"),history("review")
    result = {lang:evaluate(lang,first,second) for lang in LANGS}
    for name,rows in [("baseline",first),("reviewer",second)]:
        setups = {r["run"]:r["setup"] for r in rows.values()}
        result[name]=dict(runs=len(setups),setup_s=list(setups.values()),
                          peak_mib=max(r["peak"] for r in rows.values()),
                          errors=dict(Counter(r["error"] for r in rows.values() if r["error"])))
    (ROOT/"validation-results.json").write_text(json.dumps(result,indent=2))
    with (ROOT/"validation.csv").open("w",newline="",encoding="utf8") as f:
        writer = csv.writer(f,lineterminator="\n")
        writer.writerow(["language","subset",*result["en"]["all"].keys()])
        for lang in LANGS:
            for kind in ("all","cv","read","noise","conversation","labeled","scenes"):
                rows = result[lang]["scenes"] if kind == "scenes" else {kind:result[lang][kind]}
                for label,row in rows.items():
                    writer.writerow([lang,label,*[round(x,5) if isinstance(x,float) else x
                                                  for x in row.values()]])
    for lang in LANGS:
        print(lang,result[lang]["all"],result[lang]["cv"]["ci"])


if __name__=="__main__":
    main()
