"""Recompute all December and second-round aggregates, figures and the manuscript."""
import argparse
from pathlib import Path
import subprocess
import sys

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--outdir",type=Path,default=Path("build"))
    args=parser.parse_args()
    root=Path(__file__).resolve().parent
    build=args.outdir.resolve()
    build.mkdir(parents=True,exist_ok=True)
    for stem in ("update_screening","update_implementation","refresh_results","round2_results","audit_results","round5_results","round2_figures","round6_results","round7_benchmark","round8_history","round9_cases"):
        subprocess.run([sys.executable,str(root/"scripts"/(stem+".py"))],cwd=root,check=True)
    subprocess.run(["latexmk","-pdf","-interaction=nonstopmode","-halt-on-error",f"-outdir={build.as_posix()}","main.tex"],cwd=root,check=True)
    print(build/"main.pdf")
