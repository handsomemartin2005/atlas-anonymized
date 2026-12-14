"""Collect the refreshed ATLAS GitHub search universe with resumable pages."""
import csv
import json
import math
import os
from pathlib import Path
import subprocess
import time

import requests


OUT = Path(__file__).resolve().parent
START = "2023-12-01"
END = "2026-12-01"
LANGUAGES = ("Python", "Java", "C++")
API = "https://api.github.com"


def token():
    return (os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
            or subprocess.check_output(["gh", "auth", "token", "--hostname", "github.com"],
                                       text=True).strip())


def client():
    session = requests.Session()
    session.headers.update({"Accept": "application/vnd.github+json",
                            "Authorization": f"Bearer {token()}",
                            "User-Agent": "atlas-research-collection"})
    return session


def github(session, method, route, **kwargs):
    for attempt in range(8):
        try:
            response = session.request(method, API + route, timeout=45, **kwargs)
        except requests.RequestException:
            if attempt == 7:
                raise
            time.sleep(min(30, 2 ** attempt))
            continue
        if response.ok:
            return response.json()
        limited = response.status_code == 429 or (
            response.status_code == 403 and (response.headers.get("X-RateLimit-Remaining") == "0"
                                            or "rate limit" in response.text.lower()))
        if limited:
            reset = response.headers.get("X-RateLimit-Reset")
            delay = int(response.headers.get("Retry-After", "0"))
            if response.headers.get("X-RateLimit-Remaining") == "0" and reset:
                delay = max(delay, int(reset) - int(time.time()) + 3)
            else:
                delay = max(delay, 60)
            print(f"GitHub rate limit on {route}. Waiting {delay}s.", flush=True)
            time.sleep(max(delay, 1))
        elif response.status_code >= 500:
            time.sleep(min(30, 2 ** attempt))
        else:
            response.raise_for_status()
    raise RuntimeError(f"Request retries exhausted: {route}")


def save_json(path, data):
    pending = path.with_suffix(path.suffix + ".tmp")
    pending.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    pending.replace(path)


def write_csv(path, rows):
    with path.open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def normalize(r, language):
    return dict(repo_id=r["id"], node_id=r["node_id"], full_name=r["full_name"],
                html_url=r["html_url"], language=r["language"], query_language=language,
                stars=r["stargazers_count"], visibility=r["visibility"],
                pushed_at=r["pushed_at"], updated_at=r["updated_at"],
                created_at=r["created_at"], default_branch=r["default_branch"],
                archived=int(r["archived"]), fork=int(r["fork"]),
                license=(r["license"] or {}).get("spdx_id", ""),
                topics="|".join(r["topics"]))


def collect():
    session = client()
    cache = OUT / "search_checkpoints"
    cache.mkdir(exist_ok=True)
    ledger, repos, totals = [], {}, {}
    last_request = 0.0
    search_calls = 0

    def page(language, low, high, number=1, refresh=False):
        nonlocal last_request, search_calls
        lang_slug = {"Python": "python", "Java": "java", "C++": "cpp"}[language]
        path = cache / f"{lang_slug}_{low}_{high}_{number}.json"
        if path.exists() and not refresh:
            return json.loads(path.read_text(encoding="utf-8"))
        star = f">={low}" if high is None else f"{low}..{high}"
        query = f"language:{language} is:public stars:{star} pushed:{START}..{END}"
        for attempt in range(4):
            time.sleep(max(0, 2.15 - (time.monotonic() - last_request)))
            last_request = time.monotonic()
            search_calls += 1
            response = github(session, "GET", "/search/repositories",
                              params={"q": query, "sort": "stars", "order": "desc",
                                      "page": number, "per_page": 100})
            if not response.get("incomplete_results"):
                data = dict(query=query, collected_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                            reported=response["total_count"],
                            rows=[normalize(item, language) for item in response["items"]])
                save_json(path, data)
                return data
            if attempt < 3:
                time.sleep(3)
        raise RuntimeError(f"GitHub marked results incomplete: {query}, page {number}")

    def collect_band(language, low, high, first):
        expected = first["reported"]
        if expected > 850 and low != high:
            raise ValueError("Band must be partitioned first")
        for attempt in range(3):
            if attempt:
                first = page(language, low, high, refresh=True)
                expected = first["reported"]
            pages = [first]
            for number in range(2, math.ceil(expected / 100) + 1):
                pages.append(page(language, low, high, number, refresh=bool(attempt)))
            items = [item for result in pages for item in result["rows"]]
            ids = {item["repo_id"] for item in items}
            if len(items) == len(ids) == expected or attempt == 2:
                break
            print(f"Rechecking mutable search band {first['query']}: {len(ids)}/{expected}", flush=True)
        ledger.append(dict(language=language, query=first["query"], reported=expected,
                           rows=len(items), unique=len(ids), pages=len(pages),
                           collected_utc=pages[-1]["collected_utc"]))
        for item in items:
            if item["visibility"] != "public":
                raise ValueError("Nonpublic result")
            repos.setdefault(item["repo_id"], item)
        print(f"{language} stars {low}..{high}: {len(ids)}/{expected}, pooled {len(repos)}", flush=True)

    def walk(language, low, high, first=None):
        first = first or page(language, low, high)
        if first["reported"] <= 850:
            collect_band(language, low, high, first)
            return
        if high is None:
            high = max(item["stars"] for item in first["rows"])
        if low == high:
            raise RuntimeError(f"More than 850 repositories have exactly {low} stars for {language}")
        mid = (low + high) // 2
        walk(language, low, mid)
        walk(language, mid + 1, high)

    for language in LANGUAGES:
        print(f"Collecting {language}", flush=True)
        totals[language] = page(language, 1000, None)["reported"]
        # Near-threshold stars are more common, so start with narrow ranges there.
        for low, high in ((1000, 1099), (1100, 1249), (1250, 1499), (1500, 1999),
                          (2000, 2999), (3000, 4999), (5000, 9999), (10000, None)):
            walk(language, low, high)
        write_csv(OUT / "search_ledger.csv", ledger)
        write_csv(OUT / "github_repositories.csv", sorted(repos.values(), key=lambda row: row["repo_id"]))
    save_json(OUT / "search_summary.json", dict(initial_query_counts=totals, unique=len(repos),
                                              search_calls_this_session=search_calls))
    print(f"Search finished: {len(repos)} unique repositories", flush=True)


if __name__ == "__main__":
    collect()

