"""Extend the frozen R2 stratified audit from ranks 1--4 to ranks 5--8 per cell."""
from pathlib import Path
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import csv
import hashlib
import json
import subprocess
import sys
import time
from urllib.parse import quote
import requests

OUT = Path(__file__).resolve().parent
RELEASE = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else OUT.parents[1] / "round10_submission_candidate"
SRC = RELEASE / "full_update/source"
sys.path.insert(0, str(SRC / "scripts"))
from implementation_markers import specific, SUFFIX
SKIP = {"node_modules", "vendor", ".git", "third_party", "3rdparty", ".venv", "dist", "build"}
MANIFESTS = set("requirements.txt pyproject.toml Pipfile environment.yml package.json pom.xml build.gradle go.mod Cargo.toml".split())

def read(name):
    with (SRC / "Data" / (name + ".csv")).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))

def save(name, rows):
    with (OUT / (name + ".csv")).open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)

def rank(value):
    return hashlib.sha256(("ATLAS-R2-depth-01|" + value).encode()).hexdigest()

def response(session, url):
    for attempt in range(3):
        try:
            r = session.get(url, timeout=(8, 18))
            r.raise_for_status()
            return r
        except requests.RequestException:
            if attempt == 2 or (r.status_code in (403,404,429) if 'r' in locals() else False):
                raise
            time.sleep(attempt + 1)

def inspect(job):
    record, stage, old = job
    repo, sha = record["resolved_name"], record["snapshot_sha"]
    ident = dict(repo_id=record["repo_id"], repo=repo, sha=sha, language=record["query_language"], stratum=stage)
    files = []
    with requests.Session() as session:
        try:
            api_path = f"repos/{repo}/git/trees/{sha}?recursive=1"
            try:
                tree = response(session, "https://api.github.com/"+api_path).json()
            except requests.HTTPError as e:
                if e.response.status_code not in (403,429):
                    raise
                tree = json.loads(subprocess.check_output(["gh","api",api_path]))
            state = "truncated" if tree["truncated"] else "complete"
            def order(item):
                path = item["path"]
                target = any(t in path.lower() for t in ("openai","llm","ollama","anthropic","provider","model","chat"))
                return not target, rank(path)
            available = sorted((i for i in tree["tree"] if i["type"] == "blob" and i["mode"] in ("100644","100755")
                                and i["path"] not in old and not SKIP.intersection(i["path"].split("/"))
                                and 0 < i["size"] <= 400000), key=order)
            groups = {"manifest":[i for i in available if Path(i["path"]).name in MANIFESTS][:6],
                      "code":[i for i in available if Path(i["path"]).suffix.lower() in SUFFIX][:6]}
            for kind, items in groups.items():
                for i in items:
                    path, blob = i["path"], i["sha"]
                    hits = []
                    try:
                        raw = response(session, f"https://raw.githubusercontent.com/{repo}/{sha}/{quote(path)}").content
                        assert hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest() == blob
                        status, hits = specific(Path(path).name,kind,raw.decode("utf-8","ignore"))
                    except requests.RequestException:
                        status = "unavailable"
                    files.append(dict(**ident, path=path, kind=kind, blob=blob, status=status,
                                      markers="|".join(sorted({p for p,l in hits})),
                                      locators="|".join(sorted({p+"@"+l for p,l in hits}))))
        except requests.RequestException as e:
            state = "unavailable"
            print(repo, str(e)[:90],flush=True)
    return dict(**ident,tree=state,extra_selected=len(files),extra_read=sum(x["status"]!="unavailable" for x in files),
                extra_marker=int(any(x["markers"] for x in files))), files

if __name__ == "__main__":
    impl = {r["repo_id"]:r for r in read("implementation_by_repo")}
    old = defaultdict(set)
    for r in read("implementation_files"):
        old[r["repo_id"]].add(r["path"])
    strata = defaultdict(list)
    for r in read("repository_screening"):
        rid = r["repo_id"]
        stage = "excluded" if rid not in impl else "positive" if impl[rid]["any_marker"]=="1" else "no_marker" if old[rid] else "no_file"
        strata[stage,r["query_language"]].append((r,stage,old[rid]))
    groups = [sorted(v,key=lambda j:rank(j[0]["repo_id"])) for k,v in sorted(strata.items())]
    assert {j[0]["repo_id"] for g in groups for j in g[:4]} == {r["repo_id"] for r in read("depth_audit_repositories")}
    jobs = [j for group in groups for j in group[4:8]]
    results_by_id = {}
    if (OUT/"depth_extension_repositories.csv").exists():
        previous_files = defaultdict(list)
        with (OUT/"depth_extension_files.csv").open(encoding="utf-8") as f:
            for r in csv.DictReader(f):
                previous_files[r["repo_id"]].append(r)
        with (OUT/"depth_extension_repositories.csv").open(encoding="utf-8") as f:
            for r in csv.DictReader(f):
                if r["tree"]!="unavailable" and r["extra_read"]==r["extra_selected"]:
                    results_by_id[r["repo_id"]] = r, previous_files[r["repo_id"]]
    with ThreadPoolExecutor(8) as pool:
        for r, files in pool.map(inspect,[j for j in jobs if j[0]["repo_id"] not in results_by_id]):
            results_by_id[r["repo_id"]] = r, files
    results = [results_by_id[j[0]["repo_id"]] for j in jobs]
    save("depth_extension_repositories", [r for r, files in results])
    save("depth_extension_files", [f for r, files in results for f in files])
    print("Additional repositories",len(results), flush=True)
