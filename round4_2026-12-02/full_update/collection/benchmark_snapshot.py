"""Refresh the 200 fixed benchmark identities, preserving inaccessible observations."""
import json
import sqlite3
from history import collect, rows, output, DATA, FRESH, HERE


def resolve(batch):
    queries=[]
    for name in batch:
        owner,repo=name.split("/",1)
        queries.append("repository(owner:"+json.dumps(owner)+",name:"+json.dumps(repo)+"){id databaseId visibility nameWithOwner defaultBranchRef{target{oid}}}")
    res=collect.query(queries)
    errors={e["path"][0]:e.get("type") for e in res.get("errors",[]) if e.get("path")}
    result=[]
    for i,ref in enumerate(batch):
        alias=f"r{i}"
        n=res["data"].get(alias)
        if alias in errors and errors[alias]!="NOT_FOUND":
            raise ValueError(errors[alias])
        sha=(((n or {}).get("defaultBranchRef") or {}).get("target") or {}).get("oid","")
        if not sha or n["visibility"]!="PUBLIC":
            result.append((ref,None,"","","","unavailable","",b""))
            continue
        name=n["nameWithOwner"]
        with collect.session().get("https://api.github.com/repos/"+name+"/readme",params={"ref":sha},
                headers={"Accept":"application/vnd.github.raw+json"},stream=True,timeout=40) as resp:
            if resp.status_code==404:
                state,data="absent",b""
            else:
                resp.raise_for_status()
                state,data="fetched",resp.raw.read(500000,decode_content=True)
        result.append((ref,n["databaseId"],n["id"],name,sha,"resolved",state,data))
    return result


def save(db,result):
    db.executemany("insert or replace into targets values(?,?,?,?,?,?,?,?)",result)


def main():
    collect.DB=HERE/"benchmark.sqlite3"
    db=collect.connect()
    db.execute("create table if not exists targets(ref text primary key,id integer,node text,name text,sha text,status text, readme_state text,content blob)")
    db.execute("attach database ? as impl",(str(FRESH/"implementation_snapshot.sqlite3"),))
    db.execute("attach database ? as rd",(str(FRESH/"readme_snapshot.sqlite3"),))
    labels=rows(DATA/"benchmark_reference.csv")
    dec={r["full_name"].casefold():r for r in rows(DATA/"repository_screening.csv")}
    with db:
        for r in labels:
            ref=r["repo"]
            if ref in dec:
                m=dec[ref]
                got=db.execute("select status,content from rd.readmes where repo_id=? and commit_sha=?",(m["repo_id"],m["snapshot_sha"])).fetchone()
                assert got
                save(db,[(ref,int(m["repo_id"]),m["node_id"],m["resolved_name"],m["snapshot_sha"],"resolved",*got)])
    done={r[0] for r in db.execute("select ref from targets")}
    collect.run_batches(db,collect.chunks([r["repo"] for r in labels if r["repo"] not in done],10),resolve,save,4)
    with db:
        db.execute("insert or ignore into main.repos select r.* from impl.repos r join targets t on r.id=t.id and r.sha=t.sha")
        db.execute("insert or ignore into main.files select f.* from impl.files f join targets t on f.id=t.id and f.sha=t.sha")
    pending=[dict(repo_id=str(i),node_id=node,snapshot_sha=sha,full_name=n) for i,node,sha,n in db.execute(
        "select t.id,t.node,t.sha,t.name from targets t left join main.repos r on r.id=t.id and r.sha=t.sha where t.status='resolved' and (r.id is null or r.status!='listed')")]
    collect.run_batches(db,collect.chunks(pending,20),collect.directories,collect.save_dirs,4)
    with db:
        db.execute("insert or ignore into main.blobs select b.* from impl.blobs b join (select distinct oid from main.files) f on f.oid=b.oid")
    collect.fetch(db)
    records=[dict(repo=ref,repo_id=rid or "",snapshot_sha=sha,status=state,readme_status=rds) for ref,rid,sha,state,rds in db.execute("select ref,id,sha,status,readme_state from targets order by ref")]
    assert len(records)==len(labels)==200
    output("benchmark_snapshots.csv",records)
    print("benchmark refreshed",len(records))


if __name__=="__main__":
    main()
