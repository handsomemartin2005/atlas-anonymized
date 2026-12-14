"""Recompute language attrition, depth sensitivity, endpoint influence and AST coverage."""
from pathlib import Path
from collections import Counter, defaultdict
import argparse
import csv
import math

OUT = Path(__file__).resolve().parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("release", type=Path, nargs="?", default=OUT.parents[1]/"round10_submission_candidate")
parser.add_argument("--historical-workspace", type=Path, default=OUT.parents[1]/"revision_2026-12-01")
args = parser.parse_args()
DATA = args.release / "full_update/source/Data"

def read(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))

def rows(name):
    return read(DATA / (name + ".csv"))

def save(name, items):
    with (OUT/(name+".csv")).open("w",newline="",encoding="utf-8") as f:
        w = csv.DictWriter(f,fieldnames=items[0])
        w.writeheader()
        w.writerows(items)

langs = ("Python","Java","C++")
screen = rows("repository_screening")
impl = {r["repo_id"]:r for r in rows("implementation_by_repo")}
files = defaultdict(list)
for r in rows("implementation_files"):
    files[r["repo_id"]].append(r)
flow = []
for lang in langs:
    pool = [r for r in screen if r["query_language"] == lang]
    ids = [r["repo_id"] for r in pool if r["repo_id"] in impl]
    counts = Counter()
    for rid in ids:
        m = impl[rid]
        records = files[rid]
        counts["with_files"] += any(r["fetch_status"] in ("verified","pinned_prefix") for r in records)
        manifests = int(m["manifest_marker"])
        code = sorted((f for f in records if f["kind"]=="code"),key=lambda f:("/" in f["path"], f["path"]))
        for cap in (0,1,5,10):
            counts[f"manifest_plus_{cap}"] += int(bool(manifests or any(int(f["marker_count"]) for f in code[:cap])))
        counts["source_only_detector"] += int(m["code_marker"])
        counts["positive"] += int(m["any_marker"])
    assert counts["manifest_plus_10"] == counts["positive"]
    flow.append(dict(language=lang,eligible=len(pool),candidate=len(ids),**counts))
save("language_flow",flow)

old = args.historical_workspace
if (old/"results/repository_sample_flow.csv").is_file():
    release = {r["repo"].lower():r["language"] for r in read(old/"results/repository_sample_flow.csv") if r["released"]=="1"}
    overlap = read(old/"github_refresh_2026-12-01/previous_1036_overlap.csv")
    ids = {r["repo_id"] for r in screen}
    result = []
    for lang in langs:
        subset = [r for r in overlap if release[r["old_repository"].lower()] == lang]
        current = [r["current_repo_id"] for r in subset]
        result.append(dict(old_language=lang,old_release=len(subset),eligible=sum(i in ids for i in current),
                           candidates=sum(i in impl for i in current),with_files=sum(bool(files[i]) for i in current if i in impl),
                           marker_positive=sum(impl[i]["any_marker"]=="1" for i in current if i in impl)))
    save("previous_release_overlap",result)

endpoints = rows("round8_endpoint_repositories")
influence = []
for side in ("before","after"):
    groups = [set(r[side+"_labels"].split("|")) for r in endpoints if r[side+"_labels"]]
    counts = Counter(x for terms in groups for x in terms)
    def hhi(c): return sum(n*n for n in c.values())/sum(c.values())**2
    loo = [hhi(counts - Counter(g)) for g in groups]
    influence.append(dict(endpoint=side,repositories=len(groups),pairs=counts.total(),hhi=hhi(counts),
                          leave_one_out_min=min(loo),leave_one_out_max=max(loo)))
save("hhi_influence",influence)
asts = rows("context_files")
calls = rows("context_calls")
parsed = [f for f in asts if f["status"]=="parsed"]
out = []
for name, group in (("sampled_python",asts),("parsed",parsed),("recognized_generation",[r for r in calls if r["operation"]=="generation"])):
    out.append(dict(stage=name,repositories=len({r["repo_id"] for r in group}),files=len({(r["repo_id"],r["path"]) for r in group}),
                    sites=len(group) if name=="recognized_generation" else ""))
save("ast_coverage",out)

if (OUT/"depth_extension_repositories.csv").exists():
    audit = rows("depth_audit_repositories")+read(OUT/"depth_extension_repositories.csv")
    assert len(audit)==len({r["repo_id"] for r in audit})
    scope = []
    for stage in ("excluded","no_file","no_marker","positive"):
        for lang in langs:
            group = [r for r in audit if (r["stratum"],r["language"])==(stage,lang)]
            obs = [r for r in group if r["tree"]!="unavailable" and r["extra_read"]==r["extra_selected"]]
            scope.append(dict(stratum=stage,language=lang,selected=len(group),observed=len(obs),
                              new_path_positive=sum(int(r["extra_marker"]) for r in obs),
                              truncated=sum(r["tree"]=="truncated" for r in obs),files=sum(int(r["extra_read"]) for r in obs)))
    save("depth_yield",scope)
print("Language",flow,"HHI",influence,"AST",out)
