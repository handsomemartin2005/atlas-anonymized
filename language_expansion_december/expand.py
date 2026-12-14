"""Targeted follow-up on the frozen non-Python search strata. Python 3.11.

Run with the Round10 parser dependencies (tree-sitter 0.20.4).
No repository code is executed.
"""
from pathlib import Path, PurePosixPath
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
import csv
import hashlib
import json
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
from urllib.parse import quote
from zipfile import ZipFile
import zlib

import requests

OUT=Path(__file__).resolve().parent
ROOT=OUT.parent
DATA=ROOT/"round10_submission_candidate/full_update/source/Data"
sys.path.insert(0,str(ROOT/"round10_submission_candidate/github_refresh_2026-12-01"))
from implementation_markers import specific, SUFFIX
from collect_implementation import DEPENDENCIES

CACHE=Path(tempfile.gettempdir())/"atlas-dec-nonpython-expansion"
CACHE.mkdir(exist_ok=True)
for sub in ("trees","results","blobs"):
    (CACHE/sub).mkdir(exist_ok=True)
TERMS=re.compile(r"openai|chatgpt|langchain|llama|ollama|spring.ai|anthropic|\bllms?\b|大模型|large language model|deepseek|gemini|copilot|generative ai|model context protocol|通义千问|qwen|ragflow|vllm|大语言模型|语言大模型|generativelanguage|llamafile|gpt[-_.]?[345]|agentic|gguf",re.I)
PATH_TERMS=re.compile(r"openai|ollama|langchain|anthropic|llama|chatgpt|gptservice|chatmodel|chatclient|gemini|deepseek|qwen|llm|dashscope|generativeai|genai",re.I)
SKIP={"third_party","third-party","3rdparty","vendor","node_modules","dist","build","target",".git",".venv"}
JVM_IMPORT=re.compile(r"^\s*import\s+(?:static\s+)?((?:com\.theokanning\.openai|com\.unfbx\.chatgpt|com\.azure\.ai\.openai|com\.alibaba\.dashscope\.aigc\.generation|org\.springframework\.ai\.chat\.(?:model|client)|dev\.langchain4j\.model\.(?:chat|openai))\.[\w.]+)",re.M)
CPP_CALL=re.compile(r"\b(llama_(?:decode|load_model_from_file|model_load_from_file|init_from_model|new_context_with_model)|OgaGenerator_GenerateNextToken)\s*\(")
ENDPOINT=re.compile(r"(?:api\.openai\.com/(?:v1/)?(?:chat/completions|responses|completions)|api\.anthropic\.com/(?:v1/)?messages|api\.deepseek\.com/(?:v1/)?chat/completions|generativelanguage\.googleapis\.com/[^ \t\"']{0,120}:generateContent)",re.I)
HTTP=re.compile(r"\b(?:HttpRequest|HttpPost|RequestBody|curl_easy_setopt|fetch|requests\.post|httpx|axios|RestTemplate|QNetworkRequest|OkHttpClient|postForObject|HttpClient|WebClient|httplib|sendAsync)\b")
LOCAL=threading.local()
TOKEN=None

def rows(path):
    with path.open(encoding="utf-8-sig",newline="") as f:return list(csv.DictReader(f))

def write(path,items):
    with path.open("w",newline="",encoding="utf-8-sig") as f:
        w=csv.DictWriter(f,fieldnames=items[0]);w.writeheader();w.writerows(items)

def get(url,api=False):
    if not hasattr(LOCAL,"session"):LOCAL.session=requests.Session()
    for i in range(3):
        try:
            r=LOCAL.session.get(url,headers={"Authorization":"Bearer "+TOKEN} if api else {},timeout=(6,20))
            if r.status_code in (429,502,503,504) and i<2:
                time.sleep(1+i);continue
            r.raise_for_status()
            return r
        except requests.RequestException:
            if i==2:raise
    raise RuntimeError("download failed")

def candidates():
    base=rows(DATA/"repository_screening.csv")
    previous={r["repo_id"] for r in rows(DATA/"implementation_by_repo.csv") if r["any_marker"]=="1"}
    old={r["id"] for r in rows(ROOT/"audit_97_language/scope_97_repositories.csv")}
    db=sqlite3.connect((ROOT/"revision_2026-12-01/github_refresh_2026-12-01/readme_snapshot.sqlite3").resolve().as_uri()+"?mode=ro",uri=True)
    result=[]
    for r in base:
        rid=r["repo_id"]
        if r["query_language"]=="Python" or rid in previous:continue
        data=db.execute("select content from readmes where repo_id=? and commit_sha=?",(rid,r["snapshot_sha"])).fetchone()
        rm=(data[0] or b"").decode("utf8","replace") if data else ""
        meta=len(TERMS.findall(r["full_name"]+" "+r["topics"]))
        hits=len(TERMS.findall(rm))
        if meta or hits or rid in old:
            result.append(dict(repo_id=rid,repo=r["resolved_name"] or r["full_name"],sha=r["snapshot_sha"],
                               language=r["query_language"],score=meta*10+min(hits,100)+10*(rid in old)))
    return sorted(result,key=lambda r:(-r["score"],r["repo_id"]))

def tree(r):
    path=CACHE/"trees"/(r["sha"]+".z")
    if path.exists():return json.loads(zlib.decompress(path.read_bytes()))
    j=get(f"https://api.github.com/repos/{r['repo']}/git/trees/{r['sha']}?recursive=1",True).json()
    files=[(x["path"],x["sha"],x.get("size",0)) for x in j["tree"] if x["type"]=="blob" and x["mode"] in ("100644","100755")]
    t={"truncated":bool(j["truncated"]),"files":files}
    path.write_bytes(zlib.compress(json.dumps(t).encode(),1))
    return t

def priority(path):
    p=PurePosixPath(path); ext=p.suffix.lower(); name=p.name.lower()
    if SKIP.intersection(part.lower() for part in p.parts):return -1000
    if ext not in {*SUFFIX,".hpp",".cc",".cxx",".kt",".kts",".tsx",".jsx",".mjs",".cmake"} and p.name not in DEPENDENCIES|{"CMakeLists.txt","vcpkg.json"}:return -1000
    score=0
    if p.name in DEPENDENCIES:score+=12
    if name in {"dockerfile","docker-compose.yml"}:return -1000
    if PATH_TERMS.search(path):score+=32
    if PATH_TERMS.search(name):score+=22
    if re.search("client|service|provider|engine|backend|config|model|completion|generate",name,re.I):score+=12
    if re.search(r"openai|langchain|llama|anthropic",name,re.I):score+=6
    if "/src/main/" in "/"+path:score+=3
    if re.search(r"(?:^|/)(?:tests?|docs?|examples?|samples?)/",path,re.I):score-=10
    return score

def classify(path,body):
    p=PurePosixPath(path); n=p.name; ext=p.suffix.lower()
    if n in DEPENDENCIES or ext in SUFFIX:
        _,items=specific(n,"manifest" if n in DEPENDENCIES else "code",body)
        if items:return "released_grammar",items[0][0],items[0][1]
    if ext in {".java",".kt"}:
        m=JVM_IMPORT.search(body)
        if m:return "named_sdk_import",m[1],"L"+str(body.count("\n",0,m.start())+1)
    if ext in {".cpp",".cc",".cxx",".c",".hpp",".h"}:
        for m in CPP_CALL.finditer(body):
            line=body[body.rfind("\n",0,m.start())+1:m.start()]
            if re.search(r"^\s*(?://|/\*|\*|#)|\b(?:LLAMA_API|return_type|int32_t|struct)\b",line):continue
            if re.search(r"(?:=|return\s+|if\s*\(|^\s*)$",line):
                return "native_inference_api",m[1],"L"+str(body.count("\n",0,m.start())+1)
    if ext in set(SUFFIX)|{".hpp",".cc",".kt",".jsx",".tsx"} and HTTP.search(body):
        for m in ENDPOINT.finditer(body):
            line=body[body.rfind("\n",0,m.start())+1:m.start()]
            if '"' in line or "'" in line:return "provider_endpoint_and_http",m[0],"L"+str(body.count("\n",0,m.start())+1)
    return None

def inspect(r,limit):
    state=CACHE/"results"/(r["sha"]+".json")
    previous=json.loads(state.read_text(encoding="utf8")) if state.exists() else {}
    if previous.get("hit") or previous.get("complete") or previous.get("limit",0)>=limit and not previous.get("errors"):return previous
    local=Path(tempfile.gettempdir())/"atlas-audit97-pinned"/(r["sha"]+".zip")
    z=ZipFile(local) if local.exists() else None
    try:
        if z:
            assert z.comment.decode()==r["sha"]
            entries=[(x.filename.partition("/")[2],"",x.file_size) for x in z.infolist() if not x.is_dir() and ((x.external_attr>>16)&0o170000)!=0o120000]
            prefix=z.namelist()[0].split("/")[0]+"/"; truncated=False
        else:
            t=tree(r);entries=t["files"];truncated=t["truncated"]
        eligible=[(priority(p),p,oid,n) for p,oid,n in entries if n and n<=400000]
        eligible=sorted((v for v in eligible if v[0]>-1000),key=lambda x:(-x[0],len(x[1]),x[1]))
        # Include root and nested package declarations in every retrieval pass.
        manifests=[x for x in eligible if PurePosixPath(x[1]).name in DEPENDENCIES]
        sources=[x for x in eligible if PurePosixPath(x[1]).name not in DEPENDENCIES]
        sequence=[]
        for i in range(max(len(manifests),len(sources))):
            if i<len(sources):sequence.append(sources[i])
            if i<len(manifests):sequence.append(manifests[i])
        errors=0;hit=None; checked=0
        for _,p,oid,n in sequence[:limit]:
            try:
                if z:raw=z.read(prefix+p)
                else:
                    dest=CACHE/"blobs"/(oid+".z")
                    if dest.exists():raw=zlib.decompress(dest.read_bytes())
                    else:raw=get(f"https://raw.githubusercontent.com/{r['repo']}/{r['sha']}/{quote(p)}").content
                actual=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
                assert (z or actual==oid) and n==len(raw)
                if not z and not dest.exists():
                    tmp=dest.with_suffix("."+str(threading.get_ident())+".tmp")
                    tmp.write_bytes(zlib.compress(raw,1));os.replace(tmp,dest)
                found=classify(p,raw.decode("utf8","ignore"));checked+=1
                if found:
                    rule,marker,loc=found
                    hit=dict(path=p,blob=actual,rule=rule,marker=marker,locator=loc);break
            except (requests.RequestException,ValueError,AssertionError,OSError):errors+=1
        st=dict(**r,limit=limit,selected=min(len(sequence),limit),checked=checked,errors=errors,truncated=truncated,
                complete=not truncated and not errors and len(sequence)<=limit,hit=hit)
        state.write_text(json.dumps(st),encoding="utf8");return st
    finally:
        if z:z.close()

if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("--limit",type=int,default=10)
    parser.add_argument("--workers",type=int,default=14)
    parser.add_argument("--min-score",type=int,default=0)
    args=parser.parse_args()
    TOKEN=os.environ.get("GITHUB_TOKEN") or subprocess.check_output(["gh","auth","token","--hostname","github.com"],text=True).strip()
    jobs=candidates();write(OUT/"candidate_queue.csv",jobs)
    jobs=[r for r in jobs if r["score"]>=args.min_score]
    print("selected",len(jobs),flush=True)
    with ThreadPoolExecutor(args.workers) as pool:
        futures={pool.submit(inspect,r,args.limit):r for r in jobs}
        hits=0
        for i,f in enumerate(as_completed(futures),1):
            try:hits+=bool(f.result()["hit"])
            except Exception as e:print("unavailable",futures[f]["repo"],str(e)[:160],flush=True)
            if i%50==0:print(i,hits,flush=True)
