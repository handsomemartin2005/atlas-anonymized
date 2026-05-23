"""Create RQ2-RQ5 aggregate tables from Atlas summary outputs."""

from __future__ import annotations

import argparse
import csv
import json
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path


def read_csv_rows(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def split_labels(value: str) -> list[str]:
    return [item for item in str(value or "").split("|") if item]


def quarter(value: str) -> str:
    if not value:
        return "unknown"
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return "unknown"
    return f"{dt.year}Q{((dt.month - 1) // 3) + 1}"


def counter_to_rows(kind: str, counter: Counter[str]) -> list[dict[str, str]]:
    return [{"kind": kind, "name": key, "count": str(value)} for key, value in sorted(counter.items())]


def main() -> None:
    parser = argparse.ArgumentParser(description="Aggregate Atlas results for RQ2-RQ5")
    parser.add_argument("--repos", default="data/final_repos_1036.csv", help="Released 1,036-repository CSV")
    parser.add_argument("--atlas-summary", default="artifacts/reports/atlas_summary.csv", help="Optional output from run_atlas_pipeline.py")
    parser.add_argument("--out-json", default="artifacts/reports/rq_summary.json")
    parser.add_argument("--out-csv", default="artifacts/reports/rq_counts.csv")
    args = parser.parse_args()

    repos = read_csv_rows(Path(args.repos))
    atlas_summary = read_csv_rows(Path(args.atlas_summary)) if Path(args.atlas_summary).exists() else []

    language_counts = Counter(row.get("language", "unknown") or "unknown" for row in repos)
    confidence_counts = Counter(row.get("confidence", row.get("Confidence", "unknown")) or "unknown" for row in repos)
    quarter_counts = Counter(quarter(row.get("pushed_at", "")) for row in repos)

    load_modes = Counter()
    suppliers = Counter()
    functions = Counter()
    risk_counts = Counter()
    if atlas_summary:
        for row in atlas_summary:
            load_modes.update(split_labels(row.get("load_modes", "")))
            suppliers.update(split_labels(row.get("suppliers", "")))
            functions.update(split_labels(row.get("functions", "")))
            if int(row.get("secret_findings", "0") or 0) > 0:
                risk_counts["plaintext_credentials"] += 1
            if row.get("missing_license", "").lower() == "true":
                risk_counts["missing_license"] += 1
            if row.get("copyleft_conflict", "").lower() == "true":
                risk_counts["copyleft_conflict"] += 1

    summary = {
        "repository_count": len(repos),
        "language_counts": dict(language_counts),
        "confidence_counts": dict(confidence_counts),
        "quarter_counts": dict(sorted(quarter_counts.items())),
        "load_mode_counts": dict(load_modes),
        "supplier_counts": dict(suppliers),
        "function_counts": dict(functions),
        "risk_counts": dict(risk_counts),
    }

    out_json = Path(args.out_json)
    out_csv = Path(args.out_csv)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")

    rows = []
    rows += counter_to_rows("language", language_counts)
    rows += counter_to_rows("confidence", confidence_counts)
    rows += counter_to_rows("quarter", quarter_counts)
    rows += counter_to_rows("load_mode", load_modes)
    rows += counter_to_rows("supplier", suppliers)
    rows += counter_to_rows("function", functions)
    rows += counter_to_rows("risk", risk_counts)
    with out_csv.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=["kind", "name", "count"])
        writer.writeheader()
        writer.writerows(rows)
    print({"json": out_json.as_posix(), "csv": out_csv.as_posix()})


if __name__ == "__main__":
    main()
