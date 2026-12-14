from pathlib import Path
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import csv, hashlib, json, os, re, sqlite3, sys, tempfile, zlib
from urllib.parse import quote
from zipfile import ZipFile
import requests

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
BASE = ROOT / "round10_submission_candidate"
DATA = BASE / "full_update/source/Data"
EXP = ROOT / "language_expansion_december"
FROZEN = ROOT / "revision_2026-12-01/github_refresh_2026-12-01"
TEMP = Path(tempfile.gettempdir())
CACHE = TEMP / "atlas-dec-nonpython-expansion"
ARCH = TEMP / "atlas-audit97-pinned"
for p in [BASE/"full_update/collection", BASE/"github_refresh_2026-12-01", BASE/"released_static"]:
    sys.path.insert(0,str(p))
import history, measure
from atlas import evidence, usage, rules, io
measure.evidence, measure.usage, measure.rules, measure.io = evidence, usage, rules, io
measure.KEYWORDS=evidence._keyword_regex()
def read(path):
    with path.open(encoding="utf-8-sig",newline="") as f: return list(csv.DictReader(f))
def save(name, records):
    with (OUT/name).open("w",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(records[0])); w.writeheader(); w.writerows(records)
def connect(p):
    return sqlite3.connect(p.resolve().as_uri()+"?mode=ro",uri=True)
members=read(EXP/"cohort_membership.csv")
added=[r for r in members if r["membership"]!="baseline"]
frame={r["repo_id"]:r for r in read(DATA/"repository_screening.csv")}
represent={r["repo_id"]:r for r in read(EXP/"nonpython_repositories.csv")}
def raw_file(repo,sha,path,oid):
    blob=CACHE/"blobs"/(oid+".z")
    if blob.is_file(): b=zlib.decompress(blob.read_bytes())
    else:
        archive=next((x/(sha+".zip") for x in [ARCH,CACHE/"archives"] if (x/(sha+".zip")).is_file()),None)
        if archive:
            with ZipFile(archive) as z:
                assert z.comment.decode()==sha
                b=z.read(z.namelist()[0].split("/")[0]+"/"+path)
        else:
            url="https://raw.githubusercontent.com/"+repo+"/"+sha+"/"+quote(path)
            for attempt in range(4):
                try:
                    resp=requests.get(url,timeout=30); resp.raise_for_status(); b=resp.content;break
                except requests.RequestException:
                    if attempt==3:raise
    assert hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()==oid
    return b

