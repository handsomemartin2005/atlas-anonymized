"""Check the principal paper quantities offline after extracting the Round 14 evidence ZIP."""
from pathlib import Path
from collections import Counter, defaultdict
from zipfile import ZipFile
from io import BytesIO, StringIO
import csv
import json
import math

here=Path(__file__).resolve().parent
root=here.parent
def csvrows(data):
    return list(csv.DictReader(StringIO(data.decode("utf-8-sig"))))
def rows(name):
    return csvrows((here/name).read_bytes())
def zipped(archive,suffix):
    found=[n for n in archive.namelist() if n.endswith(suffix)]
    assert len(found)==1,(suffix,found)
    return archive.read(found[0])

with ZipFile(root/"ATLAS_December_language_expansion.zip") as expansion:
    members=csvrows(zipped(expansion,"cohort_membership.csv"))
    witnesses=csvrows(zipped(expansion,"nonpython_repositories.csv"))
with ZipFile(root/"ATLAS_Round13_evidence.zip") as previous:
    with ZipFile(BytesIO(zipped(previous,"ATLAS_Round12_RQ5.zip"))) as risks:
        original={r["measure"]:int(r["count"]) for r in csvrows(zipped(risks,"counts.csv"))}
    with ZipFile(BytesIO(zipped(previous,"ATLAS_Round11_evidence.zip"))) as r11:
        with ZipFile(BytesIO(zipped(r11,"ATLAS_Round10_replication.zip"))) as r10:
            old=csvrows(zipped(r10,"/Data/historical_repo_observations.csv"))
            frame={r["repo_id"]:r for r in csvrows(zipped(r10,"/Data/repository_screening.csv"))}
with ZipFile(root/"ATLAS_97_language_audit.zip") as audit:
    old_ids={r["repo_id"] for r in csvrows(zipped(audit,"id_overlap_1036.csv"))}
ids={r["repo_id"]:r for r in members}
assert len(ids)==len(members)==1391 and len(witnesses)==148
assert Counter(r["language"] for r in members)=={"Python":1243,"Java":82,"C++":66}
assert Counter(r["membership"] for r in members)=={"baseline":1258,"recovered_original_rule":111,"reviewed_additional_rule":22}
assert len(old_ids & ids.keys())==460
assert len(old_ids & {r["repo_id"] for r in members if r["membership"]=="baseline"})==431
attributes=rows("expanded_attributes.csv")
assert len(attributes)==len(ids) and {r["repo_id"] for r in attributes}==ids.keys()
assert all(r["snapshot_sha"]==ids[r["repo_id"]]["sha"] for r in attributes)
def has(r,key,label):
    return label in r[key].split("|")
assert sum(has(r,"function_nonreadme","inference_serving_acceleration") and has(r,"load_nonreadme","separate_model_runtime") for r in attributes)==582
assert sum(has(r,"supplier_nonreadme","openai") for r in attributes)==215
panel=old+rows("additional_history.csv")
byday=defaultdict(dict)
for r in panel:
    assert r["repo_id"] not in byday[r["date"]]
    byday[r["date"]][r["repo_id"]]=set(filter(None,r["supplier"].split("|")))
assert len(byday)==21 and all(m.keys()==ids.keys() for m in byday.values())
def concentration(groups):
    counts=Counter(label for group in groups for label in group)
    return sum((v/counts.total())**2 for v in counts.values())
for r in rows("expanded_history_series.csv"):
    groups=byday[r["date"]].values()
    assert sum(map(bool,groups))==int(r["repositories"]) and sum(map(len,groups))==int(r["pairs"])
    assert math.isclose(concentration(groups),float(r["hhi"]))
a,b=byday["2023-12-31"],byday["2026-12-01"]
pers={rid for rid in ids if a[rid] and b[rid]}
assert len(pers)==49
assert [round(concentration(g[r] for r in pers),3) for g in (a,b)]==[.852,.790]
assert sum(len(b[r]-a[r]) for r in ids)==227
assert sum(len(b[r]-a[r]) for r in ids if frame[r]["created_at"][:10]>"2023-12-31")==170
assert sum(int(r["added"]) for r in rows("expanded_mode_quarters.csv"))==868
extra=json.loads((here/"additional_rq5_counts.json").read_text())
def combined(key):
    return original.get(key,0)+extra.get(key,0)
assert [combined(k) for k in ("repositories","plaintext_candidates","readme_files","manifest_files","code_files","environment_lookup","root_file","recognized","neither","permissive")]==[1391,6,1390,2175,2500,74,1312,1168,79,1041]
assert len(rows("additional_license_statements.csv"))==4 and sum(int(r["manifest_declaration"]) for r in rows("missing_license_review.csv"))==0
assert original["neither_with_manifest_or_readme_license"]+4==31
assert original["agpl_pin_repositories"]==12 and json.loads((here/"additional_pins.json").read_text())==[]
print("Verified 1,391 members, 148 Java/C++ witnesses, 21 supplier cutoffs, 868 mode pairs and the principal RQ5 aggregates.")

