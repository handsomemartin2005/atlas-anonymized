"""Redraw the two published mode panels using their saved counts and half-year tick labels."""
from pathlib import Path
import csv
import sys
from matplotlib import pyplot as plt
out = Path(__file__).resolve().parent
source = (Path(sys.argv[1]).resolve() if len(sys.argv)>1 else out.parents[1]/"round10_submission_candidate")/"full_update/source"
figures = Path(sys.argv[2]).resolve() if len(sys.argv)>2 else out.parent/"overleaf/figures"
sys.path.insert(0,str(source/"scripts"))
import plot_results as plot
with (source/"Data/rq4_quarterly_first_observations.csv").open(encoding="utf-8-sig") as f:
    records=list(csv.DictReader(f))
for r in records:
    for k in ("added","cumulative","new_repo","existing_repo"):
        r[k]=int(r[k])
quarters=list(dict.fromkeys(r["quarter"] for r in records))
def save(fig, stem):
    ax=fig.axes[0]
    shown=[i for i,q in enumerate(quarters) if q.endswith("Q1") or q.endswith("Q3") and i<len(quarters)-2]
    shown=sorted({*shown,len(quarters)-1})
    labels=[quarters[i]+("*" if i==0 else "†" if i==len(quarters)-1 else "") for i in shown]
    ax.set_xticks(shown,labels,rotation=25,ha="right")
    figures.mkdir(parents=True,exist_ok=True)
    fig.savefig(figures/(stem+".pdf"),metadata={"CreationDate":None,"ModDate":None})
    fig.savefig(figures/(stem+".png"),dpi=plot.DPI)
    plt.close(fig)
plot.save=save
plot.deployment(quarters,records)
