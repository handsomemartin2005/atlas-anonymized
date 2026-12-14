"""Rebuild the joint analyses, validation tables and versioned event ledger offline."""
from collections import Counter, defaultdict
from hashlib import sha256
import statistics
from refresh_results import ROOT, read, write, labs, table, LOADS, NAMES
from plot_results import ROLES, ROLE_NAMES
import re

def joint():
    attr=read("cohort_attributes.csv")
    markers=read("implementation_markers.csv")
    extras=defaultdict(set)
    for m in markers:
        if m["path"]=="pyproject.toml" and m["locator"].startswith("project.optional-dependencies."):
            group=m["locator"].split(".",2)[2].lower()
            # Two independently named provider extras, each with a matching SDK/adapter.
            for vendor,package in [("openai","openai"),("anthropic","anthropic"),("mistral","mistral"),("cohere","cohere"),("ollama","ollama"),("gemini","google")]:
                if vendor in re.split(r"[-_.]",group) and package in m["component"]:
                    extras[m["repo_id"]].add(vendor)
    chain=defaultdict(list)
    for r in read("context_calls.csv"):chain[r["repo_id"]].append(r)
    strategy=[]; counts=[]
    for r in attr:
        rid=r["repo_id"]; suppliers=labs(r["supplier_nonreadme"])
        strategy.append(dict(repo_id=rid,snapshot_sha=r["snapshot_sha"],supplier_rule_count=len(suppliers),
                             implementation_suppliers=r["supplier_nonreadme"],modes=r["load_nonreadme"],functions=r["function_nonreadme"],
                             named_install_options="|".join(sorted(extras[rid])),
                             linked_interfaces="|".join(sorted({c["interface"] for c in chain[rid]})),
                             endpoint_override=int(any(c["endpoint"]=="override_or_forwarded_options" for c in chain[rid]))))
    write("integration_strategy.csv",strategy)
    for role in sorted(set().union(*(labs(r["function"]) for r in attr))):
        group=[r for r in strategy if role in labs(r["functions"])]
        counts.append(dict(role=role,n=len(group),**{m:sum(m in labs(r["modes"]) for r in group) for m in LOADS},
                           no_mode=sum(not r["modes"] for r in group),zero_supplier=sum(r["supplier_rule_count"]==0 for r in group),
                           single_supplier=sum(r["supplier_rule_count"]==1 for r in group),multi_supplier=sum(r["supplier_rule_count"]>1 for r in group)))
    write("function_mode_joint.csv",counts)
    labels=dict(zip(ROLES,["Text generation","Translation/summary","Training/tuning","Inference/serving","Agent/tools","Retrieval/embedding","Image recognition","Image generation"]))
    table("role_mode_joint","Implementation-file co-occurrence by repository. Each row denominator counts repositories with that role indicator. Rows may overlap, as may the four positive indicator columns. The final column counts repositories with none of the four indicators in the sampled implementation files.",
          ("Role","Row $n$","API access",r"\shortstack{Runtime/\\loading}","Bundling",r"\shortstack{Backend\\config.}","None"),[(labels[k],*[next(r for r in counts if r["role"]==k)[v] for v in ("n",*LOADS,"no_mode")]) for k in ROLES])
    strata=[]
    for n,group in [("No label",[r for r in strategy if r["supplier_rule_count"]==0]),("One label",[r for r in strategy if r["supplier_rule_count"]==1]),("Multiple labels",[r for r in strategy if r["supplier_rule_count"]>1])]:
        strata.append((n,len(group),*[sum(m in labs(r["modes"]) for r in group) for m in LOADS],sum(not r["modes"] for r in group)))
    table("strategy_modes","Implementation-file supplier labels and deployment indicators. Rows partition the cohort by the number of supplier labels. The four positive indicator columns overlap within a row.",("Supplier rules","Repos","API access",r"\shortstack{Runtime/\\loading}","Bundling",r"\shortstack{Backend\\config.}","None"),strata)
    print("STRATEGY",strata,"named options",sum(len(labs(r["named_install_options"]))>=2 for r in strategy))
    print("JOINT",[r for r in counts if r["role"] in [ROLES[0],ROLES[3],ROLES[5]]])

def validation():
    pred={r["repo"]:r for r in read("benchmark_december_predictions.csv")}; ref={r["repo"]:r for r in read("benchmark_reference.csv")}
    same=read("benchmark_same_snapshot_checks.csv")
    assert set(pred)=={r["repo"] for r in same}
    evaluations=[]
    for row in same:
        k=row["repo"]; assert pred[k]["snapshot_sha"]==row["snapshot_sha"]
        evaluations.append(dict(repo=k,sha=row["snapshot_sha"],historical=ref[k]["is_llm"],december=pred[k]["binary"],
                                marker=int(bool(row["marker_components"])),sampled=int(row["files"])>0,call_sites=row["call_chains"]))
    write("benchmark_disagreement_ledger.csv",evaluations)
    pl=read("rq1_december_per_label.csv")
    macro=[]
    for task in ("function","load","supplier"):
        group=[r for r in pl if r["task"]==task and int(r["gold"])]
        macro.append(dict(task=task,supported_labels=len(group),macro_f1=statistics.mean(float(r["f1"]) for r in group)))
    write("benchmark_macro.csv",macro)
    old=read("rq1_metrics.csv")
    rule=next(r for r in old if r["method"]=="llm_binary_method1_regex" and r["task"]=="binary")
    assert (int(rule["tp"]),int(rule["detected"]),int(rule["gold"]))==(46,59,50)

def history():
    groups=defaultdict(list)
    for r in read("historical_path_evidence.csv"):
        if r["path"] in ("pyproject.toml","requirements.txt","package.json","pom.xml","Cargo.toml","build.gradle","go.mod","Pipfile","environment.yml"):
            groups[r["repo_id"],r["path"]].append(r)
    states={(r["repo_id"],r["date"]):r["state"] for r in read("historical_repo_observations.csv")}
    dates=sorted({d for _,d in states})
    events=[]; valid=0
    for (rid,path),rr in groups.items():
        prior={r["date"]:r for r in rr}
        for first,last in zip(dates,dates[1:]):
            a,b=prior.get(first),prior.get(last)
            if not a or not b or {a["status"],b["status"]}!={"screened"} or states[rid,first]!=states[rid,last] or states[rid,first]!="observed":continue
            valid+=1
            x,y=labs(a["components"]),labs(b["components"])
            if x==y:continue
            added=y-x; lost=x-y
            kind=("mixed" if added and lost else ("expansion" if x else "entry") if added else ("contraction" if y else "empty"))
            events.append(dict(repo_id=rid,path=path,before=first,after=last,before_sha=a["sha"],after_sha=b["sha"],
                               before_blob=a["blob_oid"],after_blob=b["blob_oid"],before_packages=a["components"],after_packages=b["components"],
                               added="|".join(sorted(added)),lost="|".join(sorted(lost)),kind=kind))
    write("manifest_changes.csv",events)
    print("HISTORY",valid,len(events),len({r["repo_id"] for r in events}),Counter(r["kind"] for r in events))
    rows=read("rq4_timepoints.csv")[-6:]
    table("rq4_history","Recent observations in the fixed cohort. Reach counts repositories with a reachable commit and Marker counts those with a package marker. Gain and Loss compare marker presence at adjacent dates. Supplier $n$ counts repositories with a supplier match. Pairs counts distinct repository--supplier associations used in HHI.",
          ("Cutoff","Reach","Marker","Gain","Loss","Supplier $n$","Pairs","HHI"),[(r["date"],*[int(r[k]) for k in ("reachable","marker_repos","gained","lost","supplier_repos","supplier_pairs")],f"{float(r['hhi']):.3f}") for r in rows])

if __name__=="__main__":
    joint();validation();history()
