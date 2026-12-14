# -*- coding: utf-8 -*-
from __future__ import annotations

import csv
import re
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "benchmark" / "output"
SUMMARY_CSV = OUT_DIR / "function_loadmode_deepseek_ablation_summary.csv"

COMBOS = [
    ("deepseek-v4-flash", "disabled"),
    ("deepseek-v4-flash", "enabled"),
    ("deepseek-v4-pro", "disabled"),
    ("deepseek-v4-pro", "enabled"),
]


def remove_old_outputs() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    patterns = [
        "func_eval_method*.csv",
        "loadmode_eval_method*.csv",
        "function_loadmode_deepseek_ablation_summary*.csv",
    ]
    removed = []
    for pattern in patterns:
        for path in OUT_DIR.glob(pattern):
            path.unlink()
            removed.append(path.name)
    print(f"[PREP] removed {len(removed)} function/loadmode output files", flush=True)
    for name in removed:
        print(f"  - {name}", flush=True)


def run_cmd(cmd: list[str]) -> int:
    print(f"[RUN] {' '.join(cmd)}", flush=True)
    code = subprocess.run(cmd, cwd=ROOT).returncode
    if code:
        print(f"[ERROR] command failed with code {code}", flush=True)
    return code


def parse_ids(value: str) -> set[str]:
    value = str(value or "").strip()
    if not value:
        return set()
    return set(re.findall(r"\d+", value))


def parse_loadmode_gold(value: str) -> set[str]:
    value = str(value or "").strip()
    if not value:
        return set()
    out = set()
    for part in value.replace("，", ",").replace("；", ";").split("|"):
        for piece in part.replace(";", ",").split(","):
            piece = piece.strip()
            if not piece:
                continue
            if piece[0].isdigit():
                out.add(piece[0])
    return out


def metrics(rows: list[dict[str, str]], gt_col: str, pred_col: str, task: str) -> dict[str, str]:
    detected = confirmed = gold = exact = 0
    for row in rows:
        if gt_col == "加载方式":
            gt = parse_loadmode_gold(row.get(gt_col, ""))
        else:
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
        "n": str(len(rows)),
        "gold_labels": str(gold),
        "#D": str(detected),
        "#C": str(confirmed),
        "precision": f"{precision * 100:.2f}",
        "recall": f"{recall * 100:.2f}",
        "f1": f"{f1 * 100:.2f}",
        "exact_match": f"{(exact / len(rows) * 100) if rows else 0.0:.2f}",
    }


def read_rows(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def add_summary_row(rows: list[dict[str, str]], path: Path, task: str, method: str, model: str, thinking: str, gt_col: str, pred_col: str) -> None:
    if not path.exists():
        return
    row = metrics(read_rows(path), gt_col, pred_col, task)
    row.update({
        "method": method,
        "model": model,
        "thinking": thinking,
        "source_file": str(path),
    })
    rows.append(row)


def summarize() -> None:
    rows: list[dict[str, str]] = []

    add_summary_row(
        rows,
        OUT_DIR / "func_eval_method1_regex.csv",
        "Function",
        "RuleRegEx",
        "local",
        "none",
        "_gt_func_ids",
        "m1_pred_func_ids",
    )
    add_summary_row(
        rows,
        OUT_DIR / "loadmode_eval_method1_local_rules.csv",
        "LoadMode",
        "RuleRegEx",
        "local",
        "none",
        "加载方式",
        "m1_pred_loadmode_ids",
    )

    for model, thinking in COMBOS:
        suffix = f"_{model.replace('-', '_')}_thinking_{thinking}"
        label_model = model.replace("-", "_")
        add_summary_row(
            rows,
            OUT_DIR / f"func_eval_method2_llm_url{suffix}.csv",
            "Function",
            "VanillaLLM",
            label_model,
            thinking,
            "_gt_func_ids",
            "m2_pred_func_ids",
        )
        add_summary_row(
            rows,
            OUT_DIR / f"func_eval_method3_llm_readme_prompt{suffix}.csv",
            "Function",
            "Atlas",
            label_model,
            thinking,
            "_gt_func_ids",
            "m3_pred_func_ids",
        )
        add_summary_row(
            rows,
            OUT_DIR / f"loadmode_eval_method2_llm_url{suffix}.csv",
            "LoadMode",
            "VanillaLLM",
            label_model,
            thinking,
            "加载方式",
            "m2_pred_loadmode_ids",
        )
        add_summary_row(
            rows,
            OUT_DIR / f"loadmode_eval_method3_llm_local_evidence{suffix}.csv",
            "LoadMode",
            "Atlas",
            label_model,
            thinking,
            "加载方式",
            "m3_pred_loadmode_ids",
        )

    fieldnames = [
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
    ]
    with SUMMARY_CSV.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    print(f"[SUMMARY] wrote: {SUMMARY_CSV}", flush=True)


def run_function_ablation() -> int:
    code = 0
    code |= run_cmd([sys.executable, str(ROOT / "benchmark" / "function.py"), "--run", "m1"])
    for model, thinking in COMBOS:
        print(f"\n[FUNCTION ABLATION] model={model} thinking={thinking}", flush=True)
        common = [
            "--llm-provider",
            "deepseek",
            "--deepseek-model",
            model,
            "--deepseek-thinking",
            thinking,
        ]
        code |= run_cmd([sys.executable, str(ROOT / "benchmark" / "function.py"), "--run", "m2", *common])
        code |= run_cmd([sys.executable, str(ROOT / "benchmark" / "function.py"), "--run", "m3", *common])
    return code


def run_loadmode_ablation() -> int:
    code = 0
    code |= run_cmd([sys.executable, str(ROOT / "benchmark" / "loadmode.py"), "--method", "1"])
    for model, thinking in COMBOS:
        print(f"\n[LOADMODE ABLATION] model={model} thinking={thinking}", flush=True)
        common = [
            "--llm-provider",
            "deepseek",
            "--deepseek-model",
            model,
            "--deepseek-thinking",
            thinking,
        ]
        code |= run_cmd([sys.executable, str(ROOT / "benchmark" / "loadmode.py"), "--method", "2", *common])
        code |= run_cmd([sys.executable, str(ROOT / "benchmark" / "loadmode.py"), "--method", "3", *common])
    return code


def main() -> None:
    remove_old_outputs()
    code = 0
    code |= run_function_ablation()
    code |= run_loadmode_ablation()
    summarize()
    if code:
        sys.exit(code)


if __name__ == "__main__":
    main()
