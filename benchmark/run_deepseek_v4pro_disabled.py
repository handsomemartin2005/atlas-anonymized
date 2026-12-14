# -*- coding: utf-8 -*-
from __future__ import annotations

import csv
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BENCHMARK = ROOT / "benchmark" / "benchmark.csv"
BENCHMARK_POS_BACKUP = ROOT / "benchmark" / "benchmark_before_non_ai_append.csv"
NEG_SAMPLE = ROOT / "benchmark" / "non_ai_150_sample.csv"
OUT_DIR = ROOT / "benchmark" / "output"


OUTPUT_PATTERNS = [
    "func_eval_method*.csv",
    "loadmode_eval_method*.csv",
    "api_eval_method*.csv",
    "deepseek_v4pro_disabled_summary*.csv",
]

SUMMARY_CSV = OUT_DIR / "deepseek_v4pro_disabled_summary.csv"
SUFFIX = "_deepseek_v4_pro_thinking_disabled"


COMMANDS = [
    [
        sys.executable,
        str(ROOT / "benchmark" / "function.py"),
        "--run",
        "all",
        "--threshold",
        "2",
        "--llm-provider",
        "deepseek",
        "--deepseek-model",
        "deepseek-v4-pro",
        "--deepseek-thinking",
        "disabled",
    ],
    [
        sys.executable,
        str(ROOT / "benchmark" / "loadmode.py"),
        "--method",
        "0",
        "--llm-provider",
        "deepseek",
        "--deepseek-model",
        "deepseek-v4-pro",
        "--deepseek-thinking",
        "disabled",
    ],
    [
        sys.executable,
        str(ROOT / "benchmark" / "api.py"),
        "--method",
        "all",
        "--llm-provider",
        "deepseek",
        "--deepseek-model",
        "deepseek-v4-pro",
        "--deepseek-thinking",
        "disabled",
    ],
]


def restore_benchmark() -> None:
    """Restore benchmark labels: 50 labeled positive rows + 150 unlabeled negatives."""
    if not BENCHMARK_POS_BACKUP.exists() or not NEG_SAMPLE.exists():
        print("[WARN] benchmark backup/sample missing; skip benchmark restore.", flush=True)
        return

    with BENCHMARK_POS_BACKUP.open("r", encoding="utf-8-sig", newline="") as f:
        positive_rows = list(csv.DictReader(f))
    with NEG_SAMPLE.open("r", encoding="utf-8-sig", newline="") as f:
        negative_rows = list(csv.DictReader(f))

    BENCHMARK.with_name("benchmark_before_pipeline_restore.csv").write_text(
        BENCHMARK.read_text(encoding="utf-8-sig") if BENCHMARK.exists() else "",
        encoding="utf-8-sig",
    )

    with BENCHMARK.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["URL", "功能", "API", "加载方式"])
        writer.writeheader()
        for row in positive_rows:
            writer.writerow(
                {
                    "URL": row.get("URL", ""),
                    "功能": row.get("功能", ""),
                    "API": row.get("API", ""),
                    "加载方式": row.get("加载方式", ""),
                }
            )
        for row in negative_rows:
            writer.writerow({"URL": row.get("html_url", ""), "功能": "", "API": "", "加载方式": ""})

    print(f"[PREP] restored benchmark: {len(positive_rows)} positives + {len(negative_rows)} negatives", flush=True)


def clean_outputs() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    removed = []
    for pattern in OUTPUT_PATTERNS:
        for path in OUT_DIR.glob(pattern):
            if path.is_file():
                path.unlink()
                removed.append(path.name)
    print(f"[PREP] removed {len(removed)} old output files", flush=True)
    for name in removed:
        print(f"  - {name}", flush=True)


def parse_ids(value: str) -> set[str]:
    value = str(value or "").strip()
    if not value or value == "[]":
        return set()
    if value.startswith("[") and value.endswith("]"):
        return {x.strip() for x in value.strip("[]").split(",") if x.strip()}
    return {x.strip() for x in value.split("|") if x.strip()}


def evaluate_file(path: Path, task: str, method: str, gt_col: str, pred_col: str) -> dict[str, str]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))

    detected = confirmed = gold = exact = 0
    for row in rows:
        gt = parse_ids(row.get(gt_col, ""))
        pred = parse_ids(row.get(pred_col, ""))
        detected += len(pred)
        confirmed += len(gt & pred)
        gold += len(gt)
        exact += int(gt == pred)

    precision = confirmed / detected if detected else 0.0
    recall = confirmed / gold if gold else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {
        "task": task,
        "method": method,
        "n": str(len(rows)),
        "gold_labels": str(gold),
        "#D": str(detected),
        "#C": str(confirmed),
        "precision": f"{precision * 100:.2f}",
        "recall": f"{recall * 100:.2f}",
        "f1": f"{f1 * 100:.2f}",
        "exact_match": f"{(exact / len(rows) * 100) if rows else 0.0:.2f}",
        "source_file": str(path),
    }


def summarize_outputs() -> None:
    specs = [
        ("Role/Function", "RuleRegEx", OUT_DIR / "func_eval_method1_regex.csv", "_gt_func_ids", "m1_pred_func_ids"),
        ("Role/Function", "VanillaLLM", OUT_DIR / f"func_eval_method2_llm_url{SUFFIX}.csv", "_gt_func_ids", "m2_pred_func_ids"),
        ("Role/Function", "Atlas", OUT_DIR / f"func_eval_method3_llm_readme_prompt{SUFFIX}.csv", "_gt_func_ids", "m3_pred_func_ids"),
        ("Role/Function", "M4", OUT_DIR / f"func_eval_method4_llm_review_hardhits{SUFFIX}.csv", "_gt_func_ids", "m4_pred_func_ids"),
        ("Load-Mode", "RuleRegEx", OUT_DIR / "loadmode_eval_method1_local_rules.csv", "加载方式", "m1_pred_loadmode_ids"),
        ("Load-Mode", "VanillaLLM", OUT_DIR / f"loadmode_eval_method2_llm_url{SUFFIX}.csv", "加载方式", "m2_pred_loadmode_ids"),
        ("Load-Mode", "Atlas", OUT_DIR / f"loadmode_eval_method3_llm_local_evidence{SUFFIX}.csv", "加载方式", "m3_pred_loadmode_ids"),
        ("Supplier", "RuleRegEx", OUT_DIR / "api_eval_method1_local_regex.csv", "gt_api_ids", "pred_api_ids"),
        ("Supplier", "VanillaLLM", OUT_DIR / f"api_eval_method2_llm_url{SUFFIX}.csv", "gt_api_ids", "pred_api_ids"),
        ("Supplier", "Atlas", OUT_DIR / f"api_eval_method3_llm_local_evidence{SUFFIX}.csv", "gt_api_ids", "pred_api_ids"),
    ]

    summary_rows = []
    for task, method, path, gt_col, pred_col in specs:
        if path.exists():
            summary_rows.append(evaluate_file(path, task, method, gt_col, pred_col))
        else:
            summary_rows.append(
                {
                    "task": task,
                    "method": method,
                    "n": "",
                    "gold_labels": "",
                    "#D": "",
                    "#C": "",
                    "precision": "",
                    "recall": "",
                    "f1": "",
                    "exact_match": "",
                    "source_file": str(path),
                }
            )

    with SUMMARY_CSV.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=["task", "method", "n", "gold_labels", "#D", "#C", "precision", "recall", "f1", "exact_match", "source_file"],
        )
        writer.writeheader()
        writer.writerows(summary_rows)
    print(f"\n[SUMMARY] wrote: {SUMMARY_CSV}", flush=True)


def main() -> None:
    restore_benchmark()
    clean_outputs()

    failures: list[tuple[int, int]] = []
    for i, cmd in enumerate(COMMANDS, start=1):
        print(f"\n[RUN {i}/{len(COMMANDS)}] {' '.join(cmd)}", flush=True)
        proc = subprocess.run(cmd, cwd=ROOT)
        if proc.returncode != 0:
            failures.append((i, proc.returncode))
            print(f"[ERROR] step {i} failed with exit code {proc.returncode}; continuing.", flush=True)

    summarize_outputs()

    if failures:
        print("\n[DONE WITH ERRORS]", failures, flush=True)
        sys.exit(1)
    print("\n[DONE] function, loadmode, and api benchmarks completed.", flush=True)


if __name__ == "__main__":
    main()
