# -*- coding: utf-8 -*-
from __future__ import annotations

import csv
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "benchmark" / "output"
SUMMARY_CSV = OUT_DIR / "supplier_deepseek_ablation_summary.csv"


def remove_old_supplier_outputs() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    removed = []
    for path in OUT_DIR.glob("api_eval_method*.csv"):
        path.unlink()
        removed.append(path.name)
    for path in OUT_DIR.glob("supplier_deepseek_ablation_summary*.csv"):
        path.unlink()
        removed.append(path.name)
    print(f"[PREP] removed {len(removed)} supplier output files", flush=True)
    for name in removed:
        print(f"  - {name}", flush=True)


def parse_ids(value: str) -> set[str]:
    value = str(value or "").strip()
    if not value:
        return set()
    return {x.strip() for x in value.split("|") if x.strip()}


def evaluate_csv(path: Path, method: str, model: str, thinking: str) -> dict[str, str]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))

    detected = confirmed = gold = exact = 0
    for row in rows:
        gt = parse_ids(row.get("gt_api_ids", ""))
        pred = parse_ids(row.get("pred_api_ids", ""))
        detected += len(pred)
        confirmed += len(gt & pred)
        gold += len(gt)
        exact += int(gt == pred)

    precision = confirmed / detected if detected else 0.0
    recall = confirmed / gold if gold else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {
        "task": "Supplier",
        "method": method,
        "model": model,
        "thinking": thinking,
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


def summarize() -> None:
    combos = [
        ("deepseek_v4_flash", "disabled"),
        ("deepseek_v4_flash", "enabled"),
        ("deepseek_v4_pro", "disabled"),
        ("deepseek_v4_pro", "enabled"),
    ]
    rows = []
    m1 = OUT_DIR / "api_eval_method1_local_regex.csv"
    if m1.exists():
        rows.append(evaluate_csv(m1, "RuleRegEx", "local", "none"))
    for model, thinking in combos:
        suffix = f"_{model}_thinking_{thinking}"
        m2 = OUT_DIR / f"api_eval_method2_llm_url{suffix}.csv"
        m3 = OUT_DIR / f"api_eval_method3_llm_local_evidence{suffix}.csv"
        if m2.exists():
            rows.append(evaluate_csv(m2, "VanillaLLM", model, thinking))
        if m3.exists():
            rows.append(evaluate_csv(m3, "Atlas", model, thinking))

    with SUMMARY_CSV.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "task",
                "method",
                "model",
                "thinking",
                "n",
                "gold_labels",
                "#D",
                "#C",
                "precision",
                "recall",
                "f1",
                "exact_match",
                "source_file",
            ],
        )
        writer.writeheader()
        writer.writerows(rows)
    print(f"[SUMMARY] wrote: {SUMMARY_CSV}", flush=True)


def main() -> None:
    remove_old_supplier_outputs()
    cmd = [
        sys.executable,
        str(ROOT / "benchmark" / "api.py"),
        "--method",
        "all",
        "--deepseek-ablation",
    ]
    print(f"[RUN] {' '.join(cmd)}", flush=True)
    code = subprocess.run(cmd, cwd=ROOT).returncode
    summarize()
    if code:
        sys.exit(code)


if __name__ == "__main__":
    main()
