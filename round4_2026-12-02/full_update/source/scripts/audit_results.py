"""Build manuscript evidence summaries from the frozen file and argument audits."""
from collections import Counter,defaultdict
from pathlib import Path
from refresh_results import ROOT, read, write, labs

def history():
    markers={(r["repo_id"],r["path"]) for r in read("implementation_markers.csv")}
    paths=defaultdict(dict)
    for r in read("historical_path_evidence.csv"):
        paths[r["repo_id"],r["path"]][r["date"]]=r
    out=[]
    for move in read("path_move_checks.csv"):
        key=move["repo_id"],move["path"]; assert key in markers
        timeline=paths[key]
        before=timeline[move["before"]];after=timeline[move["after"]]
        assert before["blob_oid"]==move["old_blob"] and before["components"] and after["status"]=="absent_or_nonfile"
        assert before["sha"]==move["before_sha"] and after["sha"]==move["after_sha"]
        last=timeline["2026-12-01"]
        assert last["components"]
        returned=min(t for t,r in timeline.items() if t>move["after"] and r["blob_oid"])
        retained=labs(move["old_components"])&labs(move["new_components"])
        out.append(dict(**move,first_later_present=returned,december_sha=last["sha"],december_blob=last["blob_oid"],
                        december_components=last["components"],shared_on_rename="|".join(sorted(retained)),backfilled=0))
    write("fixed_path_audit.csv",out)
    return out

def colocation():
    roles=defaultdict(set);modes=defaultdict(set);suppliers=defaultdict(set)
    for r in read("attribute_file_index.csv"):
        if r["source"]=="readme": continue
        for label in labs(r["labels"]):
            {"function":roles,"load":modes,"supplier":suppliers}[r["attribute"]][r["repo_id"],label].add(r["path"])
    out=[]
    for r in read("integration_strategy.csv"):
        rid=r["repo_id"]; role=roles[rid,"inference_serving_acceleration"]; mode=modes[rid,"separate_model_runtime"]
        vnames=labs(r["implementation_suppliers"])
        cloud=modes[rid,"cloud_api"];vs=set().union(*(suppliers[rid,v] for v in vnames))
        assert bool(role)==("inference_serving_acceleration" in labs(r["functions"]))
        assert bool(mode)==("separate_model_runtime" in labs(r["modes"]))
        out.append(dict(repo_id=rid,snapshot_sha=r["snapshot_sha"],inference=int(bool(role)),runtime=int(bool(mode)),
                        joint=int(bool(role and mode)),shared_paths="|".join(sorted(role & mode)),
                        supplier_count=len(vnames),cloud=int(bool(cloud)),supplier_cloud_paths="|".join(sorted(vs & cloud))))
    write("core_label_paths.csv",out)
    return out

def summarize():
    moves=history(); core=colocation()
    ex=read("extras_coverage_audit.csv");calls=read("call_argument_audit.csv")
    ids=lambda rows:{r["repo_id"] for r in rows}
    parsed=ids([r for r in ex if r["manifest"]=="parsed"]); positive=ids([r for r in ex if r["distinct_options"]=="1"])
    assert positive==ids([r for r in read("integration_strategy.csv") if len(labs(r["named_install_options"]))>=2])
    clients=ids(calls);openai=ids([r for r in calls if r["interface"]=="OpenAI"])
    sdk=ids([r for r in calls if r["interface"] in ("OpenAI","Gemini","Anthropic")])
    base=[r for r in calls if r["explicit_base_url"]=="1"]; override=ids(base)
    assert override <= openai <= sdk <= clients
    assert override==ids([r for r in calls if r["endpoint"]=="override_or_forwarded_options"])
    final=read("manifest_changes.csv"); histcounts=Counter(r["kind"] for r in final)
    joint=[r for r in core if r["joint"]];both=sum(bool(r["shared_paths"]) for r in joint)
    flags=Counter(r["base_url_form"] for r in base)
    metrics=dict(cohort=len(ex),manifests=len(parsed),extras=sum(int(r["has_extras"]) for r in ex),options=len(positive),
                 calls=len(calls),call_repos=len(clients),options_and_calls=len(positive&clients),sdk_repos=len(sdk),
                 openai_repos=len(openai),base_repos=len(override),base_sites=len(base),**flags,
                 inference_runtime=len(joint),same_file=both,separate_files=len(joint)-both,
                 supplier_multi_cloud=sum(r["supplier_count"]>=2 and r["cloud"] for r in core),
                 supplier_multi_cloud_same_file=sum(r["supplier_count"]>=2 and bool(r["supplier_cloud_paths"]) for r in core),
                 changes=len(final),expansions=histcounts["expansion"],disappearances=len(moves),
                 rename_with_shared=sum(bool(r["shared_on_rename"]) for r in moves))
    write("audit_counts.csv",[dict(metric=k,value=v) for k,v in metrics.items()])
    tex=[r"\begin{table}[tb]\centering\small",r"\caption{Evidence at four units of observation. Installation choices, source call sites and historical changes have different denominators.}\label{tab:evidence_summary}",
         r"\begin{tabular}{@{}p{.30\linewidth}p{.63\linewidth}@{}}\toprule",r"Unit & Observed evidence \\\midrule",
         f"Repository manifest & {len(parsed)} root manifests parsed, {metrics['extras']} with extras, {len(positive)} with at least two matched backend options."+r"\\",
         f"Source call site & {len(calls)} calls in {len(clients)} repositories. {len(base)} call sites in {len(override)} repositories use a constructor with an explicit base URL argument."+r"\\",
         f"Manifest interval & {len(final):,} changes in 10,773 comparable intervals. {histcounts['expansion']} expanded an existing set of packages."+r"\\",
         f"Path disappearance & {len(moves)} events. {metrics['rename_with_shared']} rename destinations retain a previously observed package."+r"\\\bottomrule",
         r"\end{tabular}\end{table}"]
    (ROOT/"Tables/evidence_summary.tex").write_text("\n".join(tex)+"\n",encoding="utf-8")
    print(metrics)

if __name__=="__main__":summarize()
