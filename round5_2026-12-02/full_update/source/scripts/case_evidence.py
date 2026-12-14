"""Verify the named manuscript cases against cached or pinned Git blob bytes."""
import argparse,base64,csv
from hashlib import sha1
from pathlib import Path
import sqlite3,sys,zlib
from urllib.parse import quote
from refresh_results import ROOT,read,write,labs
from implementation_markers import specific
sys.path.insert(0,str(ROOT.parents[1]/"github_refresh_2026-12-01"))
from collect import client

def link(repo,sha,path,locator):
    url=f"https://github.com/{repo}/blob/{sha}/"+quote(path,safe="/")
    return url+("#"+locator if locator.startswith("L") else "")

def digest(raw):
    return sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()

if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--implementation-db",required=True,type=Path)
    ap.add_argument("--history-db",required=True,type=Path)
    args=ap.parse_args()
    db=sqlite3.connect(args.implementation_db.resolve().as_uri()+"?mode=ro",uri=True)
    hist=sqlite3.connect(args.history_db.resolve().as_uri()+"?mode=ro",uri=True)
    names={r["repo_id"]:r["resolved_name"] for r in read("repository_screening.csv")}
    results=[]
    def record(repo,sha,path,oid,loc,claim):
        results.append(dict(repo=repo,snapshot_sha=sha,path=path,blob_oid=oid,locator=loc,evidence=claim,url=link(repo,sha,path,loc)))
    def raw_cache(conn,oid):
        raw=zlib.decompress(conn.execute("select data from blobs where oid=?",(oid,)).fetchone()[0])
        assert digest(raw)==oid
        return raw
    for r in read("implementation_markers.csv"):
        repo=names[r["repo_id"]]
        if repo not in ("nicolargo/glances","gunthercox/ChatterBot") or r["path"]!="pyproject.toml":continue
        raw=raw_cache(db,r["blob_oid"]);_,pairs=specific(r["path"],"manifest",raw.decode())
        assert (r["component"],r["locator"]) in pairs
        record(repo,r["snapshot_sha"],r["path"],r["blob_oid"],r["locator"],r["component"])
    for r in read("context_calls.csv"):
        if names[r["repo_id"]]!="THUDM/LongWriter" or r["path"]!="vllm_inference.py":continue
        raw_cache(db,r["blob_oid"])
        record(names[r["repo_id"]],r["snapshot_sha"],r["path"],r["blob_oid"],"L"+r["constructor_line"]+"-L"+r["call_line"],r["constructor"]+" / "+r["method"])
    for r in read("manifest_changes.csv"):
        repo=names[r["repo_id"]]
        if not ((repo=="assafelovic/gpt-researcher" and r["path"]=="requirements.txt" and r["after"]=="2024-06-30") or
                (repo=="virattt/ai-hedge-fund" and r["path"]=="pyproject.toml" and r["after"] in ("2025-03-31","2025-06-30","2026-09-30"))):continue
        for end in ("before","after"):
            oid=r[end+"_blob"]; raw=raw_cache(hist,oid)
            _,pairs=specific(r["path"],"manifest",raw.decode("utf-8","ignore"))
            assert {pkg for pkg,_ in pairs}==labs(r[end+"_packages"])
            for pkg,loc in pairs:record(repo,r[end+"_sha"],r["path"],oid,loc,pkg)
    r=next(r for r in read("repository_screening.csv") if r["resolved_name"]=="nicolargo/glances")
    path="glances/plugins/llm_reporter/llm_reporter.py";session=client()
    obj=session.get("https://api.github.com/repos/nicolargo/glances/contents/"+path,params={"ref":r["snapshot_sha"]},timeout=30)
    obj.raise_for_status();obj=obj.json();raw=base64.b64decode(obj["content"]);assert digest(raw)==obj["sha"]
    lines=raw.decode().splitlines()
    for loc,token,claim in [(159,"match config.provider","configuration dispatch"),(176,"LLMProvider.ANTHROPIC","Anthropic branch"),
                            (185,"client.messages.create","messages call"),(193,"LLMProvider.OPENAI | LLMProvider.OLLAMA","shared OpenAI/Ollama branch"),
                            (196,"base_url=config.base_url","configuration-supplied URL"),(204,"client.chat.completions.create","chat generation")]:
        assert token in lines[loc-1]
        record(r["resolved_name"],r["snapshot_sha"],path,obj["sha"],f"L{loc}",claim)
    write("case_evidence.csv",results)
