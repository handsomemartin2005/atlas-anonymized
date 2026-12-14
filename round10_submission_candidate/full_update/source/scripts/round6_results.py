"""Produce the route partition, common-support comparison and their manuscript displays."""
from collections import Counter, defaultdict
from pathlib import Path
import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
from refresh_results import ROOT, read, write
from plot_results import save
from round6_history import historical_support

from architecture_summary import tally

def display(series):
    mpl.rcParams.update({"font.family":"Times New Roman","pdf.fonttype":42,"font.size":10})
    fig,ax=plt.subplots(figsize=(6.5,2.7))
    fig.subplots_adjust(left=.10,right=.97,bottom=.23,top=.76)
    groups=[
      ("all December cohort","All identifiable","#1F77B4","o","-"),
      ("supplier-positive at year-end endpoints","Both year-end dates","#7C9559","s","--"),
      ("supplier-positive at every 2023-26 quarter","All 16 quarters","#5878B0","^",":")]
    dates=sorted({r["date"] for r in series if r["quarter_observation"] and r["date"]>="2023-03-31"})
    for name,legend,color,marker,style in groups:
        values=[r for r in series if r["population"]==name and r["date"] in dates]
        ax.plot([dates.index(r["date"]) for r in values],[r["hhi"] for r in values],color=color,
                linewidth=1.6,marker=marker,markersize=3.5,linestyle=style,label=legend)
    ticks=[0,3,7,11,15]
    ax.set_xticks(ticks,["2023 Q1","2023 Q4","2024 Q4","2025 Q4","2026 Q4*"])
    ax.set_ylabel("Supplier HHI")
    ax.set_ylim(.27,1.045)
    ax.grid(axis="y",color="#dedede",lw=.45)
    ax.legend(loc="lower center",bbox_to_anchor=(.5,1.02),ncol=3,frameon=False,fontsize=9)
    save(fig,"hhi_common_support")


if __name__=="__main__":
    tally()
    series=historical_support()
    display(series)


