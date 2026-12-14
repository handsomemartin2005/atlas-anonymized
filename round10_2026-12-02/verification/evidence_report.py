"""Assemble the numerical ledger and claim index from verified Round10 release tables."""
import csv
from collections import Counter
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import re
import textwrap

root = Path(__file__).resolve().parents[1]
src = root / "full_update/source"
qa = root / "verification"
data = src / "Data"


def rows(name):
    with (data / (name + ".csv")).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def grid(header, records):
    return "\n".join("| " + " | ".join(map(str, row)) + " |" for row in [header, ["---"]*len(header), *records])


def percent(x):
    return f"{100*float(x):.1f}" if x else "—"


body = ["# Round10 numerical audit", """Data paths below are relative to full_update/source/Data. The comparison column uses the frozen Round9 release. The evidence tables regenerated from the original prediction exports, serial log and source caches agree with that release. The revisions concern attribution, units and presentation.

## Tables 5 and 6

Table 5 uses the positive class for identification, and pooled repository–label pairs for attributes. TN equals 150 minus FP for identification; negative label pairs do not enter attribute F1. Macro-F1 averages reference-supported labels including zeros. The original prediction filename is the fixture plus .csv under benchmark/output. Each exported row retains its original row index. Source fingerprints are in rq1_archive/source_sha256.csv."""]
values = rows("rq1_effectiveness")
body.append(grid(["Task","Method","n","Gold","Pred","TP","FP","FN","P %","R %","F1 %","Macro %","Supported","Prediction fixture"],[
    [r[k] for k in ("task","method","n","gold","detected","tp","fp","fn")]+[percent(r[k]) for k in ("precision","recall","f1","macro_f1")]+[r["supported_labels"],r["fixture"]] for r in values]))
body += ["The 12 scored rows reproduce Table 5 at its displayed precision. Repository counts are 50 positive and 150 negative. Attribute reference sizes are 155, 105 and 106 pairs; one speech-API record without a supplier ID is excluded consistently. Role TP are 78 (ATLAS) and 61 (VanillaLLM). On bundling the reference support is six and the recovered counts in method order are 4, 0, 0.",
         "### Paired differences in percentage points", grid(["Task","Contrast","Repos","Difference","95% lower","95% upper"],[
             [r["task"],r["contrast"],r["n"],*[f"{float(r[k]):.2f}" for k in ("delta","p025","p975")]] for r in rows("rq1_paired_differences")]),
         "The analysis uses seed 20261202 and 10,000 draws of entire repositories with both predictions carried together. Only identification resamples positive and negative strata separately. These are pointwise percentile intervals conditional on the archived predictions. The deployment interval excludes zero for VanillaLLM and spans zero for RuleRegEx.",
         "### Table 6 serial loops", "The source is benchmark/output/function_loadmode_deepseek_ablation.log. Run-line numbers refer to the original UTF-16 log; progress.csv retains all extracted line numbers. F1 uses printed TP, predictions and reference size. The per-row median uses differences of successive cumulative integer-second readings."]
timers = {(r["task"],r["method"]):r for r in rows("rq1_efficiency")}
lines = []
for r in rows("rq1_archive/logged_totals"):
    t = timers[r["task"],r["method"]]
    lines.append([r[k] for k in ("task","method","run_line","n","gold","predicted","tp")]+[percent(t["timed_f1"]),t["total_s"],
                 "<0.022" if t["mean_s"].startswith("<") else f"{float(t['mean_s']):.1f}",t["median_s"] or "—"])
body += [grid(["Task","Method","Log line","n","Gold","Pred","TP","Timed F1 %","Total s","Mean s","Median s"],lines),
         "The logged rule batches report 190 role predictions with 106 TP and 65 deployment predictions with 60 TP. Their saved prediction files have different totals (above). Whole-second progress readings bound both rule loops below one second. The role rule process reported an encoding error after scoring. Role model output errors are 1/46 and 2/46. Counting starts after benchmark loading and ends before output writes. Comparable historical timings cover these two tasks only.",
         "### Table 7 · December replay", "Reference and prediction totals were also reconstructed by refresh_results.py and checked against benchmark_reference.csv and benchmark_december_predictions.csv. In method order (repository, role, deployment, supplier), reference/predicted/TP are 50/126/49, 155/231/121, 105/55/47 and 106/31/29. F1 (%) is 55.7, 62.7, 58.8 and 42.3. All 50 historical positives are among 197 resolved snapshots. The 18.2 ms median uses already-loaded file bytes."]

checks = [
 ("3–4","Screening flow","15,299 eligible; 11,655 README + 72 metadata = 11,727; 3,572 excluded. 9,428 with files = 8,170 without markers + 1,258 with markers; 2,299 without files.","repository_screening; implementation_by_repo; screening_by_language","repository ID, candidate, file coverage, package markers"),
 ("3–4","Cohort and bounded screen","Python 1,243; Java 10; C++ 5. Bounded README replay 6,717. Manifest 1,159 + source 246 − both 147 = 1,258.","screening_by_language; readme_boundary_by_repo; implementation_by_repo","language, bounded README, manifest/source overlap"),
 ("4","Targeted file depth","48 repositories; 392 blobs; 12 per status. Extra markers in 3 previously file-free, 2 sampled negatives, 4 already positive, 0 exclusions.","depth_audit_repositories; depth_audit_files","seeded within language × status; finite targeted audit"),
 ("6–7","Deployment paired micro-F1","ATLAS − VanillaLLM +9.11 [1.23,18.38]; ATLAS − RuleRegEx +3.56 [−1.28,8.46] pp.","rq1_archive/prediction_fields; benchmark_reference; rq1_paired_differences","task=load; whole repositories; 10,000 paired draws"),
 ("7","Timed deployment comparison","29.3 and 47.8 s/repository from 1,350 and 2,199 seconds over 46 repositories.","rq1_archive/progress; rq1_archive/logged_totals","task=load; completed, elapsed_s; SDK model loops"),
 ("7–8","December replay","197 snapshots; 50 historical positives; 18.2 ms post-load median.","benchmark_december_predictions; benchmark_reference; rq1_other_timing","static scoring after file load"),
 ("8–9","Role and deployment co-occurrence","Inference: 798; runtime 526; API 153; none 193. Of the 526, 504 share a file; 22 occur only across files.","function_mode_joint; core_label_paths; attribute_file_index","inference_serving_acceleration; shared_paths; nonexclusive positive columns"),
 ("9–10","Supplier breadth","999 / 182 / 77 with zero / one / several labels. OpenAI 190 in implementation files, 486 in all artifacts.","cohort_attributes; integration_strategy; rq2_rq3_attributes","supplier_nonreadme vs supplier; unique repo within scope"),
 ("9–10","Python installation extras","832 parsed root manifests; 547 with nonempty extras; 42 with at least two separately named backend options.","extras_coverage_audit","manifest, has_extras, distinct_options; package configuration"),
 ("10","Traceable generation","2,179 of 2,187 Python files parsed; 54 calls in 28 repos. Filename cues: 2 demo/example, 2 benchmark, 1 test, 49 unspecified. Explicit base_url: 27 sites, 17/21 OpenAI-interface repositories.","context_files; call_argument_audit; round5_constructor_options","parse status, call line, path cue, constructor argument"),
 ("11","Feature architecture","P1 11, P2 3, P3 4, Hybrid 2, P4 18; 13 P4-only. Call grades E1/E2/E3 = 28/14/12.","repository_feature_evidence; repository_backend_architecture; call_chain_evidence","overlapping repository flags; Hybrid=P2 and P3 within one feature"),
 ("13–15","Manifest transitions","10,773 comparable adjacent path intervals; 1,129 changes across 601 repositories. Entry 303; expansion 551; contraction 133; empty 25; mixed 117. Expansion 48.8% of changed and 5.1% of comparable intervals.","historical_path_evidence; manifest_changes","same repository and path at two reachable/scorable cutoffs"),
 ("14–15","First mode observations and renames","776 distinct repository–mode pairs; 373 in the creation quarter and 403 later. Nine tracked-path disappearances; four recorded renames retained named packages.","rq4_quarterly_first_observations; fixed_path_audit; round8_rename_sources","separate primary fixed paths and supplementary rename destinations"),
 ("14–16","Supplier concentration","45 → 186 contributing repositories; 47 → 239 pairs; OpenAI 43 → 124 (91.5% → 51.9%). HHI 0.840 → 0.346.","historical_repo_observations; rq4_timepoints","one repository–supplier pair per date; December endpoint cohort histories"),
 ("14–16","Turnover and later-created group","45 retained, 194 later-only, 2 lost; 159 later-only pairs from 115 later-created repositories. OpenAI 68, Bedrock 40, Gemini 24, Anthropic 20, DeepSeek 5, Mistral 1, Perplexity 1.","round8_endpoint_events; round8_turnover_by_date","2023-12-31 to 2026-12-01; event=created_after_start"),
 ("15–16,21","HHI allocation","Later-created −0.404; continuing path −0.070; newly present −0.011; baseline unavailable −0.003; lost −0.005. Total −0.493 from unrounded indices.","round8_endpoint_events; round8_turnover_by_date","signed symmetric endpoint arithmetic; mutually exclusive events"),
 ("16","Continuing repositories","396 at both dates: 325 both empty; 42 same nonempty; 26 empty-to-positive; 1 expanded; 2 lost only label. 33 gained pairs = 19 same path + 14 newly present path. Eight older repos lacked a baseline commit; two supplied a pair each.","round8_endpoint_repositories; round8_continuing_blob_audit","transition, before/after blob IDs and matched lines"),
 ("15–17","First-observed supplier by creation cohort","Through 2023, 2024, 2025, 2026: cohort/identified = 404/75, 272/46, 345/47, 237/29. OpenAI = 58/79, 28/59, 28/63, 11/36 pairs (73.4%, 47.5%, 44.4%, 30.6%).","round8_first_observations; round8_creation_cohorts","all labels tied at first positive cutoff; shorter follow-up for recent cohorts"),
 ("16–17,21","Fixed-member sensitivity","43 positive at both endpoints: 0.833 → 0.766; 18 positive in all 16 quarters: OpenAI only, HHI 1.000.","round6_hhi_members; round6_hhi_suppliers; round6_hhi_support","membership conditioned on persistent observation"),
 ("20–21","Geography and RQ5","377 resolved, 670 blank, 211 unresolved owner locations. US 136, CN 91, SG 22. Environment-access syntax 71; root license file 1,186; identified license 1,061; neither 72.","cohort_attributes; cohort_metadata; rq2_geography; rq5_governance","repository observations; shared owners possible; root-file and metadata indicators"),
]
def sources(names):
    return " | ".join("full_update/source/Data/"+n.strip()+".csv" for n in names.split(";"))

body += ["## RQ2–RQ5 and sensitivity denominators",
         grid(["Finding","Round9 value checked (Round10 agrees)","Frozen source fields / derived tables"],[[k,v,s.replace(";",",")] for _,k,v,s,_ in checks]),
         "## Endpoints at full precision"]
events=rows("round8_endpoint_events")
initial=Counter(r["supplier"] for r in events if r["before_positive"]=="1")
final=Counter(r["supplier"] for r in events if r["after_positive"]=="1")
shares=[{j:Fraction(c[j],c.total()) for j in initial.keys()|final.keys()} for c in (initial,final)]
a,b=shares
h0,h1=[sum(v*v for v in sh.values()) for sh in shares]
terms=[]
for group in sorted({r["event"] for r in events}):
    subset=[r for r in events if r["event"]==group]
    delta=Counter()
    for r in subset:
        delta[r["supplier"]]+=int(r["after_positive"])-int(r["before_positive"])
    v=sum((a[j]+b[j])*(delta[j]-(a[j]+b[j])*delta.total()/2) for j in a)/Fraction(initial.total()+final.total(),2)
    derived=next(r for r in rows("round8_turnover_by_date") if r["before"]=="2023-12-31" and r["after"]=="2026-12-01" and r["event"]==group)
    assert abs(float(v)-float(derived["delta_hhi"]))<1e-14
    terms.append((group,len({r["repo_id"] for r in subset}),delta.total(),v))
assert sum(x[-1] for x in terms)==h1-h0
body.append(grid(["Event","Repositories","Net pairs","HHI allocation"],[[g,n,m,f"{float(v):.9f}"] for g,n,m,v in terms]))
body += [f"Endpoint indices {float(h0):.12f} and {float(h1):.12f}; exact change {h1-h0} = {float(h1-h0):.12f}. The signed event terms sum exactly using rational arithmetic.",
         "## Editorial numbers", "Nahar et al. contributed a dataset of 262 products and examined 30 for development practices and architecture (DOI 10.1109/ICSE55347.2025.00006, indexed abstract). The manuscript now identifies the 30 explicitly. The discussion's 91 other-label pairs equal 159−68 in the later-created group. No empirical score, count, label or denominator changed."]
(root/"NUMERICAL_AUDIT.md").write_text("\n\n".join(body)+"\n",encoding="utf8")
matrix=[]
for page,k,v,s,unit in checks:
    matrix.append([k,v,page,sources(s),unit,"recomputed from frozen records","See unit and selection in locator"])
for r in values:
    matrix.append(["Table 5",f"{r['task']}, {r['method']}: {r['tp']} TP of {r['gold']} reference and {r['detected']} predicted; F1 {percent(r['f1'])}%","6",
                   sources("rq1_archive/prediction_fields; benchmark_reference"),r["fixture"],"archive row and raw-file hash","historical fixed reference"])
for r in rows("rq1_archive/logged_totals"):
    matrix.append(["Table 6",f"{r['task']}, {r['method']}: {r['tp']} TP, {r['predicted']} predicted; {timers[r['task'],r['method']]['total_s']} s","7",
                   sources("rq1_archive/logged_totals; rq1_archive/progress"),"function_loadmode_deepseek_ablation.log line "+r["run_line"],"original progress and printed counts","serial loop; whole-second clock"])
witnesses={w["witness"]:w for w in rows("round9_source_evidence")}
for r in rows("round9_case_routes"):
    w=[witnesses[k] for k in r["witnesses"].split("|")]
    matrix.append([r["repository"],f"{r['abstraction']} / {r['selector']} / {r['sdk']} / {r['api_method']} / {r['identified_target']}","11–13",sources("round9_case_routes; round9_source_evidence")," | ".join(x["source_url"] for x in w),"pinned blob and route witnesses",r["endpoint_source"]])
for w in witnesses.values():
    matrix.append([w["repository"],w["witness"],"11–13",w["source_url"],f"{w['path']}:{w['first']}-{w['last']}; commit {w['commit']}; blob {w['blob']}","verified source excerpt","static code or declaration"])
listing=(src/"Tex/agentlaboratory_listing.tex").read_text(encoding="utf8")
blocks=re.findall(r"\\begin\{lstlisting\}\[firstnumber=(\d+)\]\n(.*?)\n\\end\{lstlisting\}",listing,re.S)
assert len(blocks)==2
raw=(qa/"pinned"/witnesses["gpt_call"]["blob"]).read_text(encoding="utf8").splitlines()
for n,code in blocks:
    assert code==textwrap.dedent("\n".join(raw[int(n)-1:int(n)-1+len(code.splitlines())]))
for d,r in json.loads((qa/"reference-abstracts.json").read_text(encoding="utf8")).items():
    matrix.append(["Related Work",r["title"],"18–19","https://doi.org/"+d,r["url"],"Crossref bibliographic record and indexed abstract","comparison at published study scope"])
with (root/"CLAIM_EVIDENCE_MATRIX.csv").open("w",encoding="utf-8-sig",newline="") as out:
    writer=csv.writer(out);writer.writerow(["topic","claim_or_source_observation","final_pdf_page","evidence","locator_or_fields","strength","scope"]);writer.writerows(matrix)
