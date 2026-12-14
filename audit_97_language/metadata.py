from inventory import *
from datetime import datetime, timezone
records=ledger()
previous={r["old_repository"].lower():r for r in rows(ROOT/"revision_2026-12-01/github_refresh_2026-12-01/previous_1036_overlap.csv")}
wrong=[(r["id"],r["old_repo"],r["repo"],previous[r["old_repo"].lower()]["current_repo_id"]) for r in records if r["stage"]!="outside_search" and previous[r["old_repo"].lower()]["current_repo_id"]!=r["id"]]
print("Corrected matches",wrong)
def probe(row):
    p=subprocess.run(["gh","api",f"repositories/{row['id']}"],capture_output=True)
    record=dict(id=row["id"],old_repo=row["old_repo"],observation_utc=datetime.now(timezone.utc).isoformat(),state="",name="",lang="",stars="",pushed="",archived="",fork="",visibility="",explanation="")
    if p.returncode:
        record.update(state="metadata_unavailable",explanation="No retrievable public repository by stored ID. Cause at cutoff unresolved.")
        return record
    r=json.loads(p.stdout); assert str(r["id"])==row["id"]
    reasons=[]
    if r["language"] not in {"Java","C++","Python"}:reasons.append("current primary language outside search")
    if r["stargazers_count"]<1000:reasons.append("current stars below 1000")
    if r["pushed_at"][:10]<"2023-12-01":reasons.append("last push before window")
    if r["pushed_at"][:10]>"2026-12-01":reasons.append("current push after historical cutoff; cannot establish cutoff status")
    if r["fork"]:reasons.append("fork")
    record.update(state="present_today",name=r["full_name"],lang=r["language"],stars=r["stargazers_count"],pushed=r["pushed_at"],archived=r["archived"],fork=r["fork"],visibility=r["visibility"],
                explanation="; ".join(reasons) or "currently passes recorded filters; historical cause unresolved")
    return record
with ThreadPoolExecutor(5) as ex: resolved=list(ex.map(probe,[r for r in records if r["stage"]=="outside_search"]))
save(OUT/"outside_search.csv",resolved)
print([(r["old_repo"],r["name"],r["lang"],r["stars"],r["pushed"],r["explanation"]) for r in resolved])

