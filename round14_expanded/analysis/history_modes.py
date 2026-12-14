"""Apply the released quarterly mode calculation and plotting functions to the expanded panel."""
from common import *
from display import figdir, TEX
sys.path.insert(0,str(BASE/"full_update/source/scripts"))
import plot_results as plot

rows = read(DATA/"historical_repo_observations.csv") + read(OUT/"additional_history.csv")
times = read(DATA/"rq4_timepoints.csv")
quarter = plot.quarter
latest = {quarter(row["date"]):row for row in sorted(times,key=lambda r:r["date"])}
first = {}
active = Counter()
for row in rows:
    if row["state"] == "observed":
        for mode in plot.labs(row["load"]):
            key = row["repo_id"], mode
            first[key] = min(first.get(key,row["date"]), row["date"])
            if row["date"]==history.STAMP: active[mode]+=1
additions,new = Counter(),Counter()
for (rid,mode),day in first.items():
    q=quarter(day)
    additions[q,mode]+=1
    new[q,mode]+=quarter(frame[rid]["created_at"])==q
cum=Counter()
records=[]
for q,cutoff in latest.items():
    for mode in plot.MODES:
        n=additions[q,mode]
        cum[mode]+=n
        records.append(dict(quarter=q,cutoff=cutoff["date"],mode=mode,added=n,cumulative=cum[mode],new_repo=new[q,mode],existing_repo=n-new[q,mode]))
save("expanded_mode_quarters.csv",records)
def save_plot(fig,stem):
    for ext in ("pdf","png"):
        fig.savefig(figdir/(stem+"."+ext),dpi=plot.DPI)
    plot.plt.close(fig)
plot.save=save_plot
plot.deployment(latest,records)
totals={"ModePairTotal":len(first),"ModePairNew":new.total(),"ModePairExisting":len(first)-new.total()}
(TEX/"support/mode_pair_numbers.tex").write_text("\n".join(rf"\newcommand{{\{key}}}{{{value:,}}}" for key,value in totals.items())+"\n",encoding="utf8")
print(totals,active)

