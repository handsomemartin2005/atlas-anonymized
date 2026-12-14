from display import table, exportfig, plt
from common import *
from datetime import date

series = read(OUT/"expanded_history_series.csv")
rows = read(DATA/"historical_repo_observations.csv") + read(OUT/"additional_history.csv")
days = sorted({r["date"] for r in rows})
start, end = "2023-12-31", days[-1]
by_repo = defaultdict(dict)
for r in rows:
    by_repo[r["repo_id"]][r["date"]] = r
def suppliers(r):
    return set(filter(None,r["supplier"].split("|")))
def date_counts(ids,day):
    return Counter(label for rid in ids for label in suppliers(by_repo[rid][day]))
def hhi(c):
    return sum((n/c.total())**2 for n in c.values()) if c else float("nan")
pers = [rid for rid,v in by_repo.items() if v[start]["supplier"] and v[end]["supplier"]]
quarter = [d for d in days if d >= "2023-03-31" and d!="2026-05-31"]
every = [rid for rid,v in by_repo.items() if all(v[d]["supplier"] for d in quarter)]
labels=["Retained at both dates","Gain in a later-created repository","Gain in an older repository","Baseline pair absent at endpoint"]
groups = {s:[Counter(),Counter()] for s in labels}
age = defaultdict(list)
late = Counter()
for rid,v in by_repo.items():
    a,b = suppliers(v[start]),suppliers(v[end])
    year=frame[rid]["created_at"][:4]
    age[max("2023",year)].append(rid)
    for i in range(2): groups[labels[0]][i].update(a&b)
    groups[labels[1 if year>"2023" else 2]][1].update(b-a)
    if year>"2023":late.update(b-a)
    groups[labels[3]][0].update(a-b)
ca,cb = [date_counts(by_repo,d) for d in (start,end)]
all_labels=ca.keys()|cb.keys()
def contribution(x,y):
    a,b=ca.total(),cb.total()
    change = y.total()-x.total()
    return sum((ca[j]/a+cb[j]/b)*(y[j]-x[j]-(ca[j]/a+cb[j]/b)*change/2) for j in all_labels)/((a+b)/2)
turn=[]
for name,(x,y) in groups.items():
    turn.append([name,x.total(),y.total(),f"{contribution(x,y):.3f}"])
turn.append(["All observed pairs",ca.total(),cb.total(),f"{hhi(cb)-hhi(ca):.3f}"])
table("round8_turnover.tex",turn)
first=[]
for year,ids in sorted(age.items()):
    hits=[suppliers(next((by_repo[r][d] for d in days if by_repo[r][d]["supplier"]),{"supplier":""})) for r in ids]
    counts=Counter(l for s in hits for l in s)
    n=counts["openai"];tot=counts.total()
    first.append(["Through 2023" if year=="2023" else year,len(ids),sum(map(bool,hits)),tot,len(counts),fr"{n}/{tot} ({100*n/tot:.1f}\%)"])
    print(year,counts)
table("round8_creation.tex",first)
print("turnover",turn,"first",first,"late",late,"pers",len(pers),"every",len(every))
save("supplier_turnover.csv",[dict(group=row[0],baseline=row[1],endpoint=row[2],hhi_delta=row[3]) for row in turn])
save("supplier_first_observation.csv",[dict(created=row[0],repositories=row[1],identified=row[2],pairs=row[3],labels=row[4],openai=row[5].replace("\\","")) for row in first])
plt.rcParams.update({"font.size":9,"pdf.fonttype":42,"axes.spines.right":False,"axes.spines.top":False})
dates=[date.fromisoformat(d) for d in days]
f,(top,btm)=plt.subplots(2,1,figsize=(6.8,3.2),sharex=True,layout="constrained")
top.plot(dates,[float(r["hhi"]) for r in series],".-",color="#235e82");top.set_ylabel("Supplier HHI");top.set_ylim(0,1.04)
for k,l,c in [("pairs","Repository–supplier pairs","#a9482b"),("repositories","Repositories","#235e82")]:
    btm.plot(dates,[int(r[k]) for r in series],".-",label=l,color=c)
btm.legend(frameon=False,loc="upper left",fontsize=8);btm.set_ylabel("Count")
exportfig(f,"hhi_round2")
f,ax=plt.subplots(figsize=(6.8,2.7),layout="constrained")
for ids,ds,l,c in [(by_repo,days,"All repositories","#235e82"),(pers,[d for d in days if d>=start],f"Both endpoints (n = {len(pers)})","#a9482b"),(every,quarter,f"All 16 quarters (n = {len(every)})","#508665")]:
    ax.plot([date.fromisoformat(d) for d in ds],[hhi(date_counts(ids,d)) for d in ds],".-",label=l,color=c)
ax.set_ylabel("Supplier HHI");ax.set_ylim(.25,1.05);ax.legend(loc="lower left",frameon=False,fontsize=8)
exportfig(f,"hhi_common_support")
print("every range", [(d,hhi(date_counts(every,d))) for d in [quarter[0],quarter[-1]]])

