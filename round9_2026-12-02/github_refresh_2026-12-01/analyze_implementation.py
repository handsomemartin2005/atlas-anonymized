"""Replay released static evidence and audit narrowly defined file markers, offline."""
import argparse
import csv
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import sys
import zlib

from implementation_markers import specific
from readme_boundaries import SHORT, write

ROOT=Path(__file__).resolve().parent
SCANNER_VERSION=sha256(Path(__file__).read_bytes()+(ROOT/"implementation_markers.py").read_bytes()).hexdigest()


def readonly(path):
    return sqlite3.connect("file:"+path.as_posix()+"?mode=ro",uri=True)


def file_rules(path,kind,data):
    text=data[:400_000].decode("utf-8","ignore")
    matches=[] if not text or evidence._excluded(text) else list(KEYWORDS.finditer(text))
    hits=sorted({m[0].lower() for m in matches})
    line=None
    components=[]
    if hits:
        line=io.first_match_line(text,matches[0].start())
        start,end,context=io.context_around_line(text,line)
        item=evidence.Evidence("",io.classify_source(path),path,hits,start,end,context)
        components=sorted(usage.resolve_components([item]))
    parse,markers=("readme",[]) if kind=="readme" else specific(path,kind,text)
    return dict(keyword_hits="|".join(hits),first_keyword_line=line or "",components="|".join(components),
                parse_status=parse,markers=markers)


def cached(db,oid,path,kind,data):
    # Only the basename/extension and type change how identical bytes are scored.
    filetype=path if kind=="manifest" else Path(path).suffix.lower()
    key=(SCANNER_VERSION+RULES_HASH,oid,kind,filetype)
    previous=db.execute("SELECT result FROM scores WHERE rules=? AND digest=? AND kind=? AND filetype=?",key).fetchone()
    if previous:
        return json.loads(previous[0])
    result=file_rules(path,kind,data)
    db.execute("INSERT INTO scores VALUES(?,?,?,?,?)",(*key,json.dumps(result,ensure_ascii=False)))
    return result


def main(stage):
    with (ROOT/"llm_candidate_manifest.csv").open(encoding="utf-8-sig",newline="") as inp:
        manifest={int(r["repo_id"]):r for r in csv.DictReader(inp)}
    db=sqlite3.connect(ROOT/"implementation_rule_cache.sqlite3",timeout=120)
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("CREATE TABLE IF NOT EXISTS scores(rules TEXT,digest TEXT,kind TEXT,filetype TEXT,result TEXT, PRIMARY KEY(rules,digest,kind,filetype))")
    snapshots=readonly(ROOT/"readme_snapshot.sqlite3")
    filedb=readonly(ROOT/"implementation_snapshot.sqlite3")
    filedb.execute("BEGIN")
    status={rid:(sha,state) for rid,sha,state in filedb.execute("SELECT id,sha,status FROM repos")}
    if stage=="export" and not all(rid in status and status[rid][0]==r["snapshot_sha"] for rid,r in manifest.items()):
        raise ValueError("Incomplete listing. Finish the directory stage before publication.")
    readmes={}
    if stage in ("readmes","export"):
        for rid,sha,source_path,data in snapshots.execute("SELECT repo_id,commit_sha,path_and_blob_oid,content FROM readmes ORDER BY repo_id"):
            if rid not in manifest:
                continue
            r=manifest[rid]
            assert r["snapshot_sha"]==sha and (sha256(data).hexdigest() if data else "")==r["readme_sha256"]
            readmes[rid]=cached(db,r["readme_sha256"],"README.md","readme",data)
            if len(readmes)%250==0:
                db.commit()
        db.commit()
        if stage=="readmes":
            print("README scores cached:",len(readmes))
            return
    repo_rows={}
    for rid,r in manifest.items():
        terms=set(filter(None,r["readme_keywords"].split("|")))
        group=("metadata_only" if not terms else "short_only" if terms<=SHORT else "other_readme")
        repo_rows[rid]=dict(repo_id=rid,full_name=r["full_name"],snapshot_sha=r["snapshot_sha"],
                            language=r["query_language"],screen_group=group,
                            readme_rule=int(bool(readmes.get(rid,{}).get("keyword_hits"))),
                            list_status=status.get(rid,("","pending"))[1],
                            manifest_files=0,code_files=0,manifest_read=0,code_read=0,
                            manifest_rule=0,code_rule=0,manifest_marker=0,code_marker=0,
                            manifest_parse_errors=0,code_parse_errors=0)
    indices,markers=[],[]
    selection=filedb.execute("""SELECT f.id,f.sha,f.path,f.kind,f.oid,f.size,b.status,b.data,b.prefix_sha256
        FROM files f LEFT JOIN blobs b ON f.oid=b.oid ORDER BY f.id,f.path""")
    for rid,sha,path,kind,oid,size,state,compressed,digest in selection:
        repo=repo_rows[rid]
        assert sha==repo["snapshot_sha"] and repo["list_status"]=="listed"
        repo[kind+"_files"]+=1
        score={"keyword_hits":"","first_keyword_line":"","components":"","parse_status":"unavailable","markers":[]}
        if state in ("verified","pinned_prefix"):
            data=zlib.decompress(compressed)
            if sha256(data).hexdigest()!=digest or len(data)!=min(size,400_000):
                raise ValueError(f"Invalid cached blob {oid}")
            score=cached(db,digest,path,kind,data)
            repo[kind+"_read"]+=1
            repo[kind+"_rule"] |= int(bool(score["keyword_hits"]))
            repo[kind+"_marker"] |= int(bool(score["markers"]))
            repo[kind+"_parse_errors"]+=int(score["parse_status"] in ("parsed_with_errors","manifest_parse_error"))
        elif stage=="export" and state is None:
            raise ValueError(f"Unattempted object {oid}. Finish the fetch stage.")
        if stage=="export":
            indices.append(dict(repo_id=rid,snapshot_sha=sha,path=path,kind=kind,blob_oid=oid,bytes_total=size,
                                fetch_status=state or "pending",prefix_sha256=digest or "",
                                **{k:v for k,v in score.items() if k!="markers"},marker_count=len(score["markers"])))
            markers.extend(dict(repo_id=rid,snapshot_sha=sha,path=path,kind=kind,blob_oid=oid,component=p,
                                locator=loc) for p,loc in score["markers"])
        if repo[kind+"_read"] and rid%191==0:
            db.commit()
    db.commit()
    if stage!="export":
        return
    for rid,repo in repo_rows.items():
        score=readmes[rid]
        repo["readme_rule_keywords"]=score["keyword_hits"]
        repo["readme_components"]=score["components"]
        available=repo["manifest_read"]+repo["code_read"]
        total=repo["manifest_files"]+repo["code_files"]
        repo["coverage"]=("directory_unresolved" if repo["list_status"]!="listed" else
                          "no_selected_file" if total==0 else "files_incomplete" if available<total else "files_complete")
        repo["any_marker"]=int(bool(repo["code_marker"] or repo["manifest_marker"]))
    write(ROOT/"implementation_by_repo.csv",list(repo_rows.values()))
    write(ROOT/"implementation_files.csv",indices)
    write(ROOT/"implementation_markers.csv",markers)
    print(f"Repositories {len(repo_rows)}, files {len(indices)}, marker locations {len(markers)}")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--atlas-dir",type=Path,required=True,help="Root of the released ATLAS package")
    p.add_argument("--stage",choices=("readmes","files","export"),default="export")
    args=p.parse_args()
    sys.path.insert(0,str(args.atlas_dir.resolve()))
    from atlas import evidence,io,usage
    RULES_HASH=sha256(b"".join((args.atlas_dir/"atlas"/n).read_bytes() for n in ("evidence.py","io.py","usage.py","rules.py"))).hexdigest()
    KEYWORDS=evidence._keyword_regex()
    main(args.stage)
