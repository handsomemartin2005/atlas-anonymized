"""Filter collected repositories into an LLM-candidate manifest.

This script matches the keyword-filtering step used before full Atlas analysis.
It can operate on repository metadata alone or on fetched README files when a
cache root is available.
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from atlas.io import repo_cache_key, read_text
from atlas.rules import LLM_KEYWORDS


def read_rows(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def keyword_pattern() -> re.Pattern[str]:
    return re.compile("|".join(re.escape(word) for word in LLM_KEYWORDS), re.IGNORECASE)


def read_cached_readme(cache_root: Path, full_name: str) -> str:
    root = cache_root / repo_cache_key(full_name)
    if not root.exists():
        return ""
    for name in ("README.md", "README.rst", "README.txt", "readme.md"):
        path = root / name
        if path.exists():
            return read_text(path, max_bytes=500_000)
    return ""


def main() -> None:
    parser = argparse.ArgumentParser(description="Build an LLM-candidate manifest")
    parser.add_argument("--repos", default="artifacts/intermediate/github_repositories.csv")
    parser.add_argument("--cache-root", default="cache/repositories")
    parser.add_argument("--out", default="artifacts/intermediate/llm_candidate_manifest.csv")
    args = parser.parse_args()

    rows = read_rows(Path(args.repos))
    cache_root = Path(args.cache_root)
    pattern = keyword_pattern()
    out_rows = []
    for row in rows:
        full_name = row.get("full_name", "")
        text = " ".join([row.get("full_name", ""), row.get("topics", ""), read_cached_readme(cache_root, full_name)])
        hits = sorted({match.group(0).lower() for match in pattern.finditer(text)})
        if hits:
            updated = dict(row)
            updated["candidate_keywords"] = "|".join(hits)
            out_rows.append(updated)

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    fields = list(rows[0].keys()) + ["candidate_keywords"] if rows else ["full_name", "candidate_keywords"]
    with out.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        writer.writerows(out_rows)
    print({"input_rows": len(rows), "candidate_rows": len(out_rows), "out": out.as_posix()})


if __name__ == "__main__":
    main()
