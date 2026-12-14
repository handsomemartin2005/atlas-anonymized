"""Build and replay the distribution without the blob caches or network collectors."""
from pathlib import Path
from tempfile import TemporaryDirectory
import zipfile,hashlib,json,subprocess,sys,shutil
import pymupdf
from validate_round6 import validate
root=Path(__file__).resolve().parents[1];qa=root/"verification";source=root/"full_update/source"
paper=root/"ATLAS_Round6.pdf"; archive=root/"ATLAS_Round6_replication.zip"
digest=lambda b:hashlib.sha256(b).hexdigest()

def run():
    report=validate()
    with (qa/"build.log").open("w",encoding="utf8") as log:
        subprocess.run([sys.executable,"reproduce.py","--outdir",str(qa/"build")],cwd=source,check=True,stdout=log,stderr=log)
    shutil.copyfile(qa/"build/main.pdf",paper)
    with zipfile.ZipFile(root.parent/"round5_2026-12-02/ATLAS_Round5_replication.zip") as old:
        protected=[n for n in old.namelist() if n.startswith(("released_static/","full_update/source/Figures/")) or
                   n.startswith("full_update/source/Data/") and n.endswith(".csv")]
        for n in protected:assert old.read(n)==(root/n).read_bytes(),n
    include=[*root.glob("*.md"),paper]
    for folder in ("released_static","full_update","github_refresh_2026-12-01"):
        include += [p for p in (root/folder).rglob("*") if p.is_file() and "__pycache__" not in p.parts and p.name!="rq3_modes.tex"]
    include += [qa/name for name in ("check_numbers.py","validate_round6.py","reference-metadata.json","reference-notes.md",
                                     "case_link_audit.json","check_case_links.py","glances_sources.py")]
    with zipfile.ZipFile(archive,"w",zipfile.ZIP_DEFLATED) as z:
        for p in sorted(include):z.write(p,p.relative_to(root).as_posix())
    with TemporaryDirectory(prefix="atlas-round6-") as tmp:
        with zipfile.ZipFile(archive) as z:assert z.testzip() is None;z.extractall(tmp)
        s=Path(tmp)/"full_update/source"
        expected={p.relative_to(s):digest(p.read_bytes()) for p in s.rglob("*") if p.suffix in (".csv",".tex",".pdf",".png",".bib",".svg")}
        with (qa/"rebuild.log").open("w",encoding="utf8") as log:
            subprocess.run([sys.executable,"reproduce.py"],cwd=s,check=True,stdout=log,stderr=log)
            for script in ("check_numbers.py","validate_round6.py"):
                subprocess.run([sys.executable,str(Path(tmp)/"verification"/script)],check=True,stdout=log,stderr=log)
        assert all(digest((s/n).read_bytes())==v for n,v in expected.items())
        log=(s/"build/main.log").read_text(errors="replace")
        assert not any(t in log for t in ("Overfull","undefined references","multiply defined","undefined citations"))
        with pymupdf.open(s/"build/main.pdf") as a,pymupdf.open(paper) as b:
            assert len(a)==len(b) and all(x.get_pixmap().samples==y.get_pixmap().samples for x,y in zip(a,b))
            report.update(pages=len(b),command="python reproduce.py",files_compared=len(expected),all_pages_pixel_equal=True,
                          protected_round5_assets=len(protected),python=sys.version.split()[0],pdf_sha256=digest(paper.read_bytes()))
    (qa/"reproduction.json").write_text(json.dumps(report,indent=2),encoding="utf8")
    with zipfile.ZipFile(archive,"a",zipfile.ZIP_DEFLATED) as z:
        for f in (qa/"rebuild.log",qa/"reproduction.json"):z.write(f,f.relative_to(root).as_posix())
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None and len(z.namelist())==len(set(z.namelist()))
        assert all("independent_review/" not in k for k in z.namelist())
    print(report)
if __name__=="__main__":run()

