from common import *
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
TEX=OUT.parent/"overleaf"
figdir=TEX/"figures"; tables=TEX/"tables"
attrs=read(OUT/"expanded_attributes.csv")
idx=read(DATA/"attribute_file_index.csv")+read(OUT/"additional_attribute_index.csv")
langs=["Python","Java","C++"]
modes=["cloud_api","separate_model_runtime","bundled_model_runtime","configurable_backend"]
roles=["text_generation","translation_summarization_extraction","training_finetuning_distillation","inference_serving_acceleration","agent_automation_tool_use","retrieval_and_embedding","image_recognition_detection","image_generation_editing"]
short=["Text generation","Translation/summary","Training/tuning","Inference/serving","Agent/tools","Retrieval/embedding","Image recognition","Image generation"]
def labels(r,k):return set(filter(None,r[k].split("|")))
def count(rows,k,v):return sum(v in labels(r,k) for r in rows)
def table(file,records):
    p=tables/file
    txt=p.read_text()
    start=txt.index(r"\midrule")+len(r"\midrule");end=txt.index(r"\bottomrule",start)
    txt=txt[:start]+"\n"+"".join(" & ".join(map(str,r))+r" \\"+"\n" for r in records)+txt[end:]
    p.write_text(txt,encoding="utf8")
def exportfig(f,name):
    for ext in ["png","pdf"]: f.savefig(figdir/(name+"."+ext),bbox_inches="tight",dpi=180)
    plt.close(f)
def mode_row(name,rows):return [name,len(rows)]+[count(rows,"load_nonreadme",m) for m in modes]+[sum(not r["load_nonreadme"] for r in rows)]
def plot():
    assert len(attrs)==len({r["repo_id"] for r in attrs})==1391
    allrows=[]
    for item in read(DATA/"rq2_rq3_attributes.csv"):
        rs=[r for r in attrs if item["group"] in {"All",r["language"]}]
        k=item["attribute"];l=item["label"]
        allrows.append(dict(attribute=k,group=item["group"],label=l,n=len(rs),all_files=count(rs,k,l),implementation_files=count(rs,k+"_nonreadme",l)))
    save("rq2_rq3_attributes.csv",allrows)
    role_rows=[mode_row(n,[r for r in attrs if k in labels(r,"function_nonreadme")]) for n,k in zip(short,roles)]
    table("role_mode_joint.tex",role_rows)
    strategy=[mode_row(n,[r for r in attrs if min(len(labels(r,"supplier_nonreadme")),2)==i]) for i,n in enumerate(["No label","One label","Multiple labels"])]
    table("strategy_modes.tex",strategy)
    mode_rows=[[n,count(attrs,"load",m),count(attrs,"load_nonreadme",m)] for n,m in zip(["API access","Runtime/loading","Bundling","Backend configuration"],modes)]
    table("rq3_modes.tex",mode_rows)
    grouped={lang:[r for r in attrs if r["language"]==lang] for lang in langs}
    table("rq2_languages.tex",[[n]+[count(grouped[lang],"function",roles[i]) for lang in langs] for i,n in [(0,"Text generation"),(3,"Inference / serving"),(4,"Agent / tools"),(1,"Translation / summary"),(5,"Retrieval / embeddings")]])
    plt.rcParams.update({"font.size":9,"pdf.fonttype":42,"axes.spines.right":False,"axes.spines.top":False})
    parts=np.array([[10089,2299,2911],[8216,1461,2050],[1243,10,5],[1243,67,59],[1243,82,66]])
    f,ax=plt.subplots(figsize=(7.2,2.45));ys=np.arange(len(parts));left=np.zeros(len(parts))
    for lang,col,values in zip(langs,["#c8d8e3","#2f729c","#a74c2c"],parts.T):
        val=100*values/parts.sum(axis=1)
        ax.barh(ys,val,left=left,height=.62,label=lang,color=col);left+=val
    ax.set_yticks(ys,["Search frame  (15,299)","Initial candidates  (11,727)","Shallow markers  (1,258)","Expanded markers  (1,369)","Expanded cohort  (1,391)"]);ax.invert_yaxis()
    ax.set(xlim=(0,100),xlabel="Share of repositories (%)");ax.legend(loc="upper center",bbox_to_anchor=(.51,1.23),ncol=3,frameon=False)
    exportfig(f,"composition_round2")
    nums=np.array([[count(grouped[l],"function_nonreadme",k) for k in roles] for l in langs])
    rates=nums*100/np.array([len(grouped[l]) for l in langs])[:,None]
    f,ax=plt.subplots(figsize=(7.4,2.35));im=ax.imshow(rates,vmin=0,vmax=100,aspect="auto",cmap="Blues")
    for i,j in np.ndindex(nums.shape):ax.text(j,i,str(nums[i,j]),ha="center",va="center",color="white" if rates[i,j]>53 else "#152838")
    ax.set_yticks(range(3),[f"{l} ({len(grouped[l]):,})" for l in langs]);ax.set_xticks(range(8),[s.replace("/","/\n").replace(" ","\n") for s in short],fontsize=8);ax.tick_params(length=0)
    cb=f.colorbar(im,ax=ax,pad=.025);cb.set_label("% within language");exportfig(f,"roles_round2")
    sups=sorted([r for r in allrows if r["group"]=="All" and r["attribute"]=="supplier"],key=lambda r:-r["all_files"])
    names={"amazon_bedrock":"Bedrock","google_gemini":"Gemini","openai":"OpenAI"}
    f,ax=plt.subplots(figsize=(6.5,2.65));ii=np.arange(len(sups))
    ax.barh(ii,[r["all_files"] for r in sups],height=.76,label="All artifacts",color="#bdd4e3");ax.barh(ii,[r["implementation_files"] for r in sups],height=.35,label="Implementation",color="#246488")
    for i,r in enumerate(sups):ax.text(r["all_files"]+4,i,f"{r['implementation_files']} / {r['all_files']}",va="center",fontsize=8)
    ax.set_yticks(ii,[names.get(r["label"],r["label"].title()) for r in sups]);ax.invert_yaxis();ax.set_xlim(0,sups[0]["all_files"]*1.23);ax.set_xlabel("Repositories");ax.legend(loc="lower right",frameon=False)
    exportfig(f,"suppliers_round2")
    by=defaultdict(set)
    for r in idx:
        if r["source"]!="readme":by[r["repo_id"],r["path"]].update(labels(r,"labels"))
    same=len({rid for (rid,_),v in by.items() if {roles[3],modes[1]}<=v})
    am={r["repo_id"]:r for r in attrs}
    meta=read(DATA/"cohort_metadata.csv")+read(OUT/"additional_metadata.csv")
    from current import replay
    gov=[]
    for name,fn in [
      ("Repositories",lambda m,a:True),("Source environment-access syntax",lambda m,a:int(a["env_access_syntax"])),
      ("Named root license file",lambda m,a:bool(m["root_license_paths"])),("Identified GitHub license",lambda m,a:m["github_license"] not in {"","NOASSERTION"}),
      ("Neither root file nor identified license",lambda m,a:not m["root_license_paths"] and m["github_license"] in {"","NOASSERTION"}),
      ("Permissive metadata and copyleft header",lambda m,a:m["github_license"] in replay.PERMISSIVE and int(a["copyleft_spdx_header"]))]:
        yes=[m for m in meta if fn(m,am[m["repo_id"]])];api=sum(modes[0] in labels(am[m["repo_id"]],"load") for m in yes)
        gov.append([name,len(yes),api,len(yes)-api])
    table("rq5_governance.tex",gov)
    print("joint",role_rows,"strategy",strategy,"modes",mode_rows,"same",same,"openai",sups[0],"gov",gov)
    print("geography",Counter(m["geo_status"] for m in meta),Counter(m["country"] for m in meta).most_common(5))
if __name__=="__main__":plot()

