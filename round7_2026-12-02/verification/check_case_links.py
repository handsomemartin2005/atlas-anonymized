"""Verify public case records and documented rename destinations at their exact commits."""
import argparse
import ast
import base64
import csv
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha1
import json
from pathlib import Path
import re
import sys
import time
import tomllib
from urllib.parse import quote, urlsplit
from packaging.requirements import Requirement
from packaging.utils import canonicalize_name
import requests

def check(repo,commit,path,oid,session):
    url=f"https://api.github.com/repos/{repo}/contents/{quote(path,safe='/')}"
    for attempt in range(3):
        try:
            resp=session.get(url,params={"ref":commit},timeout=25)
            resp.raise_for_status()
            obj=resp.json()
            raw=base64.b64decode(obj["content"])
            digest=sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
            if obj["path"]!=path or obj["sha"]!=oid or digest!=oid:
                raise ValueError("path or blob mismatch")
            return raw.decode("utf-8")
        except requests.RequestException:
            if attempt==2:raise
            time.sleep(attempt+1)

def case_rows(rows,text):
    lines=text.splitlines()
    for r in rows:
        loc=r["locator"]; claim=r["evidence"]
        assert urlsplit(r["url"]).path==f"/{r['repo']}/blob/{r['snapshot_sha']}/{r['path']}"
        if r["path"]=="pyproject.toml":
            obj=tomllib.loads(text)
            for k in loc.split("."):obj=obj[k]
            packages=obj.keys() if isinstance(obj,dict) else [Requirement(v).name for v in obj]
            assert canonicalize_name(claim) in {canonicalize_name(p) for p in packages}
        elif r["path"]=="requirements.txt":
            assert canonicalize_name(claim)==canonicalize_name(Requirement(lines[int(loc[1:])-1].split("#",1)[0]).name)
        elif r["repo"].casefold()=="thudm/longwriter":
            first,last=map(int,re.fullmatch(r"L(\d+)-L(\d+)",loc).groups())
            nodes=[n for n in ast.walk(ast.parse(text)) if isinstance(n,ast.Call)]
            assert any(n.lineno==first and ast.unparse(n.func)=="LLM" for n in nodes)
            assert any(n.lineno==last and ast.unparse(n.func).endswith(".generate") for n in nodes)
        else:
            tokens={"configuration dispatch":"match config.provider","Anthropic branch":"case LLMProvider.ANTHROPIC",
                    "messages call":"client.messages.create","shared OpenAI/Ollama branch":"LLMProvider.OPENAI | LLMProvider.OLLAMA",
                    "configuration-supplied URL":"base_url=config.base_url","chat generation":"client.chat.completions.create"}
            assert tokens[claim] in lines[int(loc[1:])-1]

if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument("package_root",type=Path);ap.add_argument("output",type=Path)
    args=ap.parse_args();root=args.package_root.resolve()
    sys.path.insert(0,str(root/"github_refresh_2026-12-01"))
    from collect import client
    sys.path.insert(0,str(root/"full_update/source/scripts"))
    from implementation_markers import specific
    def rows(name):
        with (root/"full_update/source/Data"/(name+".csv")).open(encoding="utf-8-sig",newline="") as f:return list(csv.DictReader(f))
    groups=defaultdict(list)
    for r in rows("case_evidence"):
        groups[r["repo"],r["snapshot_sha"],r["path"],r["blob_oid"]].append(r)
    moved=defaultdict(list)
    for r in rows("fixed_path_audit"):
        if not r["new_blob"]:continue
        moved[r["repo"],r["after_sha"],r["new_path"],r["new_blob"]].append(r)
    def run(key):
        with client() as session:
            repo,commit,path,oid=key
            text=check(repo,commit,path,oid,session)
            rr=groups.get(key,[]);case_rows(rr,text)
            for move in moved.get(key,[]):
                matched=move["shared_on_rename"].split("|")
                _, declared=specific(Path(path).name,"manifest",text)
                assert set(matched) <= {package for package,_ in declared},(repo,path,matched)
            return dict(repo=repo,commit=commit,path=path,oid=oid,case_rows=len(rr),rename_destinations=len(moved.get(key,[])),status="verified")
    with ThreadPoolExecutor(4) as pool:verified=list(pool.map(run,sorted(groups.keys()|moved.keys())))
    args.output.write_text(json.dumps(verified,indent=2)+"\n",encoding="utf-8")
    print(len(verified),"pinned file revisions verified,",sum(r["case_rows"] for r in verified),"case records,",sum(r["rename_destinations"] for r in verified),"rename destinations")
