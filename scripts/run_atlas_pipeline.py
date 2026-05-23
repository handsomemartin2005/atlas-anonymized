"""Run Atlas over a cached repository collection and export flat tables."""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

from tqdm import tqdm

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from atlas.evidence import read_repo_list
from atlas.io import repo_cache_key
from atlas.usage import analyze_repository, labels_from_summary


def flatten_report(report: dict) -> dict[str, str]:
    confidence = report.get("confidence", {})
    return {
        "full_name": report.get("repo", ""),
        "confidence": confidence.get("confidence", ""),
        "score": confidence.get("score", ""),
        "static_hits": confidence.get("static_hits", ""),
        "dependency_hits": confidence.get("dependency_hits", ""),
        "issue_hits": confidence.get("issue_hits", ""),
        "components": "|".join(labels_from_summary(report.get("components", {}))),
        "load_modes": "|".join(labels_from_summary(report.get("load_modes", {}))),
        "suppliers": "|".join(labels_from_summary(report.get("suppliers", {}))),
        "functions": "|".join(labels_from_summary(report.get("functions", {}))),
        "secret_findings": str(report.get("security", {}).get("count", 0)),
        "missing_license": str(report.get("license", {}).get("missing_license", "")),
        "copyleft_conflict": str(report.get("license", {}).get("copyleft_conflict", "")),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the Atlas pipeline on a cache root")
    parser.add_argument("--manifest", default="data/final_repos_1036.csv")
    parser.add_argument("--cache-root", default="cache/repositories")
    parser.add_argument("--reports-jsonl", default="artifacts/reports/atlas_reports.jsonl")
    parser.add_argument("--summary-csv", default="artifacts/reports/atlas_summary.csv")
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--llm-refine", action="store_true")
    args = parser.parse_args()

    repos = read_repo_list(args.manifest)
    if args.limit:
        repos = repos[: args.limit]
    cache_root = Path(args.cache_root)
    jsonl = Path(args.reports_jsonl)
    csv_out = Path(args.summary_csv)
    jsonl.parent.mkdir(parents=True, exist_ok=True)
    csv_out.parent.mkdir(parents=True, exist_ok=True)

    flat_rows = []
    with jsonl.open("w", encoding="utf-8") as fh:
        for repo in tqdm(repos, desc="atlas", unit="repo"):
            repo_dir = cache_root / repo_cache_key(repo)
            if repo_dir.exists():
                report = analyze_repository(repo_dir, repo_name=repo, use_llm=args.llm_refine)
            else:
                report = {"repo": repo, "error": f"cache directory not found: {repo_dir.as_posix()}"}
            fh.write(json.dumps(report, ensure_ascii=False) + "\n")
            if "error" not in report:
                flat_rows.append(flatten_report(report))

    fields = [
        "full_name",
        "confidence",
        "score",
        "static_hits",
        "dependency_hits",
        "issue_hits",
        "components",
        "load_modes",
        "suppliers",
        "functions",
        "secret_findings",
        "missing_license",
        "copyleft_conflict",
    ]
    with csv_out.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        writer.writerows(flat_rows)
    print({"reports": jsonl.as_posix(), "summary": csv_out.as_posix(), "rows": len(flat_rows)})


if __name__ == "__main__":
    main()
