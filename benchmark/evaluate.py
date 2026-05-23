"""Benchmark metric utilities for Atlas and baseline outputs.

This file intentionally contains no benchmark annotations. Provide your own
gold CSV and prediction CSV when reproducing RQ1.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
from pathlib import Path
from typing import Iterable


def parse_label_set(value: str) -> set[str]:
    text = str(value or "").strip()
    if not text:
        return set()
    return {part.strip() for part in re.split(r"[|,;]\s*|\s+", text) if part.strip()}


def micro_scores(gold: Iterable[set[str]], pred: Iterable[set[str]]) -> dict[str, float]:
    tp = fp = fn = 0
    detected = confirmed = 0
    for gold_set, pred_set in zip(gold, pred):
        tp += len(gold_set & pred_set)
        fp += len(pred_set - gold_set)
        fn += len(gold_set - pred_set)
        detected += len(pred_set)
        confirmed += len(gold_set & pred_set)
    precision = tp / max(1, tp + fp)
    recall = tp / max(1, tp + fn)
    f1 = 0.0 if precision + recall == 0 else 2 * precision * recall / (precision + recall)
    return {
        "detected": detected,
        "confirmed": confirmed,
        "micro_precision": round(precision * 100, 2),
        "micro_recall": round(recall * 100, 2),
        "micro_f1": round(f1 * 100, 2),
    }


def evaluate_csv(gold_csv: str | Path, pred_csv: str | Path, id_col: str, gold_col: str, pred_col: str) -> dict[str, float]:
    with Path(gold_csv).open("r", encoding="utf-8-sig", newline="") as fh:
        gold_rows = {row[id_col]: row for row in csv.DictReader(fh)}
    with Path(pred_csv).open("r", encoding="utf-8-sig", newline="") as fh:
        pred_rows = {row[id_col]: row for row in csv.DictReader(fh)}

    gold_sets = []
    pred_sets = []
    for item_id, gold_row in gold_rows.items():
        gold_sets.append(parse_label_set(gold_row.get(gold_col, "")))
        pred_sets.append(parse_label_set(pred_rows.get(item_id, {}).get(pred_col, "")))
    return micro_scores(gold_sets, pred_sets)


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate Atlas predictions against a gold CSV")
    parser.add_argument("--gold", required=True)
    parser.add_argument("--pred", required=True)
    parser.add_argument("--id-col", default="full_name")
    parser.add_argument("--gold-col", required=True)
    parser.add_argument("--pred-col", required=True)
    args = parser.parse_args()
    print(json.dumps(evaluate_csv(args.gold, args.pred, args.id_col, args.gold_col, args.pred_col), indent=2))


if __name__ == "__main__":
    main()
