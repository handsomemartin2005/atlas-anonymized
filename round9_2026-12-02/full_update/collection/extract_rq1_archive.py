"""Extract publishable observations from the local historical archive. Never invokes a model."""
import argparse
import ast
import csv
import hashlib
import re
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "source"
OUT = ROOT / "Data" / "rq1_archive"
PRO = "_deepseek_v4_pro_thinking_enabled"
SPECS = {
    "binary": ("llm_binary_method1_regex", "llm_binary_method2_llm_readme", "llm_binary_method3_llm_readme"),
    "function": ("func_eval_method1_regex", "func_eval_method2_llm_url"+PRO, "func_eval_method3_llm_readme_prompt"+PRO),
    "load": ("loadmode_eval_method1_local_rules", "loadmode_eval_method2_llm_url"+PRO, "loadmode_eval_method3_llm_local_evidence"+PRO),
    "supplier": ("api_eval_method1_local_regex", "api_eval_method2_llm_url"+PRO, "api_eval_method3_llm_local_evidence"+PRO),
}
METHODS = ("RuleRegEx", "VanillaLLM", "ATLAS")


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write(name, records):
    with (OUT / name).open("w", encoding="utf8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=records[0])
        writer.writeheader()
        writer.writerows(records)


def extract(workspace, submission):
    OUT.mkdir(exist_ok=True)
    hashes = []
    def source(relative):
        path = workspace / relative
        hashes.append(dict(file=relative, sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
        return path

    observations = []
    for task, stems in SPECS.items():
        for index, (method, stem) in enumerate(zip(METHODS, stems), 1):
            rows = read(source("benchmark/output/"+stem+".csv"))
            for row_num, row in enumerate(rows, 1):
                if task == "binary":
                    g, p = "gt_is_llm", "pred_is_llm"
                elif task == "function":
                    g, p = "_gt_func_ids", f"m{index}_pred_func_ids"
                elif task == "load":
                    g, p = "加载方式", f"m{index}_pred_loadmode_ids"
                else:
                    g, p = "gt_api_ids", "pred_api_ids"
                reason = row.get(f"m{index}_reason", row.get("reason", ""))
                observations.append(dict(task=task, method=method, fixture=stem, row_number=row_num,
                    repo=row["full_name"].casefold(), url_repo=row["URL"].strip("/").split("github.com/")[-1].casefold(),
                    raw_reference=row[g], raw_prediction=row[p],
                    row_error=int(bool(row.get("llm_error")) or reason.startswith("ERROR:")),
                    missing_readme_prefix=int(reason.startswith("no_readme;")),
                    skipped_no_evidence=int(reason in ("no_local_evidence", "README太短或为空")),
                    readme_length=row.get("m3_readme_len","")))
    write("prediction_fields.csv", observations)
    # Keep only progress counters and aggregate metrics, excluding machine paths and client configuration.
    lines = source("benchmark/output/function_loadmode_deepseek_ablation.log").read_text(encoding="utf-16").splitlines()
    starts = [i for i, text in enumerate(lines) if text.startswith("[RUN]")]
    progress, totals = [], []
    for start, stop in zip(starts, starts[1:]+[len(lines)]):
        cmd = lines[start]
        task = "function" if "function.py" in cmd else "load"
        method_num = int(re.search(r"--(?:run m|method )([123])", cmd)[1])
        if method_num > 1 and not ("deepseek-v4-pro" in cmd and "--deepseek-thinking enabled" in cmd):
            continue
        method = METHODS[method_num-1]
        counts = None
        done = False
        process_error = False
        for line_index in range(start+1,stop):
            line = lines[line_index]
            if match := re.search(r"\|\s*(\d+)/(\d+) \[([\d:]+)[<,]", line):
                elapsed = 0
                for part in match[3].split(":"):
                    elapsed = 60*elapsed + int(part)
                progress.append(dict(task=task, method=method, line=line_index+1,
                                     completed=int(match[1]), n=int(match[2]), elapsed_s=elapsed))
            if re.match(r"\[M\d\] metrics: ", line):
                counts = ast.literal_eval(line.split("metrics: ",1)[1])
            done |= line.startswith("[DONE] wrote:")
            process_error |= line.startswith("[ERROR] command failed")
        assert counts and (done or process_error)
        totals.append(dict(task=task,method=method,run_line=start+1,n=counts["n"],gold=counts["sum_gt"],
                           predicted=counts["sum_pred"],tp=counts["sum_inter"],process_error=int(process_error)))
    write("progress.csv", progress)
    write("logged_totals.csv", totals)

    telemetry = read(source("artifacts/reports/final_repos_functions_llm_review_deepseek.csv"))
    keep = ("row_elapsed_sec","llm_elapsed_sec","llm_prompt_tokens","llm_completion_tokens","llm_reasoning_tokens","llm_total_tokens")
    write("separate_role_review.csv", [dict(repo=r["full_name"].casefold(),model=r["llm_model"],
          **{k:r[k] for k in keep},row_error=int(bool(r["llm_error"]))) for r in telemetry])
    for stem in ("llm_binary","function","loadmode","api","run_function_loadmode_deepseek_ablation","run_supplier_deepseek_ablation"):
        source("benchmark/"+stem+".py")
    reference = read(ROOT/"Data/benchmark_reference.csv")
    original = read(source("benchmark/benchmark.csv"))
    positive = read(source("benchmark/benchmark_before_non_ai_append.csv"))
    negative = read(source("benchmark/non_ai_150_sample.csv"))
    def lookup(rows, field):
        indexed = {r[field].split("github.com/")[-1].strip("/").casefold():r for r in rows}
        assert len(rows)==len(indexed)
        return indexed
    full, pos, neg = lookup(original,"URL"), lookup(positive,"URL"), lookup(negative,"html_url")
    assert not pos.keys() & neg.keys() and pos.keys() | neg.keys()==full.keys()
    assert {r["repo"] for r in reference}==full.keys()
    for r in reference:
        repo = r["repo"]
        assert (r["is_llm"]=="1")==(repo in pos)
        for task,column in (("function","功能"),("load","加载方式"),("supplier","API")):
            raw=full[repo][column]
            if repo in pos:
                assert pos[repo][column]==raw
            assert set(re.findall(r"\d+",raw))==set(filter(None,r[task].split("|")))
    for stem in ("function_loadmode_deepseek_ablation_summary","supplier_deepseek_ablation_summary","deepseek_v4pro_disabled_summary"):
        source("benchmark/output/"+stem+".csv")
    with zipfile.ZipFile(submission) as z:
        for short in ("rq1_repo_role","rq1_load_vendor"):
            name="Tables/"+short+".tex"
            content=z.read(name)
            (OUT/(short+".txt")).write_bytes(content)
            hashes.append(dict(file="submission/"+name,sha256=hashlib.sha256(content).hexdigest()))
    write("source_sha256.csv", hashes)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workspace",type=Path)
    parser.add_argument("submission_zip",type=Path)
    args=parser.parse_args()
    extract(args.workspace,args.submission_zip)

