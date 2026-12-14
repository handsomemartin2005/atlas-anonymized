"""Hold the released deployment rule and 46 repositories fixed, varying its file inputs."""
import argparse
import csv
from pathlib import Path
import sqlite3
import sys
from collections import defaultdict

out = Path(__file__).resolve().parent
p = argparse.ArgumentParser()
p.add_argument("release",type=Path,nargs="?",default=out.parents[1]/"round10_submission_candidate")
p.add_argument("cache",type=Path,nargs="?",default=out.parents[1]/"revision_2026-12-01/full_update/collection/benchmark.sqlite3")
args = p.parse_args()
release = args.release.resolve()
sys.path[:0] = [str(release/"full_update/collection"),str(release/"released_static")]
import measure
from atlas import evidence, io, usage, rules
measure.evidence,measure.io,measure.rules,measure.usage = evidence,io,rules,usage
measure.KEYWORDS = evidence._keyword_regex()
def read(name):
    with (release/"full_update/source/Data"/(name+".csv")).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))
gold = {r["repo"]:set(r["load"].split("|")) for r in read("benchmark_reference") if r["is_llm"]=="1" and r["load"]}
current = {r["repo"]:r["load"] for r in read("benchmark_december_predictions")}
assert len(gold)==46
results = []
with sqlite3.connect(args.cache.resolve().as_uri()+"?mode=ro",uri=True) as db:
    for repo,rid,sha,body in db.execute("select ref,id,sha,content from targets where status='resolved' order by ref"):
        if repo not in gold:continue
        files = measure.sample_files(db,rid,sha)
        readme = [("README.md","readme",body)]
        for scope,inputs in (("README",readme),("implementation",files),("combined",readme+files)):
            labels,_ = measure.analyze(str(rid),sha,inputs)
            pred={measure.MODE_MAP[m] for m in labels["load"].split("|") if m}
            if scope=="combined": assert pred=={m for m in current[repo].split("|") if m}
            results.append(dict(repo=repo,sha=sha,scope=scope,reference="|".join(sorted(gold[repo])),prediction="|".join(sorted(pred))))
def save(name,rows):
    with (out/(name+".csv")).open("w",newline="",encoding="utf8") as f:
        w=csv.DictWriter(f,fieldnames=rows[0])
        w.writeheader()
        w.writerows(rows)
save("evidence_scope_predictions",results)
stats=[]
for scope in ("README","implementation","combined"):
    selected=[r for r in results if r["scope"]==scope]
    assert len(selected)==46
    for name,id_ in (("bundling","1"),("runtime_loading","2"),("api_access","3"),("backend_configuration","4"),("micro",None)):
        tp=fp=fn=0
        for r in selected:
            a=set(filter(None,r["reference"].split("|")))
            b=set(filter(None,r["prediction"].split("|")))
            if id_:a &= {id_}; b &= {id_}
            tp+=len(a&b); fp+=len(b-a);fn+=len(a-b)
        precision, recall = tp/(tp+fp) if tp+fp else 0,tp/(tp+fn) if tp+fn else 0
        stats.append(dict(scope=scope,indicator=name,n=46,tp=tp,fp=fp,fn=fn,precision=precision,recall=recall,f1=2*tp/(2*tp+fp+fn)))
save("evidence_scope_scores",stats)
print([(r["scope"],r["tp"],r["fp"],r["fn"],round(r["f1"],4)) for r in stats if r["indicator"]=="micro"])
