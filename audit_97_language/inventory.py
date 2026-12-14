from pathlib import Path
import json, csv, tempfile, os, time, subprocess
from collections import defaultdict,Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from zipfile import ZipFile
import requests
OUT = Path(__file__).resolve().parent
ROOT = OUT.parent
DATA = ROOT / "round10_submission_candidate/full_update/source/Data"
CACHE = Path(tempfile.gettempdir())/"atlas-audit97-pinned"
CACHE.mkdir(exist_ok=True)

def rows(p):
    with Path(p).open(encoding="utf-8-sig",newline="") as f:return list(csv.DictReader(f))
def save(p,records):
    with Path(p).open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(records[0])); w.writeheader();w.writerows(records)

def ledger():
    raw=defaultdict(set)
    with (ROOT/"legacy/repos_raw.jsonl").open(encoding="utf-8") as f:
        for r in map(json.loads,f):raw[r["full_name"].lower()].add(str(r["id"]))
    screen={r["repo_id"]:r for r in rows(DATA/"repository_screening.csv")}
    impl={r["repo_id"]:r for r in rows(DATA/"implementation_by_repo.csv")}
    byfiles=defaultdict(list)
    for r in rows(DATA/"implementation_files.csv"):byfiles[r["repo_id"]].append(r)
    old=rows(ROOT/"legacy/final_repos_llm_updated.csv")
    released={r["repo"]:r for r in rows(ROOT/"revision_2026-12-01/results/repository_sample_flow.csv") if r["released"]=="1"}
    assert {r["full_name"].lower() for r in old} == set(released)
    result=[]
    for r in old:
        n=r["full_name"]; lang=r["language"]
        if lang not in {"Java","C++"}:continue
        ids=raw[n.lower()];assert len(ids)==1
        rid=next(iter(ids)); s=screen.get(rid,{}); i=impl.get(rid,{})
        files=byfiles[rid]
        assert not files or all(f["fetch_status"] in {"verified","pinned_prefix"} for f in files)
        stage="outside_search" if not s else "screen_excluded" if not i else "positive" if i["any_marker"]=="1" else "no_marker" if files else "no_selected_file"
        result.append(dict(id=rid,old_repo=n,old_language=lang,old_confidence=r["confidence"],old_stars=r["stars"],old_last_push=r["pushed_at"],
                           repo=s.get("resolved_name","") or s.get("full_name",""),query_language=s.get("query_language",""),current_language=s.get("language",""),
                           sha=s.get("snapshot_sha",""),stage=stage,files=len(files),source=sum(f["kind"]=="code" for f in files),
                           java_src=sum(f["path"].endswith(".java") for f in files),cpp_src=sum(Path(f["path"]).suffix in {".c",".cpp",".h",".cc",".cxx",".hpp"} for f in files),
                           r10_manifests="|".join(f["path"] for f in files if f["kind"]=="manifest"),
                           r10_stars=s.get("stars",""),r10_pushed=s.get("pushed_at","")))
    assert len(result)==len({r["id"] for r in result})==97
    return result

def download(r):
    if r["stage"]=="outside_search":return
    if not r["sha"]: return r["old_repo"]+" no frozen SHA"
    p=CACHE/(r["sha"]+".zip")
    if p.is_file():return
    tmp=p.with_suffix(".part")
    for attempt in range(3):
        try:
            url=f"https://codeload.github.com/{r['repo']}/zip/{r['sha']}"
            with requests.get(url,timeout=(15,55),stream=True) as resp:
                resp.raise_for_status()
                with tmp.open("wb") as f:
                    for chunk in resp.iter_content(1024*256):
                        f.write(chunk)
            with ZipFile(tmp) as z:assert len(z.infolist())>0
            tmp.replace(p)
            return
        except Exception as e:
            why=str(e); time.sleep(2+attempt)
    return f"{r['old_repo']} {why}"

if __name__=="__main__":
    records=ledger();save(OUT/"round10_fate.csv",records)
    print(Counter((r["old_language"],r["stage"]) for r in records),flush=True)
    with ThreadPoolExecutor(10) as ex:
        futures=[ex.submit(download,r) for r in records]
        for index,fu in enumerate(as_completed(futures),1):
            error=fu.result()
            if error:print(error,flush=True)
            if index%10==0:print(index,flush=True)

