"""Build the distribution and run its ordinary offline entry point in a fresh directory."""
import csv,hashlib,json,re,shutil,subprocess,sys,tempfile,zipfile
from pathlib import Path
import pymupdf
from PIL import Image
root=Path(__file__).resolve().parents[1];qa=root/"verification";source=root/"full_update/source"
paper=root/"ATLAS_Round4.pdf";bundle=root/"ATLAS_Round4_replication.zip"
build=qa/"build";shutil.copyfile(build/"main.pdf",paper)
names={"overview","composition_round2","roles_round2","suppliers_round2","hhi_round2"}
names.update(["RQ4_loadmode_cumulative_repositories","RQ4_loadmode_quarterly_repository_additions"])
assert len(names)==7
include=[root/"README.md",root/"REVISION.md",root/"EVIDENCE.md",paper,qa/"baseline_sha256.txt",qa/"round3_archive_audit.json",qa/"case_link_audit.json",qa/"check_round3.py",qa/"check_case_links.py"]
for folder in ("released_static","github_refresh_2026-12-01","full_update","independent_review"):
    for p in (root/folder).rglob("*"):
        if not p.is_file() or "__pycache__" in p.parts:continue
        if p.parent==source/"Figures" and p.stem not in names:continue
        if p.parent==source/"Tex" and p.name=="methodology.tex":continue
        if p.name=="rq3_modes.tex":continue
        include.append(p)
with zipfile.ZipFile(bundle,"w",zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    for p in sorted(include):z.write(p,p.relative_to(root).as_posix())
with tempfile.TemporaryDirectory(prefix="atlas-round4-check-") as tmp:
    temp=Path(tmp)
    with zipfile.ZipFile(bundle) as z:
        assert z.testzip() is None
        z.extractall(temp)
    s=temp/"full_update/source"
    expected={p.relative_to(s):hashlib.sha256(p.read_bytes()).digest() for p in s.rglob("*")
              if p.is_file() and p.suffix in {".tex",".csv",".pdf",".png"}}
    with (qa/"archive_reproduction.log").open("w",encoding="utf-8") as log:
        subprocess.run([sys.executable,"reproduce.py"],cwd=s,stdout=log,stderr=log,check=True)
    for p,h in expected.items():assert hashlib.sha256((s/p).read_bytes()).digest()==h,p
    with pymupdf.open(s/"build/main.pdf") as new,pymupdf.open(paper) as old:
        assert len(new)==len(old)
        for i in range(len(old)):
            assert new[i].get_pixmap().samples==old[i].get_pixmap().samples,i+1
    lt=(s/"build/main.log").read_text(errors="replace")
    assert not any(token in lt for token in ("undefined references","Overfull","multiply defined"))
with pymupdf.open(paper) as d:
    text="\n".join(p.get_text() for p in d)
    assert all(term not in text for term in ("??","Please enter","TODO","example.com"))
    aux=(build/"main.aux").read_text()
    labels=[(k,n,pg) for k,n,pg in re.findall(r"\\newlabel\{([^}]+)\}\{\{([^}]+)\}\{(\d+)\}",aux) if k.startswith(("tab:","fig:")) and "@" not in k]
    for kind,n in [("tab",12),("fig",6)]:assert sorted(int(v) for k,v,pg in labels if k.startswith(kind+":"))==list(range(1,n+1))
    sheet=Image.new("RGB",(1200,435*((len(d)+3)//4)),"#eeeeee")
    for i,page in enumerate(d):
        pm=page.get_pixmap(matrix=pymupdf.Matrix(.49,.49));sheet.paste(Image.frombytes("RGB",(pm.width,pm.height),pm.samples),((i%4)*300,(i//4)*435))
    sheet.save(qa/"final-pages.png")
    summary=dict(pages=len(d),tables=12,figures=6,labels=labels,unchanged_recomputed_inputs_and_outputs=len(expected),archive_entries=len(include),all_pages_pixel_equal=True,pdf_sha256=hashlib.sha256(paper.read_bytes()).hexdigest(),zip_sha256=hashlib.sha256(bundle.read_bytes()).hexdigest())
(qa/"final-checks.json").write_text(json.dumps(summary,indent=2))
print(summary["pages"],"pages;",len(expected),"files checked;",len(include),"ZIP entries")

record=dict(command="python reproduce.py",input="freshly extracted ATLAS_Round4_replication.zip",exit_code=0, pages=summary["pages"],tables=12,figures=6,compared_files=len(expected),all_pages_pixel_equal=True,pdf_sha256=summary["pdf_sha256"])
(qa/"reproduction.json").write_text(json.dumps(record,indent=2))
with zipfile.ZipFile(bundle,"a",zipfile.ZIP_DEFLATED) as z:
    z.write(qa/"reproduction.json","verification/reproduction.json")
with zipfile.ZipFile(bundle) as z:
    assert z.testzip() is None and z.read("verification/reproduction.json")== (qa/"reproduction.json").read_bytes()
    summary["archive_entries"]=len(z.namelist())
summary["zip_sha256"]=hashlib.sha256(bundle.read_bytes()).hexdigest()
(qa/"final-checks.json").write_text(json.dumps(summary,indent=2))
