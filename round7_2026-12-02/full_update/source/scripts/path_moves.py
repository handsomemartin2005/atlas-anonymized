"""Check all tracked marker-bearing path disappearances between observed snapshots."""
from collections import defaultdict
from pathlib import PurePosixPath
from concurrent.futures import ThreadPoolExecutor
import base64
from hashlib import sha1
import sys
from refresh_results import ROOT,read,write
from implementation_markers import specific
sys.path.insert(0,str(ROOT.parents[1]/"github_refresh_2026-12-01"))
from collect import client
import requests
def check(pair):
    repo,a,b=pair
    record=dict(repo_id=a["repo_id"],repo=repo,path=a["path"],before=a["date"],after=b["date"],before_sha=a["sha"],
                after_sha=b["sha"],old_blob=a["blob_oid"],old_components=a["components"],compared_files="",status="unresolved",new_path="",new_blob="",new_components="")
    with client() as session:
        base=f"https://api.github.com/repos/{repo}/"
        try:
            resp=session.get(base+"compare/"+a["sha"]+"..."+b["sha"],timeout=35);resp.raise_for_status()
            info=resp.json(); changes=info.get("files",[]); record["compared_files"]=len(changes)
            if info["merge_base_commit"]["sha"]!=a["sha"]:return record
            record["status"]="no_rename_in_diff" if len(changes)<300 else "diff_limit"
            for f in changes:
                if f.get("previous_filename")==a["path"] and f["status"]=="renamed":
                    record.update(status="rename_recorded",new_path=f["filename"],new_blob=f["sha"])
                    res=session.get(base+"git/blobs/"+f["sha"],timeout=35);res.raise_for_status()
                    raw=base64.b64decode(res.json()["content"])
                    assert sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==f["sha"]
                    kind="manifest" if PurePosixPath(a["path"]).suffix not in (".py",".js",".ts",".java",".cpp",".h") else "code"
                    _,hits=specific(PurePosixPath(f["filename"]).name,kind,raw.decode("utf-8","ignore"))
                    record["new_components"]="|".join(sorted({x for x,_ in hits}));break
        except requests.RequestException:record["status"]="unresolved"
    return record
if __name__=="__main__":
    groups=defaultdict(list)
    lookup={r["repo_id"]:r["resolved_name"] for r in read("repository_screening.csv")}
    states={(r["repo_id"],r["date"]):r["state"] for r in read("historical_repo_observations.csv")}
    for r in read("historical_path_evidence.csv"):groups[r["repo_id"],r["path"]].append(r)
    jobs=[]
    for (rid,path),rr in groups.items():
        rr.sort(key=lambda r:r["date"])
        for a,b in zip(rr,rr[1:]):
            if a["components"] and b["status"]=="absent_or_nonfile" and states[rid,b["date"]]=="observed":
                jobs.append((lookup[rid],a,b))
    with ThreadPoolExecutor(4) as pool:write("path_move_checks.csv",list(pool.map(check,jobs)))
