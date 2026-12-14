"""Check the manuscript aggregates against repository, file, call and interval records."""
import ast
from collections import Counter, defaultdict
import csv
import json
from math import isclose
from pathlib import Path
import sys

root = Path(__file__).resolve().parents[1]
source = root / "full_update/source"
sys.path.insert(0, str(source / "scripts"))
from refresh_results import labs, read, LOADS


def rows(name):
    return read(name + ".csv")


def numeric_table(name):
    lines = (source / "Tables" / (name + ".tex")).read_text().splitlines()
    return [[cell.strip().replace(",", "") for cell in line.split("&")]
            for raw in lines for line in [raw.removesuffix(chr(92)*2).strip()]
            if raw.endswith(chr(92)*2) and "&" in raw and any(c.isdigit() for c in line.split("&")[1])]


def main():
    report = {}
    rules = ast.parse((root/"released_static/atlas/rules.py").read_text(encoding="utf8"))
    keywords = next(ast.literal_eval(n.value) for n in rules.body if isinstance(n, ast.Assign)
                    and any(isinstance(t, ast.Name) and t.id=="LLM_KEYWORDS" for t in n.targets))
    vocabulary = (source/"Tables/AI_KEYWORDS_TABLE.tex").read_text().split("substrings: ")[1].split(". Short")[0]
    assert set(vocabulary.split(", ")) == set(keywords)
    screen = rows("repository_screening")
    impl = rows("implementation_by_repo")
    assert len({r["repo_id"] for r in screen}) == len(screen)
    has_file = lambda r: int(r["manifest_read"])+int(r["code_read"]) > 0
    cohort = [r for r in impl if r["any_marker"]=="1"]
    flow = [len(screen),sum(r["readme_screen"]=="candidate" for r in screen),len(impl),
            sum(r["release_screen"]!="candidate" for r in screen),sum(map(has_file,impl)),
            sum(not has_file(r) for r in impl),sum(has_file(r) and r["any_marker"]!="1" for r in impl),len(cohort)]
    assert flow == [15299,11655,11727,3572,9428,2299,8170,1258]
    assert {r["repo_id"] for r in impl}=={r["repo_id"] for r in screen if r["release_screen"]=="candidate"}
    assert sum(int(r["boundary_screen"]) for r in rows("readme_boundary_by_repo"))==6717
    report["screening"] = dict(zip(["eligible","README hits","candidates","excluded","with files","without files","with files no marker","marker positive"],flow))
    for row in numeric_table("december_implementation"):
        _,n,files,manifest,code,both,either = row
        assert int(manifest)+int(code)-int(both)==int(either)
    report["figure_2_language_composition"] = [dict(Counter(r[field] for r in group)) for group,field in
             [(screen,"query_language"),(impl,"language"),([r for r in impl if has_file(r)],"language"),(cohort,"language")]]
    depth = rows("depth_audit_repositories")
    assert len(depth)==48 and sum(int(r["extra_read"]) for r in depth)==392
    report["additional_path_yields"]=dict(Counter(r["stratum"] for r in depth if r["extra_marker"]=="1"))
    attributes=rows("cohort_attributes")
    for a in rows("rq2_rq3_attributes"):
        group=[r for r in attributes if a["group"] in {"All",r["language"]}]
        assert len(group)==int(a["n"])
        for output,suffix in [("all_files",""),("implementation_files","_nonreadme")]:
            assert int(a[output])==sum(a["label"] in labs(r[a["attribute"]+suffix]) for r in group)
    report["figure_4_supplier_counts"]={r["label"]:[int(r["implementation_files"]),int(r["all_files"])]
                  for r in rows("rq2_rq3_attributes") if r["group"]=="All" and r["attribute"]=="supplier"}
    strata=numeric_table("strategy_modes")
    for idx,(_, *nums) in enumerate(strata):
        subset=[r for r in attributes if min(2,len(labs(r["supplier_nonreadme"])))==idx]
        assert list(map(int,nums))==[len(subset),*[sum(m in labs(r["load_nonreadme"]) for r in subset) for m in LOADS],
                                      sum(not r["load_nonreadme"] for r in subset)]
    role_rows=rows("function_mode_joint")
    for r in role_rows:
        subset=[a for a in attributes if r["role"] in labs(a["function_nonreadme"])]
        assert [int(r[k]) for k in ("n",*LOADS,"no_mode")]==[len(subset),*[sum(m in labs(a["load_nonreadme"]) for a in subset) for m in LOADS],sum(not a["load_nonreadme"] for a in subset)]
    core=[r for r in rows("core_label_paths") if r["joint"]=="1"]
    assert (len(core),sum(bool(r["shared_paths"]) for r in core))==(526,504)
    report["table_8_supplier_strata"]=[int(r[1]) for r in strata]
    distinct={r["repo_id"] for r in rows("extras_coverage_audit") if r["distinct_options"]=="1"}
    calls=rows("call_argument_audit")
    assert len(distinct)==42 and not distinct.intersection(r["repo_id"] for r in calls)
    fs=rows("context_files")
    assert (len(fs),sum(r["status"]=="parsed" for r in fs),len({r["repo_id"] for r in fs}))==(2187,2179,730)
    report["call_site_filename_cues"]=dict(Counter(r["path_purpose_cue"] for r in calls))
    opts=rows("round5_constructor_options")
    report["constructor_options"]=[{k:v for k,v in r.items() if k!="repo_ids"} for r in opts]
    by_date=defaultdict(list)
    for r in rows("historical_repo_observations"):by_date[r["date"]].append(r)
    dates=sorted(by_date)
    observed={d:{r["repo_id"] for r in group if r["state"]=="observed"} for d,group in by_date.items()}
    prev=set();prev_unknown=set()
    for i,rec in enumerate(rows("rq4_timepoints")):
        date=rec["date"];sub=by_date[date]
        suppliers=Counter(label for r in sub for label in labs(r["supplier"]))
        pos={r["repo_id"] for r in sub if r["marker"]=="1"}
        unknown={r["repo_id"] for r in sub if r["marker"]=="0" and r["no_manifest_parse_error"]=="0" and r["state"]=="observed"}
        assert int(rec["reachable"])==len(observed[date])
        assert [int(rec[k]) for k in ["marker_repos","supplier_pairs","supplier_repos"]]==[len(pos),suppliers.total(),sum(bool(r["supplier"]) for r in sub)]
        assert isclose(float(rec["hhi"]),sum(v*v for v in suppliers.values())/suppliers.total()**2,abs_tol=0.00000051)
        if i:
            assert int(rec["gained"])==len(pos-prev-prev_unknown) and int(rec["lost"])==len(prev-pos-unknown)
        prev,prev_unknown=pos,unknown
    path_states=defaultdict(dict)
    manifests={"pyproject.toml","requirements.txt","package.json","pom.xml","Cargo.toml","build.gradle","go.mod","Pipfile","environment.yml"}
    for r in rows("historical_path_evidence"):
        if r["path"] in manifests and r["status"]=="screened" and r["repo_id"] in observed[r["date"]]:
            path_states[r["repo_id"],r["path"]][r["date"]]=labs(r["components"])
    count=0;changes=Counter()
    for seq in path_states.values():
        for a,b in zip(dates,dates[1:]):
            if a not in seq or b not in seq:continue
            count+=1
            old,new=seq[a],seq[b]
            if old==new:continue
            label=("entry" if not old else "empty" if not new else "expansion" if old<new else "contraction" if new<old else "mixed")
            changes[label]+=1
    assert count==10773 and changes==Counter(r["kind"] for r in rows("manifest_changes"))
    assert changes==dict(entry=303,expansion=551,contraction=133,empty=25,mixed=117)
    report["comparable_adjacent_manifest_intervals"]=count;report["changes_by_category"]=dict(changes)
    hist=rows("rq4_timepoints")
    for actual,r in zip(numeric_table("rq4_history"),hist[-6:],strict=True):
        assert actual==[r["date"],*[str(int(r[k])) for k in ("reachable","marker_repos","gained","lost","supplier_repos","supplier_pairs")],format(float(r["hhi"]),".3f")]
    q=rows("rq4_quarterly_first_observations")
    pairs={(r["repo_id"],m) for sub in by_date.values() for r in sub for m in labs(r["load"])}
    assert sum(int(r["added"]) for r in q)==len(pairs)==776
    report["hhi"]=rows("round5_hhi")
    report["history_dates"]=len(dates)
    report["benchmark_metrics"]=rows("rq1_metrics")
    for r in report["benchmark_metrics"]:
        tp,fp,fn=(int(r[k]) for k in ["tp","fp","fn"])
        for k,num,den in [("precision",tp,tp+fp),("recall",tp,tp+fn),("f1",2*tp,2*tp+fp+fn)]:
            assert isclose(float(r[k]),num/den if den else 0)
    report["benchmark_macro_f1"]=rows("benchmark_macro")
    report["supplementary_configuration"]=rows("rq5_governance")
    (root/"verification/numerical-checks.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf8")


if __name__ == "__main__":
    main()

