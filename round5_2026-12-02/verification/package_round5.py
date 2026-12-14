"""Package the frozen Round5 release and reproduce it from a new directory."""
from pathlib import Path
from tempfile import TemporaryDirectory
import csv
from hashlib import sha256
import json
import platform
import re
import shutil
import subprocess
import sys
import zipfile

import matplotlib
import numpy
import pymupdf

root = Path(__file__).resolve().parents[1]
qa = root / "verification"
source = root / "full_update/source"
paper = root / "ATLAS_Round5.pdf"
archive = root / "ATLAS_Round5_replication.zip"
baseline = root.parent / "round4_2026-12-02/ATLAS_Round4_replication.zip"

def digest(data):
    return sha256(data).hexdigest()

def write_json(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def assemble():
    with (qa/"build.log").open("w",encoding="utf-8") as log:
        subprocess.run([sys.executable,"reproduce.py","--outdir",str(qa/"build")],cwd=source,stdout=log,stderr=log,check=True)
    subprocess.run([sys.executable,str(qa/"check_numbers.py")],check=True)
    shutil.copyfile(qa/"build/main.pdf",paper)
    aux=(qa/"build/main.aux").read_text()
    citations=set(re.findall(r"\\bibcite\{([^}]+)",aux))
    entries=set(re.findall(r"@\w+\{([^,]+),",(source/"reference.bib").read_text(encoding="utf-8")))
    assert citations==entries and len(entries)==11
    labels=[(k,int(v),int(pg)) for k,v,pg in re.findall(r"\\newlabel\{((?:fig|tab):[^}@]+)\}\{\{(\d+)\}\{(\d+)\}",aux)]
    assert sorted(n for k,n,_ in labels if k.startswith("fig:"))==list(range(1,7))
    assert sorted(n for k,n,_ in labels if k.startswith("tab:"))==list(range(1,13))
    protected=[]
    inventory=[]
    with zipfile.ZipFile(baseline) as z:
        oldnames=set(z.namelist())
        for name in sorted(oldnames):
            if name.startswith(("released_static/","full_update/source/Data/")) and not name.endswith("/README.md") or name.endswith(("/overview.svg","/overview.pdf")):
                assert z.read(name)==(root/name).read_bytes(),name
                protected.append(dict(path=name,sha256=digest(z.read(name))))
        data_sources={
            "AI_KEYWORDS_TABLE":"released_static/atlas/rules.py:LLM_KEYWORDS",
            "december_screening":"repository_screening; readme_boundary_by_repo",
            "december_implementation":"implementation_by_repo",
            "representative_inf_signal":"released_static/atlas/rules.py:LOAD_MODE_RULES",
            "rq1_current":"benchmark_reference; benchmark_december_predictions",
            "rq1_archived":"benchmark_reference; benchmark_predictions_normalized",
            "role_mode_joint":"cohort_attributes:function_nonreadme,load_nonreadme",
            "strategy_modes":"cohort_attributes:supplier_nonreadme,load_nonreadme",
            "rq4_history":"historical_repo_observations; rq4_timepoints",
            "evidence_summary":"extras_coverage_audit; call_argument_audit; manifest_changes; fixed_path_audit",
            "rq2_languages":"cohort_attributes:function,language",
            "rq5_governance":"cohort_attributes:env_access_syntax,load; cohort_metadata",
            "overview":"Round4 original ATLAS artwork",
            "composition_round2":"repository_screening:query_language; implementation_by_repo:language,any_marker",
            "roles_round2":"rq2_rq3_attributes:group,n,implementation_files",
            "suppliers_round2":"rq2_rq3_attributes:all_files,implementation_files; call_argument_audit:explicit_base_url",
            "RQ4_loadmode_cumulative_repositories":"rq4_quarterly_first_observations:cumulative",
            "RQ4_loadmode_quarterly_repository_additions":"rq4_quarterly_first_observations:added,new_repo,existing_repo",
            "hhi_round2":"rq4_timepoints:hhi,supplier_repos,supplier_pairs"}
        for stem,src in data_sources.items():
            f=source/"Tables"/(stem+".tex")
            if not f.exists():f=source/"Figures"/(stem+".pdf")
            k=f.relative_to(root).as_posix()
            changed=z.read(k)!=f.read_bytes()
            if "Tables" in f.parts:
                def cells(t):
                    return [re.findall(r"\b\d[\d,.]*",line) for line in t.splitlines() if "&" in line and not line.startswith("\\")]
                assert cells(z.read(k).decode("utf-8"))==cells(f.read_text(encoding="utf-8")),stem
            inventory.append([k,digest(z.read(k)),digest(f.read_bytes()),src,"presentation edited" if changed else "asset identical","unchanged numerical values"])
    with (qa/"display-changes.csv").open("w",encoding="utf-8",newline="") as out:
        w=csv.writer(out);w.writerow(["asset","round4_sha256","round5_sha256","source","asset_change","numerical_change"])
        w.writerows(inventory)
    write_json(qa/"protected-files.json",protected)
    include=[*root.glob("*.md"),paper]
    for folder in ("released_static","github_refresh_2026-12-01","full_update"):
        include.extend(p for p in (root/folder).rglob("*") if p.is_file() and "__pycache__" not in p.parts
                       and p.name not in {"review_pack.py","rq3_modes.tex"})
    for name in ("check_numbers.py","display-changes.csv","protected-files.json","round4-rebuild.json","round4-rebuild.log",
                 "reference-metadata.json","case_link_audit.json","check_case_links.py","numerical-checks.json","reference-notes.md"):
        include.append(qa/name)
    with zipfile.ZipFile(archive,"w",zipfile.ZIP_DEFLATED) as z:
        for p in sorted(include):z.write(p,p.relative_to(root).as_posix())
    with TemporaryDirectory(prefix="atlas-round5-") as work:
        with zipfile.ZipFile(archive) as z:
            assert z.testzip() is None
            z.extractall(work)
        check=Path(work)/"full_update/source"
        files={p.relative_to(check):digest(p.read_bytes()) for p in check.rglob("*")
               if p.is_file() and p.suffix in {".csv",".tex",".png",".pdf",".bib"}}
        with (qa/"rebuild.log").open("w",encoding="utf-8") as log:
            subprocess.run([sys.executable,"reproduce.py"],cwd=check,stdout=log,stderr=log,check=True)
            subprocess.run([sys.executable,str(Path(work)/"verification/check_numbers.py")],stdout=log,stderr=log,check=True)
        assert all(digest((check/k).read_bytes())==v for k,v in files.items())
        assert (qa/"numerical-checks.json").read_bytes()==(Path(work)/"verification/numerical-checks.json").read_bytes()
        log=(check/"build/main.log").read_text(errors="replace")
        assert all(s not in log for s in ("Overfull","undefined references","multiply defined","undefined citations"))
        with pymupdf.open(check/"build/main.pdf") as rebuilt,pymupdf.open(paper) as delivered:
            assert len(rebuilt)==len(delivered)==15
            assert all(a.get_pixmap().samples==b.get_pixmap().samples for a,b in zip(rebuilt,delivered))
            assert "??" not in "".join(page.get_text() for page in delivered)
    record=dict(archive=archive.name,command="python reproduce.py",environment=dict(python=platform.python_version(),system=platform.system(),
                matplotlib=matplotlib.__version__,numpy=numpy.__version__,latex=subprocess.check_output(["pdflatex","--version"],text=True).splitlines()[0]),
                exit_code=0,all_pages_pixel_equal=True,pages=15,tables=12,figures=6,references=len(entries),compared_files=len(files),
                protected_files=len(protected),pdf_sha256=digest(paper.read_bytes()))
    write_json(qa/"reproduction.json",record)
    with zipfile.ZipFile(archive,"a",zipfile.ZIP_DEFLATED) as z:
        for p in (qa/"reproduction.json",qa/"rebuild.log"):z.write(p,p.relative_to(root).as_posix())
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None and len(z.namelist())==len(set(z.namelist()))
        assert not any(k.startswith("independent_review/") for k in z.namelist())
        assert digest(z.read(paper.name))==record["pdf_sha256"]
    print(record)

if __name__=="__main__":
    assemble()

