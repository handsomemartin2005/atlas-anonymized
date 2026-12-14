"""Offline paired deployment scoring. Run with Python 3.10+."""
from collections import Counter
import json
from pathlib import Path
import random

HERE = Path(__file__).resolve().parent
MODES = {"1": "bundled_runtime", "2": "separate_runtime", "3": "cloud_api", "4": "configurable_backend"}


def ratio(a, b):
    return a / b if b else 0.0


def counts(row, method, allowed):
    ref = set(row["reference"]) & allowed
    pred = set(row[method]) & allowed
    return len(pred & ref), len(pred - ref), len(ref - pred)


def metrics(items):
    tp, fp, fn = map(sum, zip(*items))
    return dict(tp=tp, fp=fp, fn=fn, precision=ratio(tp, tp+fp),
                recall=ratio(tp, tp+fn), f1=ratio(2*tp, 2*tp+fp+fn))


def summarize(rows):
    modes = set(MODES)
    results = {}
    for method in ("rules", "refined"):
        per_label = {name: metrics(counts(r, method, {key}) for r in rows) for key, name in MODES.items()}
        supported = [m["f1"] for m in per_label.values() if m["tp"] + m["fn"]]
        results[method] = {**metrics(counts(r, method, modes) for r in rows),
                           "per_label": per_label, "macro_f1": sum(supported)/len(supported),
                           "exact_repos": sum(set(r["reference"]) == set(r[method]) for r in rows)}
    changes = Counter()
    for r in rows:
        before, after, ref = (set(r[k]) for k in ("rules", "refined", "reference"))
        changes.update(dict(add_correct=len((after-before) & ref), add_wrong=len((after-before)-ref),
                            remove_correct=len((before-after)-ref), remove_wrong=len((before-after) & ref)))
    results["edits"] = dict(changes)
    results["tokens"] = sum(r["usage"]["total_tokens"] for r in rows)
    return results


def bootstrap(rows):
    rng = random.Random(20261204)
    counts_by_repo = [(counts(r, "rules", set(MODES)), counts(r, "refined", set(MODES))) for r in rows]
    differences = []
    for _ in range(10000):
        sample = rng.choices(counts_by_repo, k=len(rows))
        before, after = zip(*sample)
        differences.append(metrics(after)["f1"] - metrics(before)["f1"])
    differences.sort()
    def quantile(p):
        index = (len(differences)-1)*p
        lo = int(index)
        return differences[lo] + (index-lo)*(differences[lo+1]-differences[lo])
    return [quantile(0.025), quantile(0.975)]


def main():
    rows = json.loads((HERE / "decisions.json").read_text(encoding="utf8"))
    assert len(rows) == len({r["key"] for r in rows}) == 46
    assert {r["model"] for r in rows} == {"gpt-6-sol"}
    assert Counter(r["group"] for r in rows) == {"pilot16": 16, "additional30": 30}
    assert sum(len(r["reference"]) for r in rows) == 105
    result = {group: summarize(subset) for group, subset in
              (("all46", rows), ("pilot16", [r for r in rows if r["group"] == "pilot16"]),
               ("additional30", [r for r in rows if r["group"] == "additional30"]))}
    result["all46"]["paired_bootstrap_micro_f1_difference_95"] = bootstrap(rows)
    (HERE / "metrics.json").write_text(json.dumps(result, indent=2), encoding="utf8")
    for group, v in result.items():
        print(group, {k: {m: v[k][m] for m in ("tp","fp","fn","f1","macro_f1","precision","recall","exact_repos")}
                      for k in ("rules", "refined")}, v["tokens"])
    full = result["all46"]
    for label in MODES.values():
        print(label, full["rules"]["per_label"][label], full["refined"]["per_label"][label])
    print("Edits and paired interval:", full["edits"], full["paired_bootstrap_micro_f1_difference_95"])


if __name__ == "__main__":
    main()
