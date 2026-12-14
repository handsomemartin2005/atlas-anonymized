"""Join the frozen candidate, file and marker tables and regenerate the manuscript."""
import csv
from collections import Counter, defaultdict
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/"Data"
GROUPS={"short_only":"Short terms only","other_readme":"Other README hits","metadata_only":"Metadata only","All":"All candidates"}


def read(name):
    with (DATA/name).open(encoding="utf-8-sig",newline="") as stream:
        yield from csv.DictReader(stream)


def main():
    repos={r["repo_id"]:r for r in read("implementation_by_repo.csv")}
    manifest={r["repo_id"]:r for r in read("repository_screening.csv") if r["release_screen"]=="candidate"}
    bounds={r["repo_id"]:r for r in read("readme_boundary_by_repo.csv")}
    assert repos.keys()==manifest.keys()
    markers=defaultdict(int)
    for row in read("implementation_markers.csv"):
        assert row["locator"] and row["component"]
        markers[(row["repo_id"],row["snapshot_sha"],row["path"],row["blob_oid"])]+=1
    counts=defaultdict(Counter)
    seen=set()
    for f in read("implementation_files.csv"):
        rid=f["repo_id"]
        key=(rid,f["snapshot_sha"],f["path"],f["blob_oid"])
        assert key not in seen and repos[rid]["snapshot_sha"]==key[1]
        seen.add(key)
        n=markers.pop(key,0)
        assert n==int(f["marker_count"])
        kind=f["kind"]
        c=counts[rid]
        c[kind+"_files"]+=1
        if f["fetch_status"] in ("verified","pinned_prefix"):
            c[kind+"_read"]+=1
            c[kind+"_rule"] |= int(bool(f["keyword_hits"]))
            c[kind+"_marker"] |= int(n>0)
    assert not markers
    groups=defaultdict(Counter)
    for rid,r in repos.items():
        original=manifest[rid]
        assert r["snapshot_sha"]==original["snapshot_sha"]==bounds[rid]["snapshot_sha"]
        assert r["language"]==original["query_language"]
        short=bool(original["readme_keywords"]) and set(original["readme_keywords"].split("|"))<={"yi","rag","phi"}
        label="short_only" if short else "other_readme" if original["readme_keywords"] else "metadata_only"
        assert label==r["screen_group"]
        c=counts[rid]
        for suffix in ("files","read","rule","marker"):
            for kind in ("manifest","code"):
                assert c[kind+"_"+suffix]==int(r[kind+"_"+suffix])
        hasfile=c["code_read"]+c["manifest_read"]>0
        ds,cs=c["manifest_marker"],c["code_marker"]
        assert (ds|cs)==int(r["any_marker"])
        labels=[("screen",label),("screen","All"),("language",r["language"]),
                ("language_screen",r["language"]+"/"+label)]
        if original["readme_screen"]=="candidate":
            labels.append(("boundary","retained" if bounds[rid]["boundary_screen"]=="1" else "removed"))
        for group in labels:
            g=groups[group]
            g.update(dict(candidates=1,with_files=int(hasfile),manifest_files=c["manifest_files"],
                        source_files=c["code_files"],files_read=c["manifest_read"]+c["code_read"],
                        manifest=ds,source=cs,both=ds&cs,either=ds|cs,
                        readme_rule=int(r["readme_rule"]),manifest_rule=c["manifest_rule"],source_rule=c["code_rule"],
                        wide_file_rule=c["manifest_rule"]|c["code_rule"],
                        wide_readme_and_manifest=int(r["readme_rule"])&c["manifest_rule"],
                        wide_readme_and_source=int(r["readme_rule"])&c["code_rule"],
                        wide_manifest_and_source=c["manifest_rule"]&c["code_rule"],
                        wide_all_three=int(r["readme_rule"])&c["manifest_rule"]&c["code_rule"],
                        directory_unresolved=int(r["coverage"]=="directory_unresolved"),
                        no_selected_file=int(r["coverage"]=="no_selected_file"),
                        files_incomplete=int(r["coverage"]=="files_incomplete"),
                        files_complete=int(r["coverage"]=="files_complete"),
                        manifest_parse_errors=int(r["manifest_parse_errors"]),source_partial_parses=int(r["code_parse_errors"])))
    results=[]
    for (dimension,group),g in groups.items():
        assert g["either"]==g["manifest"]+g["source"]-g["both"]<=g["with_files"]<=g["candidates"]
        rows=dict(dimension=dimension,group=group,**g)
        rows["marker_pct_all"]=f'{100*g["either"]/g["candidates"]:.2f}'
        rows["marker_pct_with_files"]=f'{100*g["either"]/g["with_files"]:.2f}' if g["with_files"] else ""
        results.append(rows)
    with (DATA/"implementation_summary.csv").open("w",encoding="utf-8",newline="") as dest:
        writer=csv.DictWriter(dest,fieldnames=results[0].keys())
        writer.writeheader()
        writer.writerows(sorted(results,key=lambda r:(r["dimension"],r["group"])))
    total=groups["screen","All"]
    macros={"ImplAny":total["either"],"ImplFiles":total["files_read"],"ImplCovered":total["with_files"],
            "ImplManifest":total["manifest"],"ImplSource":total["source"],"ImplBoth":total["both"],
            "ImplBoundaryLost":groups["boundary","removed"]["either"],
            "ImplShort":groups["screen","short_only"]["either"],"ImplOther":groups["screen","other_readme"]["either"],
            "ImplZero":total["no_selected_file"],"ImplBroad":total["wide_file_rule"]}
    numbers=[rf"\newcommand{{\{k}}}{{{v:,}}}" for k,v in macros.items()]
    for group,macro in [("short_only","ImplShortPct"),("other_readme","ImplOtherPct")]:
        g=groups["screen",group]
        numbers.append(rf"\newcommand{{\{macro}}}{{{100*g['either']/g['candidates']:.2f}\%}}")
    (ROOT/"Tex/implementation_numbers.tex").write_text("\n".join(numbers)+"\n",encoding="utf-8")
    lines=[r"\begin{table}[tb]",r"\centering\small",
           r"\caption{Repository-level evidence at the December commits. With files counts candidates with a retrieved manifest or source file under the sampling rule. Manifest and source columns count named package declarations and source imports, respectively. Either counts their union.}",
           r"\label{tab:dec-implementation}",r"\begin{tabular}{lrrrrrr}",r"\toprule",
           r"Candidate group & Candidates & With files & Manifest & Source & Both & Either \\",r"\midrule"]
    for group,name in GROUPS.items():
        g=groups["screen",group]
        if group=="All":
            lines.append(r"\midrule")
        vals=[f'{g[key]:,}' for key in ("candidates","with_files","manifest","source","both","either")]
        lines.append(" & ".join([name,*vals])+r" \\")
    lines.extend([r"\bottomrule",r"\end{tabular}",r"\end{table}"])
    (ROOT/"Tables/december_implementation.tex").write_text("\n".join(lines)+"\n",encoding="utf-8")
    print(total)


if __name__=="__main__":
    main()
