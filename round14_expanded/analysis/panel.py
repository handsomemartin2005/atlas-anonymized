"""Extend the 21-date supplier series, tracking the representative admission path of each addition."""
from common import *
cache_dir=TEMP/"atlas-r14-hist"
cache_dir.mkdir(exist_ok=True)
def cached(key, fn):
    p=cache_dir/(hashlib.sha256(key.encode()).hexdigest()+".json")
    if not p.exists(): p.write_text(json.dumps(fn()),encoding="utf8")
    return json.loads(p.read_text(encoding="utf8"))
def metadata(group):
    return cached("meta-v1"+",".join(r["sha"] for r in group),lambda:history.metadata([frame[r["repo_id"]] for r in group]))
def paths(group):
    return cached("path-v1"+json.dumps(group),lambda:history.past_paths(group))
def groups(seq,n):
    return [seq[i:i+n] for i in range(0,len(seq),n)]
def main():
    with ThreadPoolExecutor(4) as pool: meta=sum(pool.map(metadata,groups(added,4)),[])
    jobs=[];dates=[]; metadata_rows=[]
    for rid,sha,owner,status,country,lic,times in meta:
        w=represent[rid]; assert sha==w["sha"]
        metadata_rows.append(dict(repo_id=rid,snapshot_sha=sha,owner_type=owner,geo_status=status,country=country,root_license_paths=lic,github_license=frame[rid]["license"]))
        byday=json.loads(times)
        byday[history.STAMP]=["observed",sha,""]
        for day,(state,hsha,ts) in byday.items():
            dates.append(dict(repo_id=rid,date=day,sha=hsha,state=state))
        jobs.extend((rid,frame[rid]["node_id"],s,[w["path"]]) for s in sorted({t[1] for t in byday.values() if t[1]}))
    save("additional_metadata.csv",metadata_rows)
    with ThreadPoolExecutor(4) as pool: paths_at=sum(pool.map(paths,groups(jobs,35)),[])
    def labels(x):
        rid,sha,path,oid,size,state=x
        if not oid:return ("","")
        def calc():
            raw=raw_file(represent[rid]["repo"],sha,path,oid)
            kind="manifest" if Path(path).name in history.collect.DEPENDENCIES else "code"
            attr,_=measure.analyze(rid,sha,[(path,kind,raw)])
            return [attr["load"],attr["supplier"]]
        return cached("labels-v1"+oid+path,calc)
    distinct={ (x[3],x[2]):x for x in paths_at if x[3]}
    with ThreadPoolExecutor(10) as pool: scores=dict(zip(distinct,pool.map(labels,distinct.values())))
    bykey={(x[0],x[1]):x for x in paths_at}
    for row in dates:
        rid=row["repo_id"];x=bykey.get((rid,row["sha"]))
        row.update(path=represent[rid]["path"],blob=x[3] if x else "",file_state=x[5] if x else row["state"])
        row["load"],row["supplier"]=scores.get((row["blob"],row["path"]),("",""))
    assert len(dates)==133*21
    save("additional_history.csv",dates)
    orig=read(DATA/"historical_repo_observations.csv")
    joined=orig+dates
    def normalize(s):return set(filter(None,s.split("|")))
    series=[]
    for day in sorted({r["date"] for r in dates}):
        cohort=[r for r in joined if r["date"]==day]
        assert len(cohort)==1391 and len({r["repo_id"] for r in cohort})==1391
        suppliers=Counter(l for r in cohort for l in normalize(r["supplier"]))
        total=suppliers.total()
        series.append(dict(date=day,repositories=sum(bool(r["supplier"]) for r in cohort),pairs=total,hhi=sum((n/total)**2 for n in suppliers.values()) if total else "",counts=json.dumps(suppliers,sort_keys=True)))
    save("expanded_history_series.csv",series)
    for r in series:
        if r["date"] in {"2023-12-31","2026-12-01"}: print(r)
    both=defaultdict(dict)
    for r in joined:
        if r["date"] in {"2023-12-31","2026-12-01"}:both[r["repo_id"]][r["date"]]=normalize(r["supplier"])
    paired=[list(v[d] for d in sorted(v)) for v in both.values() if all(v.values())]
    gained=late=0
    for rid,v in both.items():
        diff=v["2026-12-01"]-v["2023-12-31"];gained+=len(diff)
        if frame[rid]["created_at"][:10]>"2023-12-31":late+=len(diff)
    hs=[]
    for i in (0,1):
        c=Counter(l for r in paired for l in r[i]);hs.append(sum((n/c.total())**2 for n in c.values()))
    print("common",len(paired),hs,"gained",gained,"later",late)
    (OUT/"expanded_history_summary.json").write_text(json.dumps(dict(common=len(paired),common_hhi=hs,gained=gained,later=late)))
if __name__=="__main__":main()

