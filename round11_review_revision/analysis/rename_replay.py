"""Follow each confirmed relocation at all observed cutoffs until the old path returns."""
from pathlib import Path
from collections import Counter, defaultdict
import csv
import hashlib
import json
import subprocess
import sys
from urllib.parse import quote
import requests

OUT = Path(__file__).resolve().parent
release = Path(sys.argv[1]).resolve() if len(sys.argv)>1 else OUT.parents[1]/"round10_submission_candidate"
data = release/"full_update/source/Data"
sys.path[:0] = [str(release/"full_update/source/scripts"),str(release/"full_update/collection"),str(release/"released_static")]
import measure
from atlas import evidence, io, rules, usage
from implementation_markers import specific
measure.evidence,measure.io,measure.rules,measure.usage = evidence,io,rules,usage
measure.KEYWORDS = evidence._keyword_regex()

def read(name):
    with (data/(name+".csv")).open(encoding="utf-8-sig",newline="") as f:
        return list(csv.DictReader(f))

def save(name, values):
    with (OUT/(name+".csv")).open("w",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=values[0])
        w.writeheader()
        w.writerows(values)

def terms(s):
    return set(s.split("|")) if s else set()

def fingerprint(body):
    return hashlib.sha1(b"blob "+str(len(body)).encode()+b"\0"+body).hexdigest()

paths = [r for r in read("fixed_path_audit") if r["new_path"]]
history = read("historical_repo_observations")
bykey = {(r["repo_id"],r["date"]):r for r in history}
dates = sorted({r["date"] for r in history})
trace = []
overlay = {}
cache = OUT/"rename_blobs"
cache.mkdir(exist_ok=True)
frozen = {(r["repo_id"],r["date"]):r for r in csv.DictReader((OUT/"rename_observations.csv").open(encoding="utf-8"))} if (OUT/"rename_observations.csv").is_file() else {}
for row in paths:
    rid, dest = row["repo_id"], row["new_path"]
    for date in [d for d in dates if row["after"]<=d<row["first_later_present"]]:
        fixed = bykey[rid,date]
        sha = fixed["sha"]
        baseline = frozen.get((rid,date))
        oid = baseline["dest_blob"] if baseline else row["new_blob"] if date==row["after"] else None
        if oid and (cache/oid).is_file():
            body = (cache/oid).read_bytes()
        else:
            if not oid:
                u = f"https://api.github.com/repos/{row['repo']}/contents/{quote(dest)}"
                answer = requests.get(u,params={"ref":sha},timeout=22)
                if answer.status_code in (403,429):
                    api_path = f"repos/{row['repo']}/contents/{quote(dest)}?ref={sha}"
                    oid = json.loads(subprocess.check_output(["gh","api",api_path]))["sha"]
                else:
                    answer.raise_for_status()
                    oid = answer.json()["sha"]
            answer = requests.get(f"https://raw.githubusercontent.com/{row['repo']}/{sha}/{quote(dest)}",timeout=22)
            answer.raise_for_status()
            body = answer.content
            assert fingerprint(body)==oid
            (cache/oid).write_bytes(body)
        assert fingerprint(body)==oid
        status, hits = specific(Path(dest).name,"manifest",body.decode("utf8","ignore"))
        assert status == "screened"
        packages = {p for p,l in hits}
        if date==row["after"]: assert packages == terms(row["new_components"])
        labels,_ = measure.analyze(rid,sha,[(dest,"manifest",body)])
        overlay[rid,date] = (packages,terms(labels["load"]),terms(labels["supplier"]))
        trace.append(dict(repo_id=rid,repository=row["repo"],date=date,commit=sha,old_path=row["path"],destination=dest,dest_blob=oid,
                          dest_packages="|".join(sorted(packages)),dest_modes=labels["load"],dest_suppliers=labels["supplier"],
                          fixed_marker=fixed["marker"],fixed_load=fixed["load"],fixed_supplier=fixed["supplier"]))
save("rename_observations",trace)
series = []
first = [dict(),dict()]
for date in dates:
    groups = [r for r in history if r["date"]==date]
    for aware in (0,1):
        suppliers = Counter()
        modes = Counter()
        markers = 0
        for r in groups:
            rid = r["repo_id"]
            extra = overlay.get((rid,date),(set(),set(),set())) if aware else (set(),set(),set())
            markers += int(bool(terms(r["components"]) | extra[0]))
            active = terms(r["load"]) | extra[1]
            modes.update(active)
            suppliers.update(terms(r["supplier"]) | extra[2])
            for m in active: first[aware].setdefault((rid,m),date)
        n = suppliers.total()
        series.append(dict(date=date,rename_aware=aware,marker_repositories=markers,
                           supplier_pairs=n,hhi=sum(x*x for x in suppliers.values())/n**2,
                           **{m:modes[m] for m in ("cloud_api","bundled_model_runtime","separate_model_runtime","configurable_backend")}))
save("rename_series",series)
original={r["date"]:r for r in read("rq4_timepoints")}
for r in series[::2]:
    prior=original[r["date"]]
    assert r["marker_repositories"]==int(prior["marker_repos"]) and r["supplier_pairs"]==int(prior["supplier_pairs"])
    assert abs(r["hhi"]-float(prior["hhi"])) < 1e-6
for a,b in zip(series[::2],series[1::2]):
    diff = {k:(a[k],b[k]) for k in a if k not in ("date","rename_aware") and a[k]!=b[k]}
    if diff:print(a["date"],diff)
print("Changed first-observed mode dates or new pairs",sum(first[0].get(k)!=v for k,v in first[1].items()))
print("Destination observations",len(trace))
