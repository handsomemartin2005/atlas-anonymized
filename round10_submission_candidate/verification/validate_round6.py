"""Validate multi-label results and every support series from the archived row-level evidence."""
from collections import Counter,defaultdict
from fractions import Fraction
from pathlib import Path
import csv,json

root=Path(__file__).resolve().parents[1]
def read(name):
    with (root/"full_update/source/Data"/(name+".csv")).open(encoding="utf-8-sig",newline="") as f:
        return list(csv.DictReader(f))

def validate():
    reps=read("repository_backend_architecture");features=read("repository_feature_evidence");sites=read("call_chain_evidence")
    assert len({r["repo_id"] for r in reps})==len(reps)==28
    loc=lambda r:(r["repo_id"],r["path"],r["call_line"],r["method"])
    assert len(sites)==len({loc(r) for r in sites})==54
    assert {loc(r) for r in sites}=={loc(r) for r in read("context_calls")}
    for r in reps:
        ff=[f for f in features if f["repo_id"]==r["repo_id"]]
        for tag in ("P1","P2","P3","P4","Hybrid"):
            assert int(r[tag])==any(tag in f["codes"].split("|") for f in ff)
        assert all(("Hybrid" in f["codes"].split("|"))=={"P2","P3"}.issubset(f["codes"].split("|")) for f in ff)
        assert sum(int(f["seed_calls"]) for f in ff)==int(r["seed_calls"])
    assert all(r["blob"] and r["source_lines"] and r["source_link"] for r in sites)
    samples=defaultdict(set)
    for r in read("round6_hhi_members"):samples[r["population"]].add(r["repo_id"])
    hist=defaultdict(dict)
    for r in read("historical_repo_observations"): hist[r["date"]][r["repo_id"]]=r
    timeline=read("round6_hhi_support")
    for r in timeline:
        ids=samples[r["population"]];records=[hist[r["date"]][i] for i in ids]
        matches=[set(x["supplier"].split("|")) for x in records if x["supplier"]]
        weights=Counter(v for s in matches for v in s)
        assert len(ids)==int(r["members"]) and sum(x["state"]=="observed" for x in records)==int(r["reachable"])
        assert (len(matches),len(weights),weights.total())==(int(r["positive"]),int(r["suppliers"]),int(r["associations"]))
        h=sum(Fraction(n,weights.total())**2 for n in weights.values())
        assert abs(float(h)-float(r["hhi"]))<1e-12
    qr=[k for k in sorted(hist) if k>="2023-03-31" and k!="2026-05-31"]
    for name,dates in [("every 2023-26 quarter",qr),("year-end endpoints",["2023-12-31","2026-12-01"])]:
        for prefix,test in [("reachable",lambda r:r["state"]=="observed"),("supplier-positive",lambda r:bool(r["supplier"]))]:
            assert samples[prefix+" at "+name]==set.intersection(*[{k for k,r in hist[d].items() if test(r)} for d in dates])
    return dict(repositories=len(reps),feature_scopes=len(features),calls=len(sites),
                architecture={k:sum(int(r[k]) for r in reps) for k in ("P1","P2","P3","Hybrid","P4")},
                call_grades=dict(Counter(r["provider_evidence_grade"] for r in sites)),historical_dates=len(hist),long_window_quarters=len(qr),
                series_rows=len(timeline))
if __name__=="__main__":
    print(json.dumps(validate(),indent=2))

