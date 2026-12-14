"""Collect the released fetcher's bounded file sample at the manifest's exact SHAs."""
import argparse
import csv
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
import sqlite3
import threading
import time
from urllib.parse import quote
import zlib

import requests
from collect import OUT, client, github

DB = OUT / "implementation_snapshot.sqlite3"
MANIFEST = OUT / "llm_candidate_manifest.csv"
DEPENDENCIES = set("requirements.txt pyproject.toml Pipfile environment.yml package.json Dockerfile docker-compose.yml pom.xml build.gradle go.mod Cargo.toml".split())
EXTENSIONS = set(".py .js .ts .java .go .rs .cpp .c .h".split())
LIMIT = 400_000
LOCAL = threading.local()
PACE_LOCK = threading.Lock()
LAST_REQUEST = 0.0


def session():
    if not hasattr(LOCAL, "api"):
        LOCAL.api = client()
    return LOCAL.api


def connect():
    db = sqlite3.connect(DB, timeout=60)
    db.execute("PRAGMA journal_mode=WAL")
    db.executescript("""
      CREATE TABLE IF NOT EXISTS repos(id INTEGER PRIMARY KEY, sha TEXT, name TEXT, status TEXT, root_n INTEGER, src_n INTEGER, observed TEXT);
      CREATE TABLE IF NOT EXISTS files(id INTEGER, sha TEXT, path TEXT, kind TEXT, oid TEXT, size INTEGER, PRIMARY KEY(id,sha,path));
      CREATE TABLE IF NOT EXISTS blobs(oid TEXT PRIMARY KEY,status TEXT,data BLOB, prefix_sha256 TEXT, observed TEXT);
      CREATE INDEX IF NOT EXISTS file_oid ON files(oid);
    """)
    return db


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def query(parts):
    global LAST_REQUEST
    with PACE_LOCK:
        time.sleep(max(0,1.2-(time.monotonic()-LAST_REQUEST)))
        LAST_REQUEST=time.monotonic()
    document = "{ " + " ".join(f"r{i}: {part}" for i, part in enumerate(parts)) + " }"
    result = github(session(), "POST", "/graphql", json={"query": document})
    if not result.get("data") or any(e.get("type") == "RATE_LIMITED" for e in result.get("errors", [])):
        raise RuntimeError(str([(e.get("type"),e.get("message","")[:120]) for e in result.get("errors", [])]))
    return result


def directories(rows):
    entries = "entries{name oid mode size}"
    parts = []
    for row in rows:
        commit = json.dumps(row["snapshot_sha"])
        repo = json.dumps(row["node_id"])
        parts.append('node(id:'+repo+'){...on Repository{databaseId visibility nameWithOwner object(oid:'+commit+'){...on Commit{oid tree{'+entries+'}}}}}')
    result = query(parts)
    errors = {e["path"][0] for e in result.get("errors", []) if e.get("path")}
    # Resolve only real src directories by their tree OID (already bound to the
    # pinned root). This avoids an expensive path lookup for every absent src.
    src_parts,src_aliases=[],[]
    for i,row in enumerate(rows):
        alias=f"r{i}"
        node=result["data"].get(alias) or {}
        root=(((node.get("object") or {}).get("tree") or {}).get("entries") or [])
        tree=next((e for e in root if e["mode"]==16384 and e["name"]=="src"),None)
        if tree:
            src_aliases.append(alias)
            src_parts.append('node(id:'+json.dumps(row["node_id"])+'){...on Repository{object(oid:'+json.dumps(tree["oid"])+'){...on Tree{'+entries+'}}}}')
    if src_parts:
        src_result=query(src_parts)
        for j,alias in enumerate(src_aliases):
            src=(src_result["data"].get(f"r{j}") or {}).get("object")
            result["data"][alias]["src"]=src
    output = []
    for i, row in enumerate(rows):
        alias = f"r{i}"
        node = result["data"].get(alias) or {}
        commit = node.get("object") or {}
        rid, sha = int(row["repo_id"]), row["snapshot_sha"]
        name = node.get("nameWithOwner", row["full_name"])
        files = []
        root = (commit.get("tree") or {}).get("entries")
        src = (node.get("src") or {}).get("entries")
        status = "listed" if (alias not in errors and node.get("visibility") == "PUBLIC" and
            node.get("databaseId") == rid and commit.get("oid") == sha and root is not None) else "unresolved"
        if status == "listed" and src is None and any(e["name"]=="src" and e["mode"]==16384 for e in root):
            status = "unresolved"
        if status == "listed":
            code = []
            for directory, items in [("",root),("src/",src or [])]:
                for entry in sorted(items, key=lambda e:e["name"]):
                    if entry["mode"] not in (33188,33261):
                        continue
                    path = directory + entry["name"]
                    base = (rid,sha,path)
                    info = (entry["oid"],entry["size"])
                    if directory == "" and path in DEPENDENCIES:
                        files.append((*base,"manifest",*info))
                    elif len(code) < 10 and PurePosixPath(path).suffix.lower() in EXTENSIONS:
                        code.append((*base,"code",*info))
            files.extend(code)
        output.append(((rid,sha,name,status,len(root or []),len(src or []),now()), files))
    return output


def save_dirs(db, results):
    for repo, files in results:
        db.execute("INSERT OR REPLACE INTO repos VALUES(?,?,?,?,?,?,?)", repo)
        db.execute("DELETE FROM files WHERE id=?",(repo[0],))
        db.executemany("INSERT INTO files VALUES(?,?,?,?,?,?)",files)


def chunks(rows, size):
    return [rows[i:i+size] for i in range(0,len(rows),size)]


def run_batches(db, batches, worker, save, workers):
    def attempt(batch):
        for retry in range(3):
            try:
                return worker(batch)
            except Exception:
                if retry == 2:
                    if len(batch) == 1:
                        raise
                    mid = len(batch)//2
                    return attempt(batch[:mid])+attempt(batch[mid:])
                time.sleep(3 * (retry+1))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        jobs = [pool.submit(attempt,b) for b in batches]
        for n,task in enumerate(as_completed(jobs),1):
            with db:
                save(db,task.result())
            if n % 25 == 0 or n == len(jobs):
                print(f"{worker.__name__}: {n}/{len(jobs)} batches",flush=True)


def list_files(db):
    with MANIFEST.open(encoding="utf-8-sig",newline="") as stream:
        rows = list(csv.DictReader(stream))
    seen = set(db.execute("SELECT id,sha FROM repos WHERE status='listed'"))
    pending = [r for r in rows if (int(r["repo_id"]),r["snapshot_sha"]) not in seen]
    run_batches(db,chunks(pending,24),directories,save_dirs,6)


def git_digest(data):
    return hashlib.sha1(f"blob {len(data)}\0".encode()+data).hexdigest()


def raw_prefix(row):
    oid, name, sha, path, size = row
    url = f"https://raw.githubusercontent.com/{quote(name,safe='/')}/{sha}/{quote(path,safe='/')}"
    if not hasattr(LOCAL,"raw"):
        LOCAL.raw = requests.Session()
    for retry in range(4):
        try:
            with LOCAL.raw.get(url,stream=True,timeout=35,headers={"Accept-Encoding":"identity"}) as response:
                if response.status_code in (429,403):
                    time.sleep(max(2**retry,int(response.headers.get("Retry-After",10))))
                    continue
                response.raise_for_status()
                data = response.raw.read(min(size,LIMIT)+1,decode_content=True)
                if size <= LIMIT and git_digest(data) == oid:
                    return "verified",data
                if size > LIMIT and len(data) >= LIMIT:
                    return "pinned_prefix",data[:LIMIT]
        except requests.RequestException:
            pass
        time.sleep(2**retry)
    return "unresolved",b""


def blob_group(rows):
    parts, pending = [], []
    for row in rows:
        oid,name,sha,path,size=row
        if 0 < size <= LIMIT:
            owner,repo=name.split("/",1)
            parts.append('repository(owner:'+json.dumps(owner)+',name:'+json.dumps(repo)+'){object(oid:'+json.dumps(oid)+'){...on Blob{oid isTruncated isBinary text}}}')
            pending.append(row)
    results = query(parts)["data"] if parts else {}
    payloads = {}
    for i,row in enumerate(pending):
        blob = (results.get(f"r{i}") or {}).get("object") or {}
        if blob.get("text") is not None and not blob.get("isTruncated") and not blob.get("isBinary"):
            data = blob["text"].encode()
            if git_digest(data) == row[0]:
                payloads[row[0]] = ("verified",data)
    out = []
    for row in rows:
        oid = row[0]
        if row[4] == 0 and oid == git_digest(b""):
            status,data="verified",b""
        elif oid in payloads:
            status,data=payloads[oid]
        else:
            status,data=raw_prefix(row)
        out.append((oid,status,zlib.compress(data),hashlib.sha256(data).hexdigest() if status!="unresolved" else "",now()))
    return out


def save_blobs(db, rows):
    db.executemany("INSERT OR REPLACE INTO blobs VALUES(?,?,?,?,?)",rows)


def fetch(db):
    rows = db.execute("""SELECT f.oid,r.name,f.sha,f.path,f.size FROM files f JOIN repos r ON r.id=f.id AND r.sha=f.sha
      LEFT JOIN blobs b ON f.oid=b.oid WHERE r.status='listed' AND (b.oid IS NULL OR b.status='unresolved') GROUP BY f.oid ORDER BY r.id,f.path""")
    batches, batch, size = [], [], 0
    for row in rows:
        cost = min(row[4],LIMIT)
        if batch and (len(batch)>=60 or size+cost>950_000):
            batches.append(batch)
            batch,size=[],0
        batch.append(row)
        size+=cost
    if batch:
        batches.append(batch)
    run_batches(db,batches,blob_group,save_blobs,6)


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("list","fetch","all"), default="all",nargs="?")
    stage=parser.parse_args().stage
    db=connect()
    if stage in ("list","all"):
        list_files(db)
    if stage in ("fetch","all"):
        fetch(db)
    db.close()
