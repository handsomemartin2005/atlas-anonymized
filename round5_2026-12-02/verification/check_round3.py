"""Audit the received Round3 replication ZIP in an isolated directory."""
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import csv
import json
import subprocess
import sys
import zipfile
import pymupdf
import argparse

def counts(data):
    def rows(name):
        with (data / (name+".csv")).open(encoding="utf-8-sig",newline="") as f:
            return list(csv.DictReader(f))
    choices=defaultdict(set)
    for r in rows("extras_field_audit"):
        choices[r["repo_id"]].add((r["group"],r["family"]))
    extras={rid for rid,group in choices.items() if any(g!=h and a!=b for g,a in group for h,b in group)}
    coverage=rows("extras_coverage_audit")
    assert extras=={r["repo_id"] for r in coverage if r["distinct_options"]=="1"}
    calls=rows("context_calls")
    key=lambda r:(r["repo_id"],r["snapshot_sha"],r["path"],r["call_line"],r["method"])
    audited=rows("call_argument_audit")
    assert len(set(map(key,audited)))==len(audited)==len(calls) and set(map(key,calls))==set(map(key,audited))
    sites=[r for r in audited if r["explicit_base_url"]=="1"]
    infer=defaultdict(set);runtime=defaultdict(set)
    for r in rows("attribute_file_index"):
        if r["source"]=="readme": continue
        labels=r["labels"].split("|")
        if r["attribute"]=="function" and "inference_serving_acceleration" in labels:
            infer[r["repo_id"]].add(r["path"])
        if r["attribute"]=="load" and "separate_model_runtime" in labels:
            runtime[r["repo_id"]].add(r["path"])
    both=infer.keys()&runtime.keys()
    same=sum(bool(infer[k]&runtime[k]) for k in both)
    delta=Counter(r["kind"] for r in rows("manifest_changes"))
    moves=rows("fixed_path_audit")
    results={"options":len(extras),"manifests":sum(r["manifest"]=="parsed" for r in coverage),
             "extras":sum(int(r["has_extras"]) for r in coverage),"calls":len(calls),
             "call_repos":len({r["repo_id"] for r in calls}),"base_sites":len(sites),
             "base_repos":len({r["repo_id"] for r in sites}),"inference_runtime":len(both),
             "same_file":same,"separate_files":len(both)-same,"expansions":delta["expansion"],
             "changes":sum(delta.values()),"disappearances":len(moves),
             "rename_with_shared":sum(bool(r["shared_on_rename"]) for r in moves)}
    ref={r["metric"]:int(r["value"]) for r in rows("audit_counts")}
    assert all(ref[k]==v for k,v in results.items())
    return results

def main():
    ap=argparse.ArgumentParser();ap.add_argument("archive",type=Path);ap.add_argument("outdir",type=Path)
    args=ap.parse_args();out=args.outdir.resolve();out.mkdir(parents=True,exist_ok=True)
    arc=args.archive.resolve()
    with TemporaryDirectory(prefix="atlas-r3-audit-") as temp:
        with zipfile.ZipFile(arc) as z:
            assert z.testzip() is None and len(z.namelist())==len(set(z.namelist()))
            z.extractall(temp)
        top=Path(temp); s=top/"full_update/source"
        paper=top/"ATLAS_Round3.pdf"
        recorded=json.loads((top/"verification/reproduction.json").read_bytes())
        assert recorded["pdf_sha256"]==sha256(paper.read_bytes()).hexdigest()
        reported=counts(s/"Data")
        expected={p:sha256(p.read_bytes()).digest() for p in s.rglob("*") if p.is_file() and p.suffix in {".pdf",".tex",".csv",".png"}}
        with (out/"round3_rebuild.log").open("w",encoding="utf-8") as log:
            subprocess.run([sys.executable,"reproduce.py"],cwd=s,stdout=log,stderr=log,check=True)
        assert all(sha256(p.read_bytes()).digest()==h for p,h in expected.items())
        with pymupdf.open(paper) as saved,pymupdf.open(s/"build/main.pdf") as rebuilt:
            assert len(saved)==len(rebuilt)
            assert all(saved[i].get_pixmap().samples==rebuilt[i].get_pixmap().samples for i in range(len(saved)))
            pages=len(saved)
        forms={}
        for p in (top/"independent_review").glob("*.csv"):
            with p.open(encoding="utf-8-sig",newline="") as f:
                rr=list(csv.DictReader(f))
            filled=sum(any(v for k,v in r.items() if k not in {"case_id","repository","commit","pinned_tree"}) for r in rr)
            forms[p.name]=dict(rows=len(rr),filled=filled)
        report=dict(archive=arc.name,sha256=sha256(arc.read_bytes()).hexdigest(),rebuilt_pages=pages,pages_pixel_equal=True,
                    compared_files=len(expected),all_files_match=True,aggregates=reported,forms=forms)
        (out/"round3_archive_audit.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
        print(report)
if __name__=="__main__":main()
