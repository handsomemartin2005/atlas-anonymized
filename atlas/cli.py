"""Command-line interface for the Atlas artifact."""

from __future__ import annotations

import argparse
import csv
import json
from collections import Counter
from pathlib import Path

from .evidence import read_repo_list, write_json_report
from .io import repo_cache_key
from .usage import analyze_repository


def cmd_scan(args: argparse.Namespace) -> None:
    report = analyze_repository(args.repo, repo_name=args.repo_name, use_llm=args.llm_refine)
    if args.out:
        write_json_report(args.out, report)
    else:
        print(json.dumps(report, indent=2, ensure_ascii=False))


def cmd_scan_list(args: argparse.Namespace) -> None:
    repos = read_repo_list(args.manifest)
    if args.limit:
        repos = repos[: args.limit]
    cache_root = Path(args.cache_root)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8") as fh:
        for repo in repos:
            repo_dir = cache_root / repo_cache_key(repo)
            if not repo_dir.exists():
                row = {"repo": repo, "error": f"cache directory not found: {repo_dir.as_posix()}"}
            else:
                row = analyze_repository(repo_dir, repo_name=repo, use_llm=args.llm_refine)
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"Wrote {len(repos)} repository reports to {out}")


def cmd_dataset_summary(args: argparse.Namespace) -> None:
    with Path(args.csv).open("r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        rows = list(reader)
    by_language = Counter(row.get("language", "") or "unknown" for row in rows)
    by_confidence = Counter(row.get("confidence", "") or row.get("Confidence", "") or "unknown" for row in rows)
    summary = {
        "rows": len(rows),
        "language_counts": dict(sorted(by_language.items())),
        "confidence_counts": dict(sorted(by_confidence.items())),
    }
    print(json.dumps(summary, indent=2, ensure_ascii=False))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Atlas replication utilities")
    sub = parser.add_subparsers(dest="command", required=True)

    scan = sub.add_parser("scan", help="Analyze one local repository directory")
    scan.add_argument("--repo", required=True, help="Path to the repository directory")
    scan.add_argument("--repo-name", default="", help="Optional owner/name identifier")
    scan.add_argument("--out", default="", help="Optional JSON output path")
    scan.add_argument("--llm-refine", action="store_true", help="Run optional LLM refinement using environment credentials")
    scan.set_defaults(func=cmd_scan)

    scan_list = sub.add_parser("scan-list", help="Analyze repositories from a CSV manifest and a local cache root")
    scan_list.add_argument("--manifest", default="data/final_repos_1036.csv")
    scan_list.add_argument("--cache-root", default="cache/repositories")
    scan_list.add_argument("--out", default="artifacts/reports/usage_reports.jsonl")
    scan_list.add_argument("--limit", type=int, default=0)
    scan_list.add_argument("--llm-refine", action="store_true")
    scan_list.set_defaults(func=cmd_scan_list)

    summary = sub.add_parser("dataset-summary", help="Summarize the released 1036-repository CSV")
    summary.add_argument("--csv", default="data/final_repos_1036.csv")
    summary.set_defaults(func=cmd_dataset_summary)

    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
