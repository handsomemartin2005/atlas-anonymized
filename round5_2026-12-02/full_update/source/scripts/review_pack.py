"""Generate a new blind review pack, preserving any earlier reviewer entries."""
from pathlib import Path
import csv
from hashlib import sha256
from collections import defaultdict
from refresh_results import read,ROOT
import argparse

if __name__=="__main__":
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument("destination",type=Path)
    out=args.parse_args().destination
    out.mkdir(parents=True,exist_ok=True)
    rows={}
    def add(name,sha):
        rows[name.casefold(),sha]=dict(repository=name,commit=sha,pinned_tree=f"https://github.com/{name}/tree/{sha}")
    for r in read("benchmark_snapshots.csv"):
        if r["status"]=="resolved":add(r["repo"],r["snapshot_sha"])
    # Include the full depth audit and deterministic variation in observed strategy and language.
    for r in read("depth_audit_repositories.csv"):add(r["repo"],r["sha"])
    cohort={r["repo_id"]:r for r in read("implementation_by_repo.csv")}
    strata=defaultdict(list)
    for r in read("integration_strategy.csv"):
        base=cohort[r["repo_id"]]
        key=base["language"],min(int(r["supplier_rule_count"]),2)
        strata[key].append((base["full_name"],r["snapshot_sha"]))
    def order(t):return sha256(("ATLAS-R2-review|"+t[0].casefold()).encode()).hexdigest()
    for group in strata.values():
        for name,sha in sorted(group,key=order)[:6]:add(name,sha)
    blank=dict.fromkeys(("evidence_state","function_labels","mode_labels","provider_interfaces","serving_entity","purpose","default_evidence",
                         "path_and_lines","basis","confidence"),"")
    forms=[dict(case_id=order(k)[:14],**rows[k],**blank) for k in sorted(rows,key=order)]
    for filename in ("reviewer_A.csv","reviewer_B.csv","adjudication.csv"):
        with (out/filename).open("x",encoding="utf-8-sig",newline="") as f:
            fields=list(forms[0])+(["disagreement_fields","resolution_basis"] if filename=="adjudication.csv" else [])
            writer=csv.DictWriter(f,fieldnames=fields);writer.writeheader();writer.writerows(forms)
    print(len(forms),"distinct pinned cases")
