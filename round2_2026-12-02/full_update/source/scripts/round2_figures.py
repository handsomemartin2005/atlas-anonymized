"""Plot manuscript Figures 2 through 6 with the December colour palette and typeface."""
from collections import Counter
import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap
from matplotlib.font_manager import findfont, FontProperties
from pathlib import Path
import numpy as np
from refresh_results import ROOT, read
from plot_results import VENDOR_NAMES, VENDOR_COLORS, LANGUAGES, LANG_COLORS, ROLES, ROLE_NAMES, quarter_counts, deployment, save

def composition():
    repos=read("repository_screening.csv");impl=read("implementation_by_repo.csv")
    stages=[Counter(r["query_language"] for r in repos),Counter(r["language"] for r in impl),
            Counter(r["language"] for r in impl if int(r["manifest_read"])+int(r["code_read"])>0),
            Counter(r["language"] for r in impl if r["any_marker"]=="1")]
    fig,ax=plt.subplots(figsize=(6.5,2.3));fig.subplots_adjust(left=.20,right=.96,bottom=.25,top=.97)
    y=np.arange(4); left=np.zeros(4)
    for lang,c in zip(LANGUAGES,LANG_COLORS):
        val=[100*stage[lang]/stage.total() for stage in stages]
        ax.barh(y,val,left=left,color=c,height=.61,edgecolor="white",linewidth=.75,label=lang)
        for i,v in enumerate(val):
            if v>5:ax.text(left[i]+v/2,i,f"{stages[i][lang]:,}",ha="center",va="center",size=10)
        left+=val
    ax.set_yticks(y,[f"{k}\n(n = {v.total():,})" for k,v in zip(["Eligible","Candidates","With files","With markers"],stages)],fontsize=9.5)
    ax.invert_yaxis();ax.set_xlim(0,100);ax.set_xticks([0,25,50,75,100],["0%","25%","50%","75%","100%"])
    ax.legend(loc="upper center",bbox_to_anchor=(.5,-.13),ncol=3,frameon=False);save(fig,"composition_round2")

def heatmap():
    data={(r["group"],r["label"]):r for r in read("rq2_rq3_attributes.csv") if r["attribute"]=="function"}
    counts=np.array([[int(data[lang,k]["implementation_files"]) for k in ROLES] for lang in LANGUAGES])
    n=[int(data[lang,ROLES[0]]["n"]) for lang in LANGUAGES]
    fig,ax=plt.subplots(figsize=(6.7,1.9));fig.subplots_adjust(left=.16,right=.94,bottom=.24,top=.91)
    cm=ListedColormap(Path(__file__).with_name("heatmap_palette.txt").read_text().splitlines())
    img=ax.imshow(100*counts/np.array(n)[:,None],vmin=0,vmax=100,cmap=cm,aspect="auto")
    for (i,j),v in np.ndenumerate(counts):ax.text(j,i,str(v),ha="center",va="center",color="white" if v/n[i]>.65 else "black")
    ax.set_xticks(range(len(ROLES)),ROLE_NAMES);ax.set_yticks(range(3),[f"{l} ({v:,})" for l,v in zip(LANGUAGES,n)])
    cb=fig.colorbar(img,ax=ax,pad=.015,fraction=.035,ticks=[0,50,100]);cb.ax.set_yticklabels(["0%","50%","100%"])
    save(fig,"roles_round2")

def suppliers():
    rows=sorted((r for r in read("rq2_rq3_attributes.csv") if r["attribute"]=="supplier" and r["group"]=="All"),key=lambda r:-int(r["all_files"]))
    fig,ax=plt.subplots(figsize=(6,3.3));fig.subplots_adjust(left=.16,right=.96,top=.98,bottom=.28)
    for i,r in enumerate(rows):
        c=VENDOR_COLORS[r["label"]];a,b=(int(r[k]) for k in ("all_files","implementation_files"))
        ax.barh(i,a,.66,facecolor=c,alpha=.40);ax.barh(i,b,.28,color=c)
        ax.text(a+5,i,f"{b} / {a}",va="center",size=10)
    ax.set_yticks(range(8),[VENDOR_NAMES[r["label"]] for r in rows]);ax.invert_yaxis();ax.set_xlim(0,570)
    ax.set_xlabel("Repositories");ax.grid(axis="x",lw=.45,color="#dddddd");ax.set_axisbelow(True)
    rows=read("context_calls.csv")
    openai={r["repo_id"] for r in rows if r["interface"]=="OpenAI"}
    changed={r["repo_id"] for r in rows if r["interface"]=="OpenAI" and r["endpoint"]=="override_or_forwarded_options"}
    fig.text(.54,.035,f"OpenAI-interface code paths: {len(changed)} of {len(openai)} projects pass endpoint/transport options.\nServing entity unresolved from the constructor alone.",ha="center",va="bottom",fontsize=9)
    save(fig,"suppliers_round2")

def hhi(latest):
    q=list(latest);x=np.arange(len(q))
    fig,(ax,den)=plt.subplots(2,1,figsize=(6.5,2.9),sharex=True,gridspec_kw={"height_ratios":[3,1.2],"hspace":.07})
    fig.subplots_adjust(left=.10,right=.98,top=.96,bottom=.19)
    y=[float(r["hhi"]) for r in latest.values()]
    ax.plot(x,y,"o-",color="#1F77B4",lw=1.7,ms=4,label="Herfindahl-Hirschman Index")
    ax.set_ylabel("Index value",weight="bold");ax.legend(loc="upper right",fontsize=9)
    for field,c,label,style in [("supplier_repos","#5878B0","Repositories","-"),("supplier_pairs","#7C9559","Associations","--")]:
        den.plot(x,[int(r[field]) for r in latest.values()],ls=style,color=c,lw=1.4,label=label)
    den.set_ylabel("Count");den.legend(loc="upper left",ncol=2,fontsize=8,handlelength=1.7,borderpad=.2)
    tick=list(range(0,18,2))+[19];den.set_xticks(tick,[q[i].replace("-","") for i in tick],rotation=32,ha="right")
    for a in (ax,den):a.grid(axis="y",color="#dedede",lw=.45)
    save(fig,"hhi_round2")

if __name__=="__main__":
    findfont(FontProperties(family="Times New Roman"),fallback_to_default=False)
    mpl.rcParams.update({"font.family":"Times New Roman","pdf.fonttype":42,"font.size":10,"hatch.linewidth":.72})
    composition();heatmap();suppliers()
    latest,records=quarter_counts();deployment(latest,records);hhi(latest)
