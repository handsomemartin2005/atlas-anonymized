"""Recompute the ATLAS audit from saved CSV files without network calls."""
import argparse
import ast
import csv
import hashlib
import json
import random
import re
from collections import Counter
from pathlib import Path
from urllib.parse import urlparse


REVISION = Path(__file__).resolve().parent
ROOT = REVISION.parent
SEED = 20261201
INPUTS = set()


def read(path):
    path = ROOT / path
    INPUTS.add(path)
    with path.open(encoding="utf-8-sig", newline="") as source:
        return list(csv.DictReader(source))


def write(path, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as target:
        writer = csv.DictWriter(target, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def repo_id(value):
    value = value.strip().rstrip("/")
    if "://" in value:
        url = urlparse(value)
        if url.hostname != "github.com":
            raise ValueError(f"Unexpected repository host: {url.hostname}")
        value = url.path.strip("/")
    value = value.removesuffix(".git")
    if not re.fullmatch(r"[^/?#\s]+/[^/?#\s]+", value):
        raise ValueError(f"Invalid repository identifier: {value}")
    return value.casefold()


def index(rows, field):
    lookup = {}
    for row in rows:
        key = repo_id(row[field])
        if key in lookup:
            raise ValueError(f"Duplicate repository: {key}")
        lookup[key] = row
    return lookup


def labels(value):
    value = value.strip()
    items = ast.literal_eval(value) if value.startswith("[") else value.split("|")
    return {int(item) for item in items if item != ""}


def reference_labels(column, value):
    if column == "API" and value.strip() == "有音声api":
        return set()
    return labels(value)


def names(value):
    return {part.strip() for part in value.split(";") if part.strip()}


def ratio(numerator, denominator):
    return numerator / denominator if denominator else 0.0


def prf(tp, fp, fn):
    return ratio(tp, tp + fp), ratio(tp, tp + fn), ratio(2 * tp, 2 * tp + fp + fn)


def scores(pairs, universe, task):
    counts = []
    for label in universe:
        tp = sum(label in gold and label in pred for gold, pred in pairs)
        fp = sum(label not in gold and label in pred for gold, pred in pairs)
        fn = sum(label in gold and label not in pred for gold, pred in pairs)
        p, r, f1 = prf(tp, fp, fn)
        counts.append(dict(label=label, support=tp + fn, tp=tp, fp=fp, fn=fn,
                           tn=len(pairs)-tp-fp-fn, precision=p, recall=r, f1=f1))
    pooled = [sum(row[key] for row in counts) for key in ("tp", "fp", "fn")]
    p, r, f1 = prf(*pooled)
    supported = [row for row in counts if row["support"]]
    stat = dict(n=len(pairs), gold_pairs=pooled[0] + pooled[2],
                pred_pairs=pooled[0] + pooled[1], tp=pooled[0], fp=pooled[1], fn=pooled[2],
                tn=counts[0]["tn"] if task == "binary" else "",
                precision=p, recall=r, f1=f1,
                macro_precision=ratio(sum(row["precision"] for row in supported), len(supported)),
                macro_recall=ratio(sum(row["recall"] for row in supported), len(supported)),
                macro_f1=ratio(sum(row["f1"] for row in supported), len(supported)),
                supported_labels=len(supported),
                exact_match=ratio(sum(gold == pred for gold, pred in pairs), len(pairs)))
    return stat, counts


def bootstrap(pairs, baseline, task):
    def row_counts(gold, pred):
        return len(gold & pred), len(pred - gold), len(gold - pred)

    def f1_on_rows(counts, indices):
        tp = sum(counts[i][0] for i in indices)
        fp = sum(counts[i][1] for i in indices)
        fn = sum(counts[i][2] for i in indices)
        return prf(tp, fp, fn)[2]

    strata = [list(range(len(pairs)))]
    if task == "binary":
        strata = [[i for i, (gold, _) in enumerate(pairs) if bool(gold) == present]
                  for present in (False, True)]
    current_counts = [row_counts(*row) for row in pairs]
    baseline_counts = [row_counts(*row) for row in baseline]
    rng = random.Random(SEED)
    deltas = []
    for _ in range(2000):
        indices = [rng.choice(group) for group in strata for _ in group]
        deltas.append(f1_on_rows(current_counts, indices) - f1_on_rows(baseline_counts, indices))
    deltas.sort()
    return deltas[49], deltas[1949]


def benchmark(out):
    reference = index(read("benchmark/benchmark.csv"), "URL")
    positive = index(read("benchmark/benchmark_before_non_ai_append.csv"), "URL")
    negative = index(read("benchmark/non_ai_150_sample.csv"), "html_url")
    if positive.keys() & negative.keys() or positive.keys() | negative.keys() != reference.keys():
        raise ValueError("Reference membership disagrees with the component files.")

    columns = {"function": "功能", "load": "加载方式", "supplier": "API"}
    reference_rows = []
    for repo, row in reference.items():
        for column in columns.values():
            if repo in positive and row[column] != positive[repo][column]:
                raise ValueError(f"Positive reference labels changed: {repo}")
            if repo in negative and labels(row[column]):
                raise ValueError(f"Unexpected attribute annotation for negative: {repo}")
        reference_rows.append(dict(repo=repo, is_llm=int(repo in positive),
                                   **{task: "|".join(map(str, sorted(reference_labels(col, row[col]))))
                                      for task, col in columns.items()},
                                   supplier_reference_note=row["API"] if row["API"] == "有音声api" else ""))
    write(out / "benchmark_reference.csv", reference_rows)

    specs = {
        "binary": ("llm_binary_method*.csv", "gt_is_llm", "pred_is_llm", 1),
        "function": ("func_eval_method*.csv", "_gt_func_ids", r"m\d_pred_func_ids", 17),
        "load": ("loadmode_eval_method*.csv", "加载方式", r"m\d_pred_loadmode_ids", 4),
        "supplier": ("api_eval_method*.csv", "gt_api_ids", "pred_api_ids", 8),
    }
    summaries, per_label, predictions, gaps, deltas, errors, comparisons = [], [], [], [], [], [], []
    for task, (pattern, gt_col, pred_pattern, maximum) in specs.items():
        universe = range(1, maximum + 1)
        gold = ({repo: {1} if repo in positive else set() for repo in reference}
                if task == "binary" else
                {repo: reference_labels(columns[task], reference[repo][columns[task]]) for repo in positive})
        known = {repo for repo, tags in gold.items() if task == "binary" or tags}
        baseline = None
        for path in sorted((ROOT / "benchmark/output").glob(pattern)):
            rows = index(read(path), "full_name")
            unscored = rows.keys() - known
            if unscored - {"artrajz/vits-simple-api"} or (unscored and task != "supplier"):
                raise ValueError(f"Unexpected unscored repository in {path.name}")
            pred_col, = [key for key in next(iter(rows.values())) if re.fullmatch(pred_pattern, key)]
            for repo, tags in gold.items():
                if repo not in rows:
                    gaps.append(dict(task=task, method=path.stem, repo=repo,
                                     reason="missing_prediction" if repo in known else
                                     "blank_attribute_reference_and_no_prediction"))
                    continue
                row = rows[repo]
                if repo_id(row["URL"]) != repo:
                    raise ValueError(f"Identifier mismatch in {path.name}: {repo}")
                if repo in unscored:
                    if row[gt_col] != reference[repo][columns[task]]:
                        raise ValueError(f"Supplier note mismatch in {path.name}: {repo}")
                    gaps.append(dict(task=task, method=path.stem, repo=repo,
                                     reason="nonnumeric_supplier_reference_note"))
                    continue
                embedded = labels(row[gt_col]) - {0} if task == "binary" else labels(row[gt_col])
                pred = labels(row[pred_col]) - {0} if task == "binary" else labels(row[pred_col])
                if embedded != tags or (tags | pred) - set(universe):
                    raise ValueError(f"Label mismatch in {path.name}: {repo}")
                predictions.append(dict(task=task, method=path.stem, repo=repo,
                                        reference="|".join(map(str, sorted(tags))),
                                        prediction="|".join(map(str, sorted(pred))),
                                        logged_error=int(bool(row.get("llm_error")))))
                if task == "binary" and tags != pred:
                    errors.append(dict(method=path.stem, repo=repo, error="FN" if tags else "FP",
                                       readme_cache=(ROOT / "data/readme_cache_07" /
                                                     (repo.replace("/", "___") + ".md")).name.casefold()
                                       in readme_names))
            if known - rows.keys():
                raise ValueError(f"Missing predictions on known references: {path.name}")
            pairs = [(gold[repo], labels(rows[repo][pred_col]) - {0}) for repo in sorted(known)]
            stat, label_stats = scores(pairs, universe, task)
            scope = "200_repository_reference" if task == "binary" else "nonempty_reference_positive"
            identity = dict(task=task, method=path.stem, scope=scope,
                            source=path.relative_to(ROOT).as_posix())
            summaries.append(dict(**identity, **stat))
            per_label.extend(dict(**identity, **label_stat) for label_stat in label_stats)
            if baseline is None:
                baseline = (path.stem, pairs, stat["f1"])
            else:
                lower, upper = bootstrap(pairs, baseline[1], task)
                deltas.append(dict(**identity, baseline=baseline[0], delta_f1=stat["f1"] - baseline[2],
                                   bootstrap_p025=lower, bootstrap_p975=upper, replicates=2000))

    submitted = {
        "binary": [(59, 46, 50), (71, 44, 50), (51, 45, 50)],
        "function": [(159, 94, 155), (86, 73, 155), (129, 100, 155)],
        "load": [(45, 37, 105), (73, 61, 105), (88, 82, 105)],
        "supplier": [(62, 51, 107), (86, 46, 107), (77, 66, 107)],
    }
    for summary in summaries:
        number = int(re.search(r"method(\d)", summary["method"])[1])
        claimed = submitted[summary["task"]][number - 1]
        observed = tuple(summary[key] for key in ("pred_pairs", "tp", "gold_pairs"))
        comparisons.append(dict(task=summary["task"], method=summary["method"],
                                paper_detected=claimed[0], paper_correct=claimed[1],
                                paper_gold=claimed[2], saved_detected=observed[0],
                                saved_correct=observed[1], saved_gold=observed[2],
                                counts_match=observed == claimed))
    for filename, rows in [
        ("benchmark_metrics.csv", summaries), ("benchmark_per_label.csv", per_label),
        ("benchmark_predictions_normalized.csv", predictions), ("benchmark_coverage_gaps.csv", gaps),
        ("benchmark_paired_deltas.csv", deltas), ("benchmark_binary_errors.csv", errors),
        ("benchmark_vs_submission.csv", comparisons),
    ]:
        write(out / filename, rows)
    return {"reference": len(reference), "reference_positive": len(positive),
            "reference_negative": len(negative), "prediction_files": len(summaries),
            "known_reference_repositories": {task: sum(bool(reference_labels(col, row[col]))
                                             for row in positive.values()) for task, col in columns.items()},
            "reference_pairs": {task: sum(len(reference_labels(col, row[col])) for row in positive.values())
                                for task, col in columns.items()}}


def ecosystem(out, released):
    paths = {
        "raw_legacy": ("legacy/repos_raw.jsonl", "full_name"),
        "raw_intermediate": ("artifacts/intermediate/repos_raw.jsonl", "full_name"),
        "benchmark_input": ("benchmark/final_repos_raw.csv", "full_name"),
        "legacy_score": ("legacy/final_repos.csv", "repo"),
        "working": ("legacy/final_repos_llm_updated.csv", "full_name"),
        "high": ("artifacts/reports/final_repos_high.csv", "full_name"),
        "functions": ("legacy/final_repos_functions_en.csv", "full_name"),
        "function_review": ("artifacts/reports/final_repos_functions_llm_review_deepseek.csv", "full_name"),
        "mode_compare": ("artifacts/reports/loadmode_compare_summary.csv", "full_name"),
        "mode_code": ("legacy/final_repos_loadmode_code.csv", "full_name"),
        "model_review": ("legacy/llm_review_summary.csv", "repo"),
        "risk_model_review": ("artifacts/intermediate/secrets_llm_review.csv", "full_name"),
    }
    if released:
        paths["released"] = (released.resolve(), "full_name")
    tables, row_counts = {}, {}
    for stage, (path, key) in paths.items():
        if str(path).endswith(".jsonl"):
            file = ROOT / path
            INPUTS.add(file)
            rows = [json.loads(line) for line in file.read_text(encoding="utf-8-sig").splitlines()
                    if line.strip()]
        else:
            rows = read(path)
        row_counts[stage] = len(rows)
        tables[stage] = ({repo_id(row[key]): row for row in rows} if stage == "raw_legacy"
                         else index(rows, key))
    working = tables["working"]
    high = {repo for repo, row in working.items() if row["confidence"].casefold() == "high"}
    if high != tables["high"].keys():
        raise ValueError("High confidence rows disagree with the saved subset.")
    if "released" in tables and tables["released"].keys() != working.keys():
        raise ValueError("Released repository IDs differ from the working table.")

    ledger, mode_pairs, function_pairs = [], [], []
    by_language, languages = Counter(), Counter()
    for repo in sorted(set().union(*[table.keys() for table in tables.values()])):
        row = working.get(repo, {})
        func = tables["functions"].get(repo, {})
        mode = tables["mode_compare"].get(repo, {})
        code = tables["mode_code"].get(repo, {})
        model_review = tables["model_review"].get(repo, {})
        valid_code_mode = code.get("primary_load_mode_code", "")
        tags = names(func.get("function_tags", ""))
        llm_modes = names(mode.get("mode_llm", ""))
        final_modes = llm_modes or names(mode.get("mode_rule", ""))
        ledger.append(dict(repo=repo,
                           **{stage: int(repo in table) for stage, table in tables.items()},
                           confidence=row.get("confidence", ""),
                           language=row.get("language", ""), function_label_count=len(tags),
                           local_primary_mode=valid_code_mode,
                           local_multilabel_mode_count=len(final_modes),
                           stored_model_review=model_review.get("ai_related", ""),
                           submitted_initial_membership="unknown", submitted_readme_membership="unknown",
                           independent_human_confirmation="unknown",
                           submitted_primary_mode_membership="unknown",
                           supplier_analysis_membership="unknown", historical_analysis_membership="unknown",
                           risk_analysis_membership="unknown",
                           function_exclusion_reason="unrecorded" if repo in working and not func else ""))
        if func:
            languages[func["language"]] += 1
        for tag in sorted(tags):
            by_language[func["language"], tag] += 1
            function_pairs.append(dict(repo=repo, language=func["language"], function=tag))
        for label in sorted(final_modes):
            mode_pairs.append(dict(repo=repo, mode=label, evidence_source="llm" if llm_modes else "rule",
                                   pushed_at=row.get("pushed_at", "")))

    write(out / "repository_sample_flow.csv", ledger)
    write(out / "function_repository_pairs.csv", function_pairs)
    write(out / "mode_repository_pairs.csv", mode_pairs)
    write(out / "language_function_counts.csv",
          [dict(language=lang, function=tag, repositories=by_language[lang, tag],
                language_repository_denominator=languages[lang],
                share=ratio(by_language[lang, tag], languages[lang]))
           for lang in sorted(languages) for tag in sorted({tag for _, tag in by_language})])
    combined = Counter((tag, mode["mode"]) for mode in mode_pairs
                       for tag in names(tables["functions"].get(mode["repo"], {}).get("function_tags", "")))
    paired_repos = {row["repo"] for row in mode_pairs} & tables["functions"].keys()
    joint = [dict(function=tag, mode=mode, repositories=count,
                  joint_repository_denominator=len(paired_repos))
             for (tag, mode), count in sorted(combined.items())]
    write(out / "function_mode_cooccurrence.csv", joint)

    rng = random.Random(SEED)
    sample = sorted(rng.sample(sorted(working), 100))
    code_cache_names = {
        folder.name.casefold() for cache in (ROOT / "data/code_cache", ROOT / "legacy/code_cache")
        for folder in cache.iterdir() if folder.is_dir()
    }
    file_cache_names = {
        path.name.split("____", 1)[0].casefold()
        for folder in (ROOT / "data").glob("file_cache*") for path in folder.iterdir() if path.is_file()
    }
    write(out / "positive_review_pending.csv",
          [dict(review_id=f"P{i:03}", repo=repo, url=working[repo]["html_url"],
                readme_cached=repo.replace("/", "___") + ".md" in readme_names,
                dependency_or_config_cached=repo.replace("/", "___") in file_cache_names,
                code_cached=repo.replace("/", "___") in code_cache_names,
                snapshot_sha="", reviewer_1="", reviewer_2="", adjudicated_label="",
                evidence_path_lines="", decision_reason="") for i, repo in enumerate(sample, start=1)])

    timed = tables["function_review"].values()
    timing_stats = {}
    for field in ("row_elapsed_sec", "llm_elapsed_sec", "llm_prompt_tokens",
                  "llm_completion_tokens", "llm_reasoning_tokens", "llm_total_tokens",
                  "llm_json_retry_attempt"):
        values = sorted(float(row[field]) for row in timed if row.get(field))
        timing_stats[field] = dict(n=len(values), sum=sum(values),
                                   median=(values[(len(values)-1)//2] + values[len(values)//2])/2,
                                   p95=values[int((len(values)-1)*.95)])
    timing_stats["rows_with_error"] = sum(bool(row.get("llm_error")) for row in timed)
    timing_stats["model_counts"] = dict(Counter(row.get("llm_model") or "missing" for row in timed))
    (out / "historical_function_telemetry.json").write_text(
        json.dumps(timing_stats, indent=2) + "\n", encoding="utf-8")

    return dict(stage_rows=row_counts,
                stage_counts={stage: len(table) for stage, table in tables.items()},
                raw_ids_match_benchmark_input=tables["raw_legacy"].keys() == tables["benchmark_input"].keys(),
                working_join_counts={stage: len(working.keys() & table.keys())
                                     for stage, table in tables.items()},
                functions_without_high=len(tables["functions"].keys() - high),
                confidence=Counter(row["confidence"] for row in working.values()),
                working_languages=Counter(row["language"] for row in working.values()),
                function_rows_by_language=languages,
                function_pairs_by_language=Counter(row["language"] for row in function_pairs),
                function_rows_with_no_labels=sum(not names(r["function_tags"])
                                                 for r in tables["functions"].values()),
                llm_modes_present=sum(bool(names(r["mode_llm"])) for r in tables["mode_compare"].values()),
                code_primary_valid=sum(bool(row["primary_load_mode_code"])
                                       for row in tables["mode_code"].values()),
                code_primary_counts=Counter(row["primary_load_mode_code"] or "missing"
                                            for row in tables["mode_code"].values()),
                mode_pair_counts=Counter(row["mode"] for row in mode_pairs),
                unique_repos_with_modes=len({pair["repo"] for pair in mode_pairs}),
                mode_pairs_with_pushed_at=sum(bool(pair["pushed_at"]) for pair in mode_pairs),
                model_review=Counter(row["ai_related"] for row in tables["model_review"].values()),
                risk_model_review_levels=Counter(row["llm_risk_level"]
                                                 for row in tables["risk_model_review"].values()),
                risk_model_review_repos_with_findings=sum(
                    int(row["findings_count"]) > 0 for row in tables["risk_model_review"].values()))


readme_names = {path.name.casefold() for folder in (ROOT / "data").glob("readme_cache*")
                for path in folder.glob("*.md")}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=REVISION / "results")
    parser.add_argument("--released-csv", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    results = {"benchmark": benchmark(args.output), "ecosystem": ecosystem(args.output, args.released_csv)}
    (args.output / "audit_summary.json").write_text(
        json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    write(args.output / "input_hashes.csv",
          [dict(path=path.as_posix(), sha256=hashlib.sha256(path.read_bytes()).hexdigest())
           for path in sorted(INPUTS)])


if __name__ == "__main__":
    main()

