"""Regenerate RQ1--RQ5 tables from the archived observations (no network access)."""
from collections import Counter,defaultdict
import csv
from pathlib import Path
import statistics

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/"Data"
TABLES=ROOT/"Tables"
METRICS=("binary","function","load","supplier")
LOADS=("cloud_api","separate_model_runtime","bundled_model_runtime","configurable_backend")
VENDORS=("openai","anthropic","google_gemini","amazon_bedrock","mistral","cohere","deepseek","perplexity")
SUPPLIER_NAMES=("OpenAI","Anthropic","Google Gemini","Amazon Bedrock","Mistral","Cohere","DeepSeek","Perplexity")
MODE_NAMES=("API access","Runtime/loading","Bundling","Backend configuration")
NAMES=dict(zip(LOADS+VENDORS,MODE_NAMES+SUPPLIER_NAMES))
PERMISSIVE={"MIT","Apache-2.0","BSD-2-Clause","BSD-3-Clause","ISC","Unlicense","CC0-1.0","0BSD"}


def read(name):
    with (DATA/name).open(encoding="utf-8-sig",newline="") as f:return list(csv.DictReader(f))


def write(name,records):
    with (DATA/name).open("w",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(records[0]));w.writeheader();w.writerows(records)


def labs(s):
    return set(filter(None,s.split("|")))


def table(name,caption,heading,records):
    placement = "ht" if name in {"rq2_languages", "rq5_governance"} else "tb"
    body=[r"\begin{table}["+placement+"]",r"\centering\small",r"\caption{"+caption+"}",r"\label{tab:"+name+"}",
          r"\begin{tabular}{l"+"r"*(len(heading)-1)+"}",r"\toprule"," & ".join(heading)+r" \\",r"\midrule"]
    for record in records:
        body.append(" & ".join(f"{x:,}" if isinstance(x,int) else str(x) for x in record)+r" \\")
    body.extend([r"\bottomrule",r"\end{tabular}",r"\end{table}"])
    (TABLES/(name+".tex")).write_text("\n".join(body)+"\n",encoding="utf-8")


def performance(records):
    tp=fp=fn=exact=0
    for g,p in records:
        tp+=len(g&p);fp+=len(p-g);fn+=len(g-p);exact+=g==p
    den=2*tp+fp+fn
    return dict(n=len(records),gold=tp+fn,detected=tp+fp,tp=tp,fp=fp,fn=fn,exact=exact,
                precision=tp/(tp+fp) if tp+fp else 0,recall=tp/(tp+fn) if tp+fn else 0,f1=2*tp/den if den else 0)


def benchmark():
    gold={r["repo"]:r for r in read("benchmark_reference.csv")}
    fresh=read("benchmark_december_predictions.csv")
    snapshots=read("benchmark_snapshots.csv")
    assert {r["repo"] for r in snapshots}==set(gold)
    assert {r["repo"] for r in snapshots if r["status"]=="resolved"}=={r["repo"] for r in fresh}
    values=[];per_label=[]
    for k in METRICS:
        pair=[]
        for r in fresh:
            g=gold[r["repo"]]
            if k!="binary" and not g[k]:continue
            truth=labs(g[k]) if k!="binary" else ({"1"} if g["is_llm"]=="1" else set())
            p=labs(r[k]) if k!="binary" else ({"1"} if r[k]=="1" else set())
            pair.append((truth,p))
        values.append(dict(batch="December",task=k,method="Released rules",**performance(pair)))
        for label in sorted(set().union(*(g|p for g,p in pair)),key=int):
            per_label.append(dict(task=k,label=label,**performance([(g&{label},p&{label}) for g,p in pair])))
    write("rq1_december_per_label.csv",per_label)
    archive=defaultdict(list)
    for r in read("benchmark_predictions_normalized.csv"):
        k=r["task"];g=gold[r["repo"]]
        truth=({"1"} if g["is_llm"]=="1" else set()) if k=="binary" else labs(g[k])
        assert truth==labs(r["reference"])
        archive[k,r["method"]].append((truth,labs(r["prediction"])))
    for (k,m),pairs in sorted(archive.items()):
        values.append(dict(batch="Archived",task=k,method=m,**performance(pairs)))
    write("rq1_metrics.csv",values)
    task_names=("Repository","Functional role","Deployment","Supplier")
    current=[v for v in values if v["batch"]=="December"]
    table("rq1_current","December static predictions scored against the fixed historical benchmark reference. Attributes use positive repositories with a nonempty reference for that task. P, R and F1 are percentages.",
          ("Task","Repos","Reference","Predicted","Correct","P","R","F1"),[
          (n,v["n"],v["gold"],v["detected"],v["tp"],*[f"{100*v[k]:.1f}" for k in ("precision","recall","f1")]) for n,v in zip(task_names,current)])
    prev={}
    for v in values:
        if v["batch"]=="December":continue
        m=v["method"]
        if v["task"]!="binary" and "method1" not in m and not m.endswith("_v4_pro_thinking_enabled"):continue
        if v["task"]=="binary" and "deepseek" in m:continue
        method=next(x for x in ("method1","method2","method3") if x in m)
        prev[v["task"],method]=v
    table("rq1_archived","Archived positive-class F1 for repository identification and micro-F1 over repository--label pairs for attributes (percent). M1 is the recorded rule baseline. M2 is the URL-based model baseline and M3 is the evidence-assisted model run for attributes. For attributes, both model columns use the V4 Pro thinking-enabled runs.",
          ("Task","Scored repos","Reference pairs","M1","M2","M3"),[
          (n,prev[k,"method1"]["n"],prev[k,"method1"]["gold"],*[f"{100*prev[k,m]['f1']:.1f}" for m in ("method1","method2","method3")]) for k,n in zip(METRICS,task_names)])
    elapsed=statistics.median(float(r["scan_ms"]) for r in fresh)
    (ROOT/"Tex/runtime.tex").write_text(rf"\newcommand{{\ScanMillis}}{{{elapsed:.1f}}}"+"\n",encoding="utf-8")
    return current,elapsed


def current_cohort():
    a=read("cohort_attributes.csv")
    meta={r["repo_id"]:r for r in read("cohort_metadata.csv")}
    cohort={r["repo_id"]:r for r in read("implementation_by_repo.csv") if r["any_marker"]=="1"}
    assert len(a)==len(cohort)==len(meta) and {r["repo_id"] for r in a}==set(cohort)==set(meta)
    for r in a:
        assert r["snapshot_sha"]==meta[r["repo_id"]]["snapshot_sha"]==cohort[r["repo_id"]]["snapshot_sha"]
    evidence=defaultdict(set)
    for f in read("attribute_file_index.csv"):
        rid=f["repo_id"];assert f["snapshot_sha"]==cohort[rid]["snapshot_sha"]
        evidence[rid,f["attribute"]].update(labs(f["labels"]))
        if f["source"]!="readme":evidence[rid,f["attribute"]+"_nonreadme"].update(labs(f["labels"]))
    records=[]
    for k in METRICS[1:]:
        labels=sorted(set.union(*(labs(r[k]) for r in a)))
        for group in ("All","Python","Java","C++"):
            subset=[r for r in a if group=="All" or r["language"]==group]
            for label in labels:
                for r in subset:
                    for field in (k,k+"_nonreadme"):
                        assert labs(r[field])==evidence[r["repo_id"],field]
                records.append(dict(attribute=k,group=group,label=label,n=len(subset),
                                    all_files=sum(label in labs(r[k]) for r in subset),
                                    implementation_files=sum(label in labs(r[k+"_nonreadme"]) for r in subset)))
    write("rq2_rq3_attributes.csv",records)
    language_order=("Python","Java","C++")
    role_names={"text_generation":"Text generation","inference_serving_acceleration":"Inference / serving",
                "agent_automation_tool_use":"Agent / tools","translation_summarization_extraction":"Translation / summary",
                "retrieval_and_embedding":"Retrieval / embeddings"}
    table("rq2_languages","Distinct repositories with each of the five most frequent role indicators, by search language. Denominators in parentheses are all marker-positive repositories in that language.",
          ("Role",*[f"{l} ({sum(r['language']==l for r in a):,})" for l in language_order]),
          [(n,*[sum(r["language"]==l and k in labs(r["function"]) for r in a) for l in language_order]) for k,n in role_names.items()])
    table("rq3_modes","Deployment indicators in the December cohort. Each column counts distinct repositories per mode. The implementation column uses manifests and sampled source files.",
        ("Rule label","All artifact types","Implementation files"),[
        (NAMES[m],sum(m in labs(r["load"]) for r in a),sum(m in labs(r["load_nonreadme"]) for r in a)) for m in LOADS])
    geo=Counter(m["country"] for m in meta.values() if m["country"])
    states=Counter(m["geo_status"] for m in meta.values())
    write("rq2_geography.csv",[dict(kind="location status",label=k,repositories=v) for k,v in states.items()]+
          [dict(kind="country or territory",label=k,repositories=v) for k,v in geo.most_common()])
    groups=defaultdict(Counter)
    for r in a:
        m=meta[r["repo_id"]]
        for group in ["All","API-access rule present" if "cloud_api" in labs(r["load"]) else "API-access rule absent"]:
            g=groups[group];g["repos"]+=1
            g["env"]+=int(r["env_access_syntax"]);g["root"]+=bool(m["root_license_paths"])
            g["recognized"]+=m["github_license"] not in ("","NOASSERTION")
            g["neither"]+=not m["root_license_paths"] and m["github_license"] in ("","NOASSERTION")
            g["mixed"]+=m["github_license"] in PERMISSIVE and r["copyleft_spdx_header"]=="1"
    write("rq5_governance.csv",[dict(group=k,**v) for k,v in groups.items()])
    g=groups["All"]
    table("rq5_governance","Observable configuration and licensing signals. The two right columns split the cohort by presence of the API-access indicator. A root file is a regular file named LICENSE, LICENCE or COPYING, optionally with a suffix.",
        ("Observation","All","Rule present","Rule absent"),[(label,*[groups[group][k] for group in ("All","API-access rule present","API-access rule absent")]) for k,label in
        (("repos","Repositories"),("env","Source environment-access syntax"),("root","Named root license file"),("recognized","Identified GitHub license"),("neither","Neither root file nor identified license"),("mixed","Permissive metadata and copyleft header"))])
    return groups,geo,states


def longitudinal():
    obs=read("historical_repo_observations.csv")
    dates=sorted({r["date"] for r in obs});prev=None;previous_unknown=set();res=[];modes=[]
    cohort={r["repo_id"] for r in read("implementation_by_repo.csv") if r["any_marker"]=="1"}
    for d in dates:
        sub=[r for r in obs if r["date"]==d];assert {r["repo_id"] for r in sub}==cohort and len(sub)==len(cohort)
        positive={r["repo_id"] for r in sub if r["marker"]=="1"}
        unknown={r["repo_id"] for r in sub if r["marker"]=="0" and r["no_manifest_parse_error"]=="0"}
        s=Counter(l for r in sub for l in labs(r["supplier"]))
        total=sum(s.values())
        res.append(dict(date=d,n=len(sub),reachable=sum(r["state"]=="observed" for r in sub),
             marker_repos=len(positive),marker_unknown=len(unknown),gained=len(positive-prev-previous_unknown) if prev is not None else "",
             lost=len(prev-positive-unknown) if prev is not None else "",supplier_repos=sum(bool(r["supplier"]) for r in sub),
             supplier_pairs=total,hhi=round(sum((v/total)**2 for v in s.values()),6) if total else ""))
        modes.extend(dict(date=d,label=m,repos=sum(m in labs(r["load"]) for r in sub)) for m in LOADS)
        if prev is not None:
            assert len(positive)-len(prev)==res[-1]["gained"]-res[-1]["lost"]+len(positive&previous_unknown)-len(prev&unknown)
        prev,previous_unknown=positive,unknown
    write("rq4_timepoints.csv",res);write("rq4_modes.csv",modes)
    table("rq4_history","Repeated observations in the December-selected cohort. Gains and losses refer to changes in package-marker presence between adjacent observations. Supplier pairs count distinct repository--supplier rule associations in the tracked paths.",
          ("Cutoff","Reachable","Marker present","Gains","Losses","Supplier pairs","HHI"),[
              (r["date"],r["reachable"],r["marker_repos"],r["gained"] if r["gained"]!="" else "--",
               r["lost"] if r["lost"]!="" else "--",r["supplier_pairs"],f"{r['hhi']:.3f}" if r["hhi"]!="" else "--") for r in res if r["date"]>="2025-12-31"])
    return res


if __name__=="__main__":
    perf,timing=benchmark();groups,geo,states=current_cohort();history=longitudinal()
    print(perf,timing,groups,geo.most_common(5),states,history)
