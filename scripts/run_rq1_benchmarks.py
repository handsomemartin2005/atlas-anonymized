"""Run RQ1-style benchmark methods for identification and characterization.

The script expects an external benchmark CSV. The artifact does not include
benchmark labels because the package only retains the 1,036-repository CSV.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

from tqdm import tqdm

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from atlas.evidence import scan_repository, score_evidence
from atlas.io import repo_cache_key
from atlas.llm_client import chat_json
from atlas.usage import build_llm_refinement_prompt, infer_functions, infer_load_modes, infer_suppliers, labels_from_summary
from benchmark.evaluate import evaluate_csv


def read_rows(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def repo_from_row(row: dict[str, str]) -> str:
    for key in ("full_name", "repo", "repository"):
        if row.get(key):
            return row[key].strip()
    url = row.get("URL", "") or row.get("html_url", "")
    marker = "github.com/"
    if marker in url:
        return url.split(marker, 1)[1].strip("/").replace(".git", "")
    return ""


def predict_rule(repo: str, cache_root: Path) -> dict[str, str]:
    repo_dir = cache_root / repo_cache_key(repo)
    if not repo_dir.exists():
        return {"full_name": repo, "error": "missing_cache"}
    evidence = scan_repository(repo_dir, repo_name=repo)
    confidence = score_evidence(evidence)
    return {
        "full_name": repo,
        "llm_integrated": "1" if confidence["confidence"] in {"High", "Medium"} else "0",
        "functions": "|".join(labels_from_summary(infer_functions(evidence))),
        "load_modes": "|".join(labels_from_summary(infer_load_modes(evidence))),
        "suppliers": "|".join(labels_from_summary(infer_suppliers(evidence))),
        "confidence": confidence["confidence"],
    }


def predict_vanilla_url(repo: str) -> dict[str, str]:
    prompt = (
        "Analyze this GitHub repository URL for LLM integration. Return strict JSON with keys "
        "llm_integrated, functions, load_modes, suppliers, and rationale. "
        f"URL: https://github.com/{repo}"
    )
    data = chat_json(prompt, timeout=180)
    return {
        "full_name": repo,
        "llm_integrated": "1" if data.get("llm_integrated") else "0",
        "functions": "|".join(data.get("functions") or []),
        "load_modes": "|".join(data.get("load_modes") or []),
        "suppliers": "|".join(data.get("suppliers") or []),
    }


def predict_atlas_llm(repo: str, cache_root: Path) -> dict[str, str]:
    repo_dir = cache_root / repo_cache_key(repo)
    if not repo_dir.exists():
        return {"full_name": repo, "error": "missing_cache"}
    evidence = scan_repository(repo_dir, repo_name=repo)
    data = chat_json(build_llm_refinement_prompt(repo, evidence), timeout=180)
    return {
        "full_name": repo,
        "llm_integrated": "1" if data.get("llm_integrated") else "0",
        "functions": "|".join(data.get("functions") or []),
        "load_modes": "|".join(data.get("load_modes") or []),
        "suppliers": "|".join(data.get("suppliers") or []),
    }


def write_rows(path: Path, rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = sorted({key for row in rows for key in row.keys()}) or ["full_name"]
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run RQ1 benchmark methods")
    parser.add_argument("--benchmark", required=True, help="External gold benchmark CSV")
    parser.add_argument("--cache-root", default="cache/repositories")
    parser.add_argument("--method", choices=["rule", "vanilla-url", "atlas-llm"], default="rule")
    parser.add_argument("--out", default="artifacts/benchmark/predictions.csv")
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--gold-col", default="", help="Optional gold column to evaluate")
    parser.add_argument("--pred-col", default="", help="Optional prediction column to evaluate")
    args = parser.parse_args()

    rows = read_rows(Path(args.benchmark))
    if args.limit:
        rows = rows[: args.limit]
    cache_root = Path(args.cache_root)
    predictions = []
    for row in tqdm(rows, desc=args.method, unit="repo"):
        repo = repo_from_row(row)
        if not repo:
            continue
        if args.method == "rule":
            predictions.append(predict_rule(repo, cache_root))
        elif args.method == "vanilla-url":
            predictions.append(predict_vanilla_url(repo))
        else:
            predictions.append(predict_atlas_llm(repo, cache_root))

    out = Path(args.out)
    write_rows(out, predictions)
    print({"out": out.as_posix(), "rows": len(predictions)})
    if args.gold_col and args.pred_col:
        metrics = evaluate_csv(args.benchmark, out, "full_name", args.gold_col, args.pred_col)
        print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    main()
