"""Stratified audit of additional paths at pinned commits; export evidence locators only."""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256, sha1
from pathlib import PurePosixPath
import sys
import time
import requests
from refresh_results import ROOT, read, write
from implementation_markers import specific, SUFFIX
sys.path.insert(0,str(ROOT.parents[1]/"github_refresh_2026-12-01"))
from collect import client

MANIFESTS = set("requirements.txt pyproject.toml Pipfile environment.yml package.json pom.xml build.gradle go.mod Cargo.toml".split())
SKIP = {"node_modules","vendor",".git","third_party","3rdparty",".venv","dist","build"}
def rank(value):
    return sha256(("ATLAS-R2-depth-01|"+value).encode()).hexdigest()

def inspect(job):
    row, stratum, old = job
    repo, rid, sha = row["resolved_name"], row["repo_id"], row["snapshot_sha"]
    identity=dict(repo_id=rid, repo=repo, sha=sha, language=row["query_language"], stratum=stratum)
    trace=[]
    session=client()
    def get(url, **kwargs):
        for attempt in range(3):
            try:
                answer=session.get(url, timeout=24, **kwargs)
                answer.raise_for_status()
                return answer
            except requests.RequestException:
                if attempt==2: raise
                time.sleep(attempt+1)
    try:
        tree=get(f"https://api.github.com/repos/{repo}/git/trees/{sha}",params={"recursive":"1"}).json()
        def order(item):
            path=item["path"]; name=PurePosixPath(path)
            return (not any(term in path.lower() for term in ("openai","llm","ollama","anthropic","provider","model","chat")),rank(path))
        available=sorted((item for item in tree["tree"] if item["type"]=="blob" and item["mode"] in ("100644","100755")
                          and item["path"] not in old and not (set(item["path"].split("/"))&SKIP) and 0<item["size"]<=400000),key=order)
        manifests=[x for x in available if PurePosixPath(x["path"]).name in MANIFESTS][:6]
        source=[x for x in available if PurePosixPath(x["path"]).suffix.lower() in SUFFIX][:6]
        for item,kind in [(v,"manifest") for v in manifests]+[(v,"code") for v in source]:
            path=item["path"]; blob=item["sha"]; status="unavailable"; hits=[]
            try:
                # Fetch complete public blobs by immutable object ID and verify the Git hash.
                import base64
                body=base64.b64decode(get(f"https://api.github.com/repos/{repo}/git/blobs/{blob}").json()["content"])
                assert sha1(b"blob "+str(len(body)).encode()+b"\0"+body).hexdigest()==blob
                status,hits=specific(PurePosixPath(path).name,kind,body.decode("utf-8","ignore"))
            except requests.RequestException:pass
            trace.append(dict(**identity,path=path,kind=kind,blob=blob,status=status,markers="|".join(sorted({p for p,_ in hits})),
                              locators="|".join(sorted({p+'@'+l for p,l in hits}))))
        state="truncated" if tree.get("truncated") else "complete"
    except requests.RequestException:
        state="unavailable"
    finally:session.close()
    return dict(**identity,tree=state,extra_selected=len(trace),extra_read=sum(x["status"]!="unavailable" for x in trace),
                extra_marker=int(any(x["markers"] for x in trace))),trace

if __name__=="__main__":
    impl={r["repo_id"]:r for r in read("implementation_by_repo.csv")}
    old=defaultdict(set)
    for r in read("implementation_files.csv"):old[r["repo_id"]].add(r["path"])
    strata=defaultdict(list)
    for r in read("repository_screening.csv"):
        i=impl.get(r["repo_id"])
        stage="excluded" if i is None else ("positive" if i["any_marker"]=="1" else ("no_file" if not old[r["repo_id"]] else "no_marker"))
        strata[stage,r["query_language"]].append((r,stage,old[r["repo_id"]]))
    jobs=[x for group in sorted(strata) for x in sorted(strata[group],key=lambda v:rank(v[0]["repo_id"]))[:4]]
    with ThreadPoolExecutor(6) as pool: results=list(pool.map(inspect,jobs))
    write("depth_audit_repositories.csv",[r for r,_ in results])
    write("depth_audit_files.csv",[r for _,files in results for r in files])
    print("Depth audit",len(results),"repositories")
