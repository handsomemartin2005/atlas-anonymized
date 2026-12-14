"""Rebuild the archived manuscript inputs in a fresh directory and compare each page."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import zipfile

import pymupdf

root = Path(__file__).resolve().parents[1]
qa = root / "verification"
archive = root / "ATLAS_Round10_replication.zip"
pdf_name = "ATLAS_Round10.pdf"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rebuild():
    with tempfile.TemporaryDirectory(prefix="atlas-verification-") as directory:
        clean = Path(directory)
        with zipfile.ZipFile(archive) as z:
            assert z.testzip() is None
            z.extractall(clean)
        source = clean / "full_update/source"
        assert not (source / "build").exists()
        env = os.environ.copy()
        env.update(HTTP_PROXY="http://127.0.0.1:9", HTTPS_PROXY="http://127.0.0.1:9", NO_PROXY="", PYTHONDONTWRITEBYTECODE="1")
        before = {p.relative_to(source): digest(p) for p in source.rglob("*") if p.is_file()}
        regenerated = [p for p in (source / "Tables").glob("*.tex") if p.stem in
                       {"role_mode_joint", "rq1_archived", "rq1_efficiency", "round9_cases", "round8_creation", "round8_turnover"}]
        assert len(regenerated) == 6
        for path in regenerated:
            path.unlink()
        commands = [["reproduce.py"], ["../../verification/check_numbers.py"],
                    ["../../verification/validate_round6.py"], ["../../verification/validate_round8.py"],
                    ["scripts/round9_cases.py", "--blob-dir", "../../verification/pinned"]]
        with (qa / "clean-rebuild.log").open("w", encoding="utf8") as log:
            for args in commands:
                subprocess.run([sys.executable, *args], cwd=source, env=env, stdout=log, stderr=subprocess.STDOUT, check=True)
        for path, sha in before.items():
            assert digest(source / path) == sha, path
        rebuilt = source / "build/main.pdf"
        original = clean / pdf_name
        assert digest(original) == digest(root / pdf_name)
        with pymupdf.open(original) as a, pymupdf.open(rebuilt) as b:
            assert len(a) == len(b)
            for x, y in zip(a, b):
                assert x.get_pixmap().samples == y.get_pixmap().samples
                assert x.get_text() == y.get_text()
                assert [(l.get("uri"), l.get("page")) for l in x.get_links()] == [(l.get("uri"), l.get("page")) for l in y.get_links()]
            pages = len(a)
        texlog = (source / "build/main.log").read_text(encoding="utf8", errors="replace")
        assert not re.search(r"Overfull|undefined references|multiply defined|undefined citations", texlog, re.I)
        result = dict(exit_codes=[0]*len(commands), commands=commands, pages=pages, identical_page_rasters_text_links=True,
                      source_files_verified=len(before), regenerated_tables=[p.stem for p in regenerated],
                      submitted_sha256=digest(original), rebuilt_sha256=digest(rebuilt),
                      underfull_hbox=texlog.count(r"Underfull \hbox"), underfull_vbox=texlog.count(r"Underfull \vbox"))
        print(json.dumps(result, indent=2))
        (qa / "round10-clean.json").write_text(json.dumps(result, indent=2)+"\n", encoding="utf8")


if __name__ == "__main__":
    rebuild()
