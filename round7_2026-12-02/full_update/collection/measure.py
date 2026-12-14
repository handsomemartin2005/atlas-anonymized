"""Offline replay of the published static stages and dated package signals."""
import argparse
from collections import defaultdict
from pathlib import Path
import re
import sqlite3
import sys
import time
import zlib

from history import HERE,FRESH,DATA,STAMP,rows,output
from implementation_markers import specific

KEY_NAMES=r"(?:OPENAI_API_KEY|ANTHROPIC_API_KEY|GEMINI_API_KEY|MISTRAL_API_KEY|COHERE_API_KEY|DEEPSEEK_API_KEY|PPLX_API_KEY|AZURE_OPENAI_API_KEY)"
ENV_READ=re.compile(r"""(?:\b(?:os\.(?:getenv|environ\.get)|getenv|System\.getenv|std::env::var|os\.Getenv)\s*\(\s*["']"""+KEY_NAMES+r"""["']|\bos\.environ\s*\[\s*["']"""+KEY_NAMES+r"""["']|\bprocess\.env\."""+KEY_NAMES+r"\b)")
COPYLEFT=re.compile(r"(?im)^.{0,12}SPDX-License-Identifier:\s*[^\n]{0,150}?\b(?:A?GPL|LGPL)-[123]\b")
SETS=("function","load","supplier")
MODE_MAP={"bundled_model_runtime":"1","separate_model_runtime":"2","cloud_api":"3","configurable_backend":"4"}


def join(values):
    return "|".join(sorted(set(values)))


def analyze(repo,sha,files):
    tic=time.perf_counter()
    ev=[];candidates=[];hits={k:set() for k in SETS}
    nonread={k:set() for k in SETS}
    env_code=spdx=0
    for path,kind,data in files:
        text=data[:400000].decode("utf-8","ignore")
        if kind=="code":
            env_code|=int(bool(ENV_READ.search(text)))
        if kind!="readme":
            spdx|=int(bool(COPYLEFT.search(text)))
        if evidence._excluded(text):continue
        found=list(KEYWORDS.finditer(text))
        if not found:continue
        first=io.first_match_line(text,found[0].start())
        start,end,context=io.context_around_line(text,first)
        item=evidence.Evidence(repo,io.classify_source(path),path,sorted({m[0].lower() for m in found}),start,end,context)
        ev.append(item)
        for field,fn in (("function",usage.infer_functions),("load",usage.infer_load_modes),("supplier",usage.infer_suppliers)):
            labels=fn([item])
            hits[field].update(labels)
            if kind!="readme":nonread[field].update(labels)
            if labels:
                candidates.append(dict(repo_id=repo,snapshot_sha=sha,path=path,source=kind,attribute=field,
                                       labels=join(labels),context_start=start,context_end=end))
    rank=evidence.score_evidence(ev)["confidence"]
    result=dict(snapshot_sha=sha,confidence=rank,binary=int(rank in {"Medium","High"}),
                **{k:join(v) for k,v in hits.items()},**{k+"_nonreadme":join(v) for k,v in nonread.items()},
                env_access_syntax=env_code,copyleft_spdx_header=spdx,scan_ms=round(1000*(time.perf_counter()-tic),3))
    return result,candidates


def sample_files(db,rid,sha):
    files=[]
    for path,kind,state,bits in db.execute("""select f.path,f.kind,b.status,b.data from files f
          left join blobs b using(oid) where f.id=? and f.sha=? order by f.path""",(rid,sha)):
        if state not in ("verified","pinned_prefix"):
            raise ValueError("missing sampled file")
        files.append((path,kind,zlib.decompress(bits)))
    return files


def current():
    cohort=[r for r in rows(DATA/"implementation_by_repo.csv") if r["any_marker"]=="1"]
    impl=sqlite3.connect(FRESH/"implementation_snapshot.sqlite3")
    rd=sqlite3.connect(FRESH/"readme_snapshot.sqlite3")
    out=[];source=[]
    for r in cohort:
        rid,sha=r["repo_id"],r["snapshot_sha"]
        readme=rd.execute("select content from readmes where repo_id=? and commit_sha=?",(rid,sha)).fetchone()[0]
        files=[("README.md","readme",readme)]+sample_files(impl,rid,sha)
        result,trace=analyze(rid,sha,files)
        out.append(dict(repo_id=rid,language=r["language"],**result))
        source.extend(trace)
    output("cohort_attributes.csv",out)
    output("attribute_file_index.csv",source)
    print("cohort scored",len(out),len(source))


def benchmark():
    db=sqlite3.connect(HERE/"benchmark.sqlite3")
    ref={r["repo"]:r for r in rows(DATA/"benchmark_reference.csv")}
    maps={"load":MODE_MAP,"supplier":{g.name:str(i) for i,g in enumerate(rules.SUPPLIER_RULES,1)},
          "function":{g.name:str(i) for i,g in enumerate(rules.FUNCTION_RULES,1)}}
    preds=[]
    for repo,rid,sha,state,rm in db.execute("select ref,id,sha,status,content from targets order by ref"):
        if state!="resolved":continue
        assert db.execute("select status from repos where id=? and sha=?",(rid,sha)).fetchone()==("listed",)
        result,_=analyze(str(rid),sha,[("README.md","readme",rm),*sample_files(db,rid,sha)])
        preds.append(dict(repo=repo,repo_id=rid,snapshot_sha=sha,scan_ms=result["scan_ms"],
                     binary=result["binary"],**{k:join(maps[k][x] for x in result[k].split("|") if x) for k in SETS}))
    output("benchmark_december_predictions.csv",preds)
    print("benchmark scored",len(preds),"of",len(ref))


def longitudinal():
    hist=sqlite3.connect(HERE/"history.sqlite3")
    manifest={r["repo_id"]:r for r in rows(DATA/"implementation_by_repo.csv") if r["any_marker"]=="1"}
    markers=rows(DATA/"implementation_markers.csv")
    kind={(r["repo_id"],r["path"]):r["kind"] for r in markers}
    decfiles=[r for r in rows(DATA/"implementation_files.csv") if (r["repo_id"],r["path"]) in kind]
    hist.execute("attach database ? as dec",(str(FRESH/"implementation_snapshot.sqlite3"),))
    evidence_by_key=defaultdict(list)
    for rid,sha,path,oid,status in hist.execute("select id,sha,path,oid,status from paths order by id,sha,path"):
        evidence_by_key[rid,sha].append((path,oid,status))
    for r in decfiles:
        key=(r["repo_id"],r["snapshot_sha"])
        entry=(r["path"],r["blob_oid"],"blob")
        if entry not in evidence_by_key[key]:evidence_by_key[key].append(entry)
    dates=rows(DATA/"historical_commits.csv")+[
        dict(repo_id=rid,date=STAMP,sha=r["snapshot_sha"],state="observed") for rid,r in manifest.items()]
    cache={};measured=[];fileindex=[]
    expected=defaultdict(set)
    for rid,path in kind:expected[rid].add(path)
    for d in dates:
        rid,sha=d["repo_id"],d["sha"]
        comps=set();load=set();sup=set();present=0;valid=True
        if sha:
            assert expected[rid]=={p for p,_,_ in evidence_by_key[rid,sha]}
        for path,oid,status in evidence_by_key.get((rid,sha),[]):
            labels=[];modes=[];providers=[];parse=status
            if oid:
                present+=1
                ft=kind[rid,path]
                key=(path,oid,ft)
                if key not in cache:
                    blob=hist.execute("select status,data from main.blobs where oid=? union all select status,data from dec.blobs where oid=? limit 1",(oid,oid)).fetchone()
                    if not blob or blob[0] not in ("verified","pinned_prefix"):
                        raise ValueError("missing historical blob")
                    data=zlib.decompress(blob[1]); text=data.decode("utf-8","ignore")
                    parse,loc=specific(path,ft,text)
                    attr,_=analyze(rid,sha,[(path,ft,data)])
                    cache[key]=(parse,sorted({x[0] for x in loc}),attr["load"].split("|") if attr["load"] else [],attr["supplier"].split("|") if attr["supplier"] else [])
                parse,labels,modes,providers=cache[key]
                valid &= parse!="manifest_parse_error"
                comps.update(labels);load.update(modes);sup.update(providers)
            fileindex.append(dict(repo_id=rid,date=d["date"],sha=sha,path=path,blob_oid=oid,status=parse,
                            components=join(labels),load=join(modes),supplier=join(providers)))
        measured.append(dict(repo_id=rid,date=d["date"],sha=sha,state=d["state"],paths_present=present,
                        marker=int(bool(comps)),components=join(comps),load=join(load),supplier=join(sup),no_manifest_parse_error=int(valid)))
    assert {r["repo_id"] for r in measured if r["date"]==STAMP and r["marker"]}==set(manifest)
    output("historical_path_evidence.csv",fileindex)
    output("historical_repo_observations.csv",measured)
    print("history scored",len(measured),"observations",len(fileindex),"path observations")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("stage",choices=("current","benchmark","history"))
    parser.add_argument("--atlas-dir",type=Path,required=True)
    args=parser.parse_args()
    sys.path.insert(0,str(args.atlas_dir))
    from atlas import io,evidence,usage,rules
    KEYWORDS=evidence._keyword_regex()
    {"current":current,"benchmark":benchmark,"history":longitudinal}[args.stage]()
