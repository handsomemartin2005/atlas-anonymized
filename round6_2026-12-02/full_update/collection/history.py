"""Observe pinned ancestors, root licensing metadata and public owner-country mentions."""
import csv
import json
from pathlib import Path
import re
import sqlite3
import sys
import unicodedata

import pycountry

HERE=Path(__file__).resolve().parent
FRESH=HERE.parents[1]/"github_refresh_2026-12-01"
DATA=HERE.parent/"source/Data"
sys.path.insert(0,str(FRESH))
import collect_implementation as collect

DATES=tuple(f"{year}-{md}" for year in range(2022,2026) for md in ("03-31","06-30","09-30","12-31"))+(
    "2026-03-31","2026-05-31","2026-06-30","2026-09-30")
STAMP="2026-12-01"


def rows(path):
    with path.open(encoding="utf-8-sig",newline="") as src:
        return list(csv.DictReader(src))


def output(name, records):
    with (DATA/name).open("w",encoding="utf-8",newline="") as dest:
        w=csv.DictWriter(dest,fieldnames=list(records[0]))
        w.writeheader()
        w.writerows(records)


def clean(s):
    return unicodedata.normalize("NFKC",s).strip(" .").casefold()


NAMES={clean(v):c.alpha_2 for c in pycountry.countries for v in
       (c.name,getattr(c,"common_name",c.name),getattr(c,"official_name",c.name),c.alpha_3)}
NAMES.update({"usa":"US","u.s.a":"US","u.s":"US","us":"US","united states of america":"US",
              "uk":"GB","u.k":"GB","england":"GB","scotland":"GB","south korea":"KR","russia":"RU",
              "台湾":"TW","taiwan":"TW","中国":"CN","日本":"JP","deutschland":"DE"})


def location(value):
    if not value or not value.strip():
        return "blank",""
    parts=[clean(v) for v in re.split(r"[,;|/]",value)]
    found={NAMES[v] for v in parts if v in NAMES}
    return ("country",found.pop()) if len(found)==1 else ("unresolved","")


def metadata(batch):
    parts=[]
    for r in batch:
        history=" ".join(f't{i}:history(first:1,until:"{day}T23:59:59Z"){{nodes{{oid committedDate}}}}'
                         for i,day in enumerate(DATES) if r["created_at"][:10]<=day)
        parts.append('node(id:'+json.dumps(r["node_id"])+'){...on Repository{databaseId visibility owner{__typename ...on User{location} ...on Organization{location}} object(oid:'+json.dumps(r["snapshot_sha"])+'){...on Commit{oid tree{entries{name mode}} '+history+'}}}}')
    doc=collect.query(parts)
    if doc.get("errors"):
        raise ValueError("incomplete repository history response")
    result=[]
    for i,r in enumerate(batch):
        node=doc["data"][f"r{i}"]
        assert node["visibility"]=="PUBLIC" and str(node["databaseId"])==r["repo_id"]
        commit=node["object"]
        assert commit["oid"]==r["snapshot_sha"]
        owner=node["owner"]
        status,country=location(owner.get("location"))
        rootnames=[e["name"] for e in commit["tree"]["entries"] if e["mode"] in (33188,33261)
                   and re.fullmatch(r"(?:licen[cs]e|copying)(?:[._-].+)?",e["name"],re.I)]
        dates={}
        for j,day in enumerate(DATES):
            if r["created_at"][:10]>day:
                dates[day]=["not_yet_created","",""]
            else:
                nodes=commit[f"t{j}"]["nodes"]
                if nodes:
                    assert nodes[0]["committedDate"][:10]<=day
                    dates[day]=["observed",nodes[0]["oid"],nodes[0]["committedDate"]]
                else:
                    dates[day]=["no_reachable_commit","",""]
        result.append((r["repo_id"],r["snapshot_sha"],owner["__typename"],status,country,
                       "|".join(sorted(rootnames)),json.dumps(dates)))
    return result


def store_meta(db,values):
    db.executemany("insert or replace into meta values(?,?,?,?,?,?,?)",values)


def past_paths(batch):
    parts=[]
    for rid,node,sha,paths in batch:
        objects=" ".join("p"+str(i)+":object(expression:"+json.dumps(sha+":"+path)+"){__typename ...on Blob{oid byteSize}}"
                         for i,path in enumerate(paths))
        parts.append("node(id:"+json.dumps(node)+"){...on Repository{databaseId "+objects+"}}")
    doc=collect.query(parts)
    if doc.get("errors"):
        raise ValueError("incomplete historical file response")
    out=[]
    for i,(rid,_,sha,paths) in enumerate(batch):
        node=doc["data"][f"r{i}"]
        assert str(node["databaseId"])==rid
        for j,path in enumerate(paths):
            obj=node["p"+str(j)] or {}
            isfile=obj.get("__typename")=="Blob"
            out.append((rid,sha,path,obj["oid"] if isfile else "",obj.get("byteSize",0), "blob" if isfile else "absent_or_nonfile"))
    return out


def save_paths(db,values):
    db.executemany("insert or replace into paths values(?,?,?,?,?,?)",values)


def main():
    manifest={r["repo_id"]:r for r in rows(DATA/"repository_screening.csv")}
    cohort={r["repo_id"] for r in rows(DATA/"implementation_by_repo.csv") if r["any_marker"]=="1"}
    db=sqlite3.connect(HERE/"history.sqlite3",timeout=60)
    db.execute("pragma journal_mode=WAL")
    db.executescript("""CREATE TABLE IF NOT EXISTS meta(id text primary key,dec_sha text,owner_type text,geo_status text,country text,license_paths text, dates text);
        CREATE TABLE IF NOT EXISTS paths(id text,sha text,path text,oid text,size integer,status text,primary key(id,sha,path));
        CREATE TABLE IF NOT EXISTS blobs(oid text primary key,status text,data blob,prefix_sha256 text,observed text);""")
    seen={i for i,times in db.execute("select id,dates from meta") if set(json.loads(times))==set(DATES)}
    pending=[manifest[rid] for rid in sorted(cohort-seen,key=int)]
    collect.run_batches(db,collect.chunks(pending,6),metadata,store_meta,5)
    details=[]; dates=[]; jobs=[]
    paths={}
    for m in rows(DATA/"implementation_markers.csv"):
        paths.setdefault(m["repo_id"],set()).add(m["path"])
    listed={(rid,sha) for rid,sha in db.execute("select distinct id,sha from paths")}
    for rid,sha,typ,status,country,lic,dates_json in db.execute("select * from meta order by cast(id as integer)"):
        assert rid in cohort and sha==manifest[rid]["snapshot_sha"]
        details.append(dict(repo_id=rid,snapshot_sha=sha,owner_type=typ,geo_status=status,country=country,
                       root_license_paths=lic,github_license=manifest[rid]["license"]))
        unique=set()
        for day,(hist_state,oldsha,ts) in json.loads(dates_json).items():
            dates.append(dict(repo_id=rid,date=day,state=hist_state,sha=oldsha,committed_at=ts))
            if oldsha and (rid,oldsha) not in listed:
                unique.add(oldsha)
        jobs.extend((rid,manifest[rid]["node_id"],s,sorted(paths[rid])) for s in sorted(unique))
    output("cohort_metadata.csv",details)
    output("historical_commits.csv",dates)
    collect.run_batches(db,collect.chunks(jobs,30),past_paths,save_paths,5)
    db.execute("attach database ? as dec",(str(FRESH/"implementation_snapshot.sqlite3"),))
    with db:
        db.execute("""insert or ignore into main.blobs select b.* from dec.blobs b join
          (select distinct oid from main.paths where status='blob') p on p.oid=b.oid""")
    needed=db.execute("""select p.oid,p.id,p.sha,p.path,p.size from paths p left join main.blobs b using(oid)
       where p.status='blob' and (b.oid is null or b.status='unresolved') group by p.oid""")
    batches=[];batch=[];size=0
    for oid,rid,sha,path,n in needed:
        if batch and (len(batch)>=55 or size+min(n,400000)>800000):
            batches.append(batch);batch=[];size=0
        batch.append((oid,manifest[rid]["resolved_name"],sha,path,n));size+=min(n,400000)
    if batch:batches.append(batch)
    collect.run_batches(db,batches,collect.blob_group,collect.save_blobs,5)
    print("history collection complete",db.execute("select status,count(*) from main.blobs group by status").fetchall())


if __name__=="__main__":
    main()
