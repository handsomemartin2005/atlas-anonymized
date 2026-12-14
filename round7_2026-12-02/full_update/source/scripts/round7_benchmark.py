"""Recompute RQ1 from archived prediction fields and observed progress counters."""
from statistics import mean, median
import re
import numpy as np
from refresh_results import DATA, read, write, table, labs, performance

TASKS = {"binary": "Repository", "function": "Functional role", "load": "Deployment", "supplier": "Supplier"}
METHODS = ("RuleRegEx", "VanillaLLM", "ATLAS")
LABELS = {
    "binary": ["LLM-enabled"],
    "function": ["Dialogue / text generation","Retrieval / embeddings","Document parsing / OCR","Image recognition / detection",
                 "Image generation / editing","Video analysis / enhancement","Speech recognition / speaker identification",
                 "Speech synthesis","Audio processing","Translation / summary / extraction","Safety / moderation","Agents / tool use",
                 "Training / fine-tuning / distillation","Inference / serving / acceleration","Web scraping / cleaning","Network traffic / logs","Recommendation / search / ranking"],
    "load": ["Bundling","Runtime/loading","API access","Backend configuration"],
    "supplier": ["OpenAI","Anthropic","Google Gemini","Amazon Bedrock","Mistral","Cohere","DeepSeek","Perplexity"],
}


def ids(value):
    if value == "有音声api":
        return set()
    assert re.fullmatch(r"[\d\[\], |\s]*", value), value
    return {str(int(x)) for x in re.findall(r"\d+", value) if int(x)}


def paired_intervals(gold, predictions, binary):
    # Resample whole repositories using the same indices for both methods.
    n = len(gold)
    rng = np.random.default_rng(20261202)
    groups = [np.arange(n)]
    if binary:
        groups = [np.array([i for i, g in enumerate(gold) if bool(g)==v]) for v in (False,True)]
    selections = np.hstack([rng.choice(group, size=(10000,len(group))) for group in groups])
    scores = {}
    for method in METHODS:
        counts = np.array([(len(g&p), len(g)+len(p)) for g,p in zip(gold,predictions[method])])
        tp,den = counts[selections].sum(axis=1).T
        scores[method] = np.divide(2*tp,den,out=np.zeros_like(tp,dtype=float),where=den>0)
    return {m:np.quantile(scores["ATLAS"]-scores[m], [.025,.975]) for m in METHODS[:2]}


def effectiveness():
    inputs = read("rq1_archive/prediction_fields.csv")
    gold = {r["repo"]:r for r in read("benchmark_reference.csv")}
    normalized = {(r["task"],r["method"],r["repo"]):r for r in read("benchmark_predictions_normalized.csv")}
    differences = {r["method"]:r for r in read("archived_vs_submission_counts.csv")}
    metrics, categories, deltas, reconcile, tab = [], [], [], [], []
    by_run = {}
    for task, display in TASKS.items():
        refs = {repo: (ids(g["is_llm"]) if task=="binary" else ids(g[task])) for repo,g in gold.items()
                if task=="binary" or g[task]}
        repos = sorted(refs)
        values = {}
        for method in METHODS:
            group = [r for r in inputs if (r["task"],r["method"])==(task,method)]
            fixture, = {r["fixture"] for r in group}
            index = {r["repo"]:r for r in group}
            assert len(index)==len(group) and all(r["url_repo"]==r["repo"] for r in group)
            extra = set(index)-set(refs)
            assert extra == ({"artrajz/vits-simple-api"} if task=="supplier" else set())
            for repo in extra:
                assert index[repo]["raw_reference"]==gold[repo]["supplier_reference_note"]
            assert set(index)-extra==set(refs)
            pairs=[]
            for repo in repos:
                r = index[repo]
                g, p = ids(r["raw_reference"]), ids(r["raw_prediction"])
                assert g==refs[repo] and p <= {str(i) for i in range(1,len(LABELS[task])+1)}
                assert task!="binary" or r["raw_prediction"] in ("0","1")
                previous = normalized[task,fixture,repo]
                assert g==labs(previous["reference"]) and p==labs(previous["prediction"])
                assert r["row_error"]!="1" or not p
                pairs.append((g,p))
            values[method]=[p for _,p in pairs]
            base = dict(task=task,method=method,fixture=fixture)
            s = performance(pairs)
            supported = []
            for num,name in enumerate(LABELS[task],1):
                l={str(num)}
                stat=performance([(g&l,p&l) for g,p in pairs])
                categories.append(dict(**base,label=num,label_name=name,**stat))
                if stat["gold"]:
                    supported.append(stat["f1"])
            macro = mean(supported) if task!="binary" else ""
            error_n = sum(int(index[repo]["row_error"]) for repo in repos)
            result=dict(**base,**s,macro_f1=macro,supported_labels=len(supported),output_rows=len(group),
                        missing_predictions=0,row_errors=error_n,encoded_error_rate=error_n/len(pairs))
            by_run[task,method]=result
            metrics.append(result)
            source = differences[fixture]
            assert tuple(int(source["saved_"+k]) for k in ("detected","correct","gold"))==(s["detected"],s["tp"],s["gold"])
            reported = [int(source["paper_"+k]) for k in ("detected","correct","gold")]
            reconcile.append(dict(**base,paper_pred=reported[0],paper_tp=reported[1],paper_gold=reported[2],
                paper_f1_from_counts=2*reported[1]/(reported[0]+reported[2]),saved_pred=s["detected"],
                saved_tp=s["tp"],saved_gold=s["gold"],saved_f1=s["f1"],counts_match=source["counts_match"]))
            tab.append([display if method==METHODS[0] else "", s["n"] if method==METHODS[0] else "", method,
                        *[f"{s[k]*100:.1f}" for k in ("precision","recall","f1")],
                        f"{100*macro:.1f}" if macro!="" else "---"])
        cis=paired_intervals([refs[r] for r in repos],values,task=="binary")
        for method,(lo,hi) in cis.items():
            deltas.append(dict(task=task,contrast="ATLAS minus "+method,n=len(repos),unit="percentage points",
                delta=100*(by_run[task,"ATLAS"]["f1"]-by_run[task,method]["f1"]),
                p025=100*lo,p975=100*hi,replicates=10000,seed=20261202))
    write("rq1_effectiveness.csv",metrics)
    write("rq1_archived_per_category.csv",categories)
    write("rq1_paired_differences.csv",deltas)
    write("rq1_submission_reconciliation.csv",reconcile)
    table("rq1_archived", "Effectiveness on matched historical repositories. Precision (P), recall (R) and F1 use the positive class for identification and pooled repository--label pairs for attributes. Macro-F1 averages supported attribute labels. All scores are percentages.", ("Task","Repos","Method","P","R","F1","Macro-F1"),tab)
    return by_run


def efficiency(by_run):
    progress=read("rq1_archive/progress.csv")
    logs={(r["task"],r["method"]):r for r in read("rq1_archive/logged_totals.csv")}
    coverage,tab=[],[]
    for (task,method),metric in by_run.items():
        record=dict(batch="historical benchmark",task=task,method=method,fixture=metric["fixture"],
            scored_n=metric["n"],output_rows=metric["output_rows"],timed_n=0,timed_log_start="",timed_counts_match="",
            timed_f1="",total_s="",mean_s="",median_s="",time_scope="unrecorded",
            scored_row_errors=metric["row_errors"],scored_error_rate=metric["encoded_error_rate"],
            timed_batch_process_error="",tokens="not applicable" if method=="RuleRegEx" else "unrecorded",
            api_cost="not applicable" if method=="RuleRegEx" else "unrecorded",
            evidence_extraction_s="",component_resolution_s="",model_s="",end_to_end_s="")
        if (task,method) in logs:
            run=logs[task,method]
            n,det,tp,g=(int(run[k]) for k in ("n","predicted","tp","gold"))
            match=(n,det,tp,g)==tuple(metric[k] for k in ("n","detected","tp","gold"))
            assert match==(method!="RuleRegEx")
            ticks={}
            for row in progress:
                if (row["task"],row["method"])==(task,method):
                    assert int(row["n"])==n
                    ticks[int(row["completed"])]=int(row["elapsed_s"])
            assert ticks[0]==0 and list(ticks)==sorted(ticks) and list(ticks.values())==sorted(ticks.values())
            scope="serial loop from local inputs, whole-second progress clock"
            record.update(timed_n=n,timed_log_start=run["run_line"],timed_counts_match=match,
                          timed_f1=2*tp/(g+det),timed_batch_process_error=run["process_error"],time_scope=scope)
            if method=="RuleRegEx":
                assert ticks[n]==0
                record.update(total_s="<1",mean_s=f"<1/{n}",median_s="")
                total,avg,med=r"$<1$",r"$<0.022$","---"
            else:
                assert set(ticks)==set(range(n+1))
                diffs=[ticks[i+1]-ticks[i] for i in range(n)]
                record.update(total_s=ticks[n],mean_s=ticks[n]/n,median_s=median(diffs))
                total,avg,med=f"{ticks[n]:,}",f"{ticks[n]/n:.1f}",f"{median(diffs):g}"
            tab.append((TASKS[task] if method==METHODS[0] else "",method,
                        f"{100*record['timed_f1']:.1f}",total,avg,med))
        coverage.append(record)
    write("rq1_efficiency.csv",coverage)
    table("rq1_efficiency","Archived serial scoring loops on 46 repositories per task. F1 uses the counts printed by that timed run. Times are seconds. Each model median uses successive whole-second progress readings. The rule loops finished within the first clock second.",("Task","Method","Timed F1 (\\%)","Total","Mean","Median"),tab)

    context=[]
    static=[float(r["scan_ms"])/1000 for r in read("benchmark_december_predictions.csv")]
    context.append(dict(batch="December static replay",scope="static scoring after file load",n=len(static),
                        seconds_sum=sum(static),seconds_mean=mean(static),seconds_median=median(static),
                        usage_rows="",prompt_tokens="",completion_tokens="",reasoning_tokens="",total_tokens="",logged_error_rows=""))
    audit=read("rq1_archive/separate_role_review.csv")
    assert len({r["repo"] for r in audit})==len(audit)
    used=[r for r in audit if r["llm_total_tokens"]]
    totals=[sum(int(r[k]) for r in used) for k in ("llm_prompt_tokens","llm_completion_tokens","llm_reasoning_tokens","llm_total_tokens")]
    assert totals[0]+totals[1]==totals[3]
    for k in ("row_elapsed_sec","llm_elapsed_sec"):
        times=[float(r[k]) for r in audit]
        context.append(dict(batch="Separate historical role review",scope=k,n=len(times),seconds_sum=sum(times),
            seconds_mean=mean(times),seconds_median=median(times),usage_rows=len(used),prompt_tokens=totals[0],
            completion_tokens=totals[1],reasoning_tokens=totals[2],total_tokens=totals[3],
            logged_error_rows=sum(int(r["row_error"]) for r in audit)))
    write("rq1_other_timing.csv",context)


if __name__=="__main__":
    efficiency(effectiveness())

