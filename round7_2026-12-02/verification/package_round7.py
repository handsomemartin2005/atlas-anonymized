"""Verify the Round7 release and rebuild it in a new directory."""
import csv
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED

import pymupdf

ROOT = Path(__file__).resolve().parents[1]
QA = ROOT/"verification"
SOURCE = ROOT/"full_update/source"
OLD = ROOT.parent/"round6_2026-12-02/ATLAS_Round6_replication.zip"
PAPER = ROOT/"ATLAS_Round7.pdf"
ARCHIVE = ROOT/"ATLAS_Round7_replication.zip"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rebuild(root, outdir, log):
    source = root/"full_update/source"
    with log.open("w",encoding="utf8") as fh:
        for args in ([sys.executable,"reproduce.py","--outdir",str(outdir)],
                     [sys.executable,str(root/"verification/check_numbers.py")],
                     [sys.executable,str(root/"verification/validate_round6.py")]):
            subprocess.run(args,cwd=source,stdout=fh,stderr=subprocess.STDOUT,check=True)
    texlog = (outdir/"main.log").read_text(encoding="utf8",errors="replace")
    assert not any(t in texlog for t in ("Overfull","undefined references","multiply defined","undefined citations"))


def attest(production_source):
    old = ZipFile(OLD)
    protected = [n for n in old.namelist() if n.startswith(("released_static/","full_update/source/Figures/","full_update/source/Data/"))]
    for n in protected:
        assert old.read(n)==(ROOT/n).read_bytes(), n
    marker = r"\subsection{RQ2."
    name = "full_update/source/Tex/empirical.tex"
    assert old.read(name).decode().split(marker,1)[1].splitlines()==(ROOT/name).read_text(encoding="utf8").split(marker,1)[1].splitlines()
    assert old.read("full_update/source/Tex/appendix.tex")==(SOURCE/"Tex/appendix.tex").read_bytes()
    with ZipFile(production_source) as submission:
        assert submission.read("Figures/overview.svg")==(SOURCE/"Figures/overview.svg").read_bytes()
    return len(protected)


def collect():
    files=[*ROOT.glob("*.md"),PAPER]
    for name in ("full_update","github_refresh_2026-12-01","released_static"):
        for p in (ROOT/name).rglob("*"):
            if p.is_file() and "__pycache__" not in p.parts and p.name!="rq3_modes.tex":
                files.append(p)
    files.extend(QA/n for n in ("check_numbers.py","validate_round6.py","reference-metadata.json",
                                "reference-notes.md","case_link_audit.json","check_case_links.py","glances_sources.py"))
    return sorted(files)


def package(submission):
    rebuild(ROOT,QA/"build",QA/"build.log")
    shutil.copyfile(QA/"build/main.pdf",PAPER)
    protected=attest(submission)
    with TemporaryDirectory(prefix="atlas-round7-") as tmp:
        temp=Path(tmp)
        staged=temp/"staging.zip"
        with ZipFile(staged,"w",ZIP_DEFLATED) as z:
            for p in collect():
                z.write(p,p.relative_to(ROOT).as_posix())
        sandbox=temp/"unpacked"
        with ZipFile(staged) as z:
            assert z.testzip() is None
            z.extractall(sandbox)
        source=sandbox/"full_update/source"
        observed={p.relative_to(source):digest(p) for p in source.rglob("*") if p.is_file()}
        rebuild(sandbox,source/"build",QA/"rebuild.log")
        assert all(digest(source/n)==h for n,h in observed.items())
        with pymupdf.open(source/"build/main.pdf") as a,pymupdf.open(PAPER) as b:
            assert len(a)==len(b) and all(x.get_pixmap().samples==y.get_pixmap().samples for x,y in zip(a,b))
            text=" ".join(p.get_text() for p in b)
            assert "Effectiveness and Efficiency of ATLAS" in text
            pages=len(b)
        report=dict(command="python reproduce.py",pages=pages,all_pages_pixel_equal=True,
                    source_files_verified=len(observed),round6_protected_files_byte_identical=protected,
                    round6_rq2_to_rq4_text_identical=True,round6_appendix_byte_identical=True,
                    submitted_figure1_svg_byte_identical=True,figure1_pdf_sha256=digest(SOURCE/"Figures/overview.pdf"),
                    pdf_sha256=digest(PAPER),python=sys.version.split()[0],fresh_inference_calls=0)
        (QA/"reproduction.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf8")
        with ZipFile(staged,"a",ZIP_DEFLATED) as z:
            for p in (QA/"reproduction.json",):
                z.write(p,p.relative_to(ROOT).as_posix())
        with ZipFile(staged) as z:
            assert z.testzip() is None and len(z.namelist())==len(set(z.namelist()))
            assert hashlib.sha256(z.read(PAPER.name)).hexdigest()==digest(PAPER)
            assert not any("independent_review/" in n or "Round6.pdf" in n for n in z.namelist())
        shutil.copyfile(staged,ARCHIVE.with_suffix(".tmp"))
        os.replace(ARCHIVE.with_suffix(".tmp"),ARCHIVE)
    print(json.dumps(report,indent=2))


if __name__=="__main__":
    package(Path(sys.argv[1]))

