"""Package frozen evidence, score it offline and compile the archived source."""
import csv
import json
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

import pilot

HERE = Path(__file__).resolve().parent


def archive(path, entries):
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as dest:
        for file, name in entries:
            dest.write(file, name)
    with zipfile.ZipFile(path) as source:
        assert source.testzip() is None


def main():
    cases = pilot.attribute_cases() + pilot.site_cases()
    design = json.loads((HERE / "design.json").read_text(encoding="utf8"))
    predictions = json.loads((HERE / "predictions.json").read_text(encoding="utf8"))
    assert len(cases) == len(predictions) == len(design["selection"]) == 23
    with (HERE / "packets.jsonl").open("w", encoding="utf8") as out:
        for case, result, selection in zip(cases, predictions, design["selection"]):
            assert [case["key"], case["sha"], pilot.digest(case["packet"])] == selection
            assert result["input_hash"] == pilot.digest(result["model"] + case["prompt"] + case["packet"])
            assert result["ref"] == case["ref"] and result["rules"] == case.get("rules")
            assert result == json.loads((HERE / "cache" / (result["input_hash"] + ".json")).read_text(encoding="utf8"))
            out.write(json.dumps({k: case[k] for k in ("task", "key", "sha", "packet")}, ensure_ascii=False) + "\n")
    evidence_files = ["README.md", "design.json", "packets.jsonl", "predictions.json",
                      "metrics.json", "label_changes.csv", "score.py", "pilot.py"]
    evidence_zip = HERE / "ATLAS_Round16_pilot_evidence.zip"
    archive(evidence_zip, [(HERE / name, name) for name in evidence_files])
    tex = HERE / "overleaf"
    src_zip = HERE / "ATLAS_Round16_Overleaf.zip"
    archive(src_zip, [(p, p.relative_to(tex).as_posix()) for p in sorted(tex.rglob("*")) if p.is_file()])
    with tempfile.TemporaryDirectory(prefix="atlas-round16-") as tmp:
        stage = Path(tmp)
        with zipfile.ZipFile(evidence_zip) as z:
            z.extractall(stage / "evidence")
        with zipfile.ZipFile(src_zip) as z:
            z.extractall(stage / "source")
        subprocess.run([sys.executable, "score.py"], cwd=stage / "evidence", check=True, stdout=subprocess.DEVNULL)
        for name in ("metrics.json", "label_changes.csv"):
            assert (HERE / name).read_bytes() == (stage / "evidence" / name).read_bytes()
        proc = subprocess.run(["latexmk", "-pdf", "-interaction=nonstopmode", "-halt-on-error", "main.tex"],
                              cwd=stage / "source", stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        if proc.returncode:
            raise RuntimeError(proc.stdout.decode(errors="replace")[-4000:])
        log = (stage / "source/main.log").read_text(encoding="utf8", errors="replace")
        assert not re.search(r"(?:Citation|Reference).*undefined|There were undefined|multiply defined", log, re.I)
        pdf = stage / "source/main.pdf"
        body = subprocess.check_output(["pdftotext", "-layout", str(pdf), "-"]).decode("utf8")
        metrics = json.loads((HERE / "metrics.json").read_text(encoding="utf8"))
        for label, field in (("Functional role", "function"), ("Deployment mode", "load"), ("Supplier", "supplier")):
            data = metrics["attributes"][field]
            cells = []
            for method in ("rules", "prediction"):
                block = data[method]
                cells.extend(["/".join(str(block[k]) for k in ("tp", "fp", "fn")), f'{100 * block["micro_f1"]:.1f}'])
            assert re.search(r"\s+".join(map(re.escape, [label] + cells)), body)
        assert "236,855" in body and "47,729" in body and "Which attributes benefit" in body
        shutil.copyfile(pdf, HERE / "ATLAS_Round16.pdf")
        print(f"Verified {len(cases)} decisions, all archived scores and PDF table cells.")
        print(f"PDF pages: {len(body.rstrip().split(chr(12)))}")
        print("Outputs:", src_zip.name, evidence_zip.name, "ATLAS_Round16.pdf")


if __name__ == "__main__":
    main()
