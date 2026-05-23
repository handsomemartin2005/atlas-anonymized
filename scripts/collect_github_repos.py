"""Collect active GitHub repositories for the in-the-wild study.

The paper filters repositories by language, stars, and recent activity before
Atlas analysis. This script recreates that first collection step with the
GitHub REST search API.
"""

from __future__ import annotations

import argparse
import csv
import os
import time
from datetime import date
from pathlib import Path
from typing import Any

import requests
from tqdm import tqdm


API = "https://api.github.com/search/repositories"


def headers() -> dict[str, str]:
    token = os.getenv("GITHUB_TOKEN", "").strip()
    out = {"Accept": "application/vnd.github+json", "User-Agent": "atlas-repo-collector"}
    if token:
        out["Authorization"] = f"Bearer {token}"
    return out


def query_repositories(language: str, min_stars: int, pushed_after: str, page: int, per_page: int) -> dict[str, Any]:
    query = f"language:{language} stars:>={min_stars} pushed:>={pushed_after}"
    response = requests.get(
        API,
        headers=headers(),
        params={"q": query, "sort": "stars", "order": "desc", "page": page, "per_page": per_page},
        timeout=40,
    )
    response.raise_for_status()
    return response.json()


def normalize_row(item: dict[str, Any]) -> dict[str, Any]:
    return {
        "full_name": item.get("full_name", ""),
        "html_url": item.get("html_url", ""),
        "language": item.get("language", ""),
        "stars": item.get("stargazers_count", 0),
        "updated_at": item.get("updated_at", ""),
        "pushed_at": item.get("pushed_at", ""),
        "topics": "|".join(item.get("topics") or []),
    }


def collect(languages: list[str], min_stars: int, pushed_after: str, max_pages: int, per_page: int, delay: float) -> list[dict[str, Any]]:
    rows: dict[str, dict[str, Any]] = {}
    for language in languages:
        for page in tqdm(range(1, max_pages + 1), desc=f"collect {language}", unit="page"):
            data = query_repositories(language, min_stars, pushed_after, page, per_page)
            items = data.get("items") or []
            if not items:
                break
            for item in items:
                row = normalize_row(item)
                if row["full_name"]:
                    rows[row["full_name"]] = row
            if len(items) < per_page:
                break
            time.sleep(delay)
    return sorted(rows.values(), key=lambda r: (-int(r["stars"]), r["full_name"].lower()))


def main() -> None:
    parser = argparse.ArgumentParser(description="Collect GitHub repositories for Atlas")
    parser.add_argument("--languages", default="Python,Java,C++", help="Comma-separated GitHub language names")
    parser.add_argument("--min-stars", type=int, default=1000)
    parser.add_argument("--pushed-after", default="2023-08-01")
    parser.add_argument("--max-pages", type=int, default=10, help="GitHub search returns at most 1000 results per query")
    parser.add_argument("--per-page", type=int, default=100)
    parser.add_argument("--delay", type=float, default=1.0)
    parser.add_argument("--out", default="artifacts/intermediate/github_repositories.csv")
    args = parser.parse_args()

    languages = [item.strip() for item in args.languages.split(",") if item.strip()]
    rows = collect(languages, args.min_stars, args.pushed_after, args.max_pages, args.per_page, args.delay)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    fields = ["full_name", "html_url", "language", "stars", "updated_at", "pushed_at", "topics"]
    with out.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    print({"rows": len(rows), "out": out.as_posix(), "collected_at": date.today().isoformat()})


if __name__ == "__main__":
    main()
