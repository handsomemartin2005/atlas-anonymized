"""Fetch README evidence pinned to a default-branch commit and replay ATLAS filtering."""
import csv
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import sys
import threading
import time

from collect import END, OUT, START, client, github, save_json


ARTIFACT = Path("C:/Users/A/Desktop/论文冲刺阶段/DSN/atlas-anonymized-7A8E")
sys.path.insert(0, str(ARTIFACT))
from atlas.rules import LLM_KEYWORDS


SCOPE = threading.local()
GRAPHQL = """
query($ids:[ID!]!){
  nodes(ids:$ids){ ... on Repository {
    databaseId nameWithOwner visibility
    defaultBranchRef{ name target{ ... on Commit{
      oid
      file(path:"README.md"){ name object{ ... on Blob{oid byteSize isBinary isTruncated text} } }
    } } }
  } }
}
"""
PATTERN = re.compile("|".join(re.escape(word) for word in LLM_KEYWORDS), re.IGNORECASE)
MAX_BYTES = 500_000


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def github_session():
    if not hasattr(SCOPE, "session"):
        SCOPE.session = client()
    return SCOPE.session


def preferred_readme(repo, sha):
    # Use GitHub's preferred README at the same commit for alternative names.
    # A 404 from this endpoint is distinct from a failed request.
    session = github_session()
    url = f"https://api.github.com/repos/{repo}/readme"
    for attempt in range(5):
        try:
            with session.get(url, params={"ref": sha}, timeout=45,
                             headers={"Accept": "application/vnd.github.raw+json"}, stream=True) as response:
                if response.status_code == 404:
                    return "absent", b""
                if response.status_code in (403, 429):
                    wait = response.headers.get("Retry-After")
                    reset = response.headers.get("X-RateLimit-Reset")
                    if response.headers.get("X-RateLimit-Remaining") == "0" and reset:
                        wait = max(int(wait or 0), int(reset) - int(time.time()) + 3)
                    print(f"README API rate limited. Waiting {wait or 60}s.", flush=True)
                    time.sleep(max(int(wait or 60), 1))
                    continue
                if response.status_code >= 500:
                    time.sleep(2 ** attempt)
                    continue
                response.raise_for_status()
                return "fetched", response.raw.read(MAX_BYTES, decode_content=True)
        except Exception:
            if attempt == 4:
                raise
            time.sleep(2 ** attempt)
    raise RuntimeError("README retries exhausted")


def resolve_batch(rows):
    # Keep GraphQL calls below the secondary rate limit across the worker pool.
    time.sleep(1.4)
    ids = [row["node_id"] for row in rows]
    doc = github(github_session(), "POST", "/graphql", json={"query": GRAPHQL, "variables": {"ids": ids}})
    nodes = (doc.get("data") or {}).get("nodes")
    if nodes is None or len(nodes) != len(rows):
        if len(rows) > 1:
            mid = len(rows) // 2
            return resolve_batch(rows[:mid]) + resolve_batch(rows[mid:])
        return [(int(rows[0]["repo_id"]), "", "", "", "", "github_unresolved", b"", now())]
    results = []
    for row, node in zip(rows, nodes):
        repo_id = int(row["repo_id"])
        name = (node or {}).get("nameWithOwner", "")
        branch = (node or {}).get("defaultBranchRef") or {}
        target = branch.get("target") or {}
        sha = target.get("oid", "")
        path = ""
        oid = ""
        if not node or (node.get("visibility") != "PUBLIC") or node["databaseId"] != repo_id:
            status, data = "github_unresolved", b""
        elif not sha:
            status, data = "default_branch_unresolved", b""
        else:
            entry = target.get("file") or {}
            blob = entry.get("object") or {}
            oid = blob.get("oid", "")
            if blob.get("text") is not None and not blob.get("isTruncated"):
                path = "README.md"
                status, data = "fetched", blob["text"].encode("utf-8")[:MAX_BYTES]
            else:
                try:
                    status, data = preferred_readme(name, sha)
                    if status == "fetched":
                        path = "GitHub preferred README"
                except Exception as exc:
                    print(f"README request failed for repository ID {repo_id}: {type(exc).__name__}", flush=True)
                    status, data = "request_failed", b""
        results.append((repo_id, name, branch.get("name", ""), sha,
                        f"{path}|{oid}", status, data, now()))
    return results


def database():
    db = sqlite3.connect(OUT / "readme_snapshot.sqlite3")
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("""CREATE TABLE IF NOT EXISTS readmes(
        repo_id INTEGER PRIMARY KEY, resolved_name TEXT, branch TEXT, commit_sha TEXT,
        path_and_blob_oid TEXT, status TEXT, content BLOB, retrieved_utc TEXT
    )""")
    return db


def queued_rows():
    manifest = OUT / "github_repositories.csv"
    if (OUT / "search_summary.json").exists():
        with manifest.open(encoding="utf-8-sig", newline="") as stream:
            return {int(row["repo_id"]): row for row in csv.DictReader(stream)}
    rows = {}
    for path in (OUT / "search_checkpoints").glob("*.json"):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            continue
        for row in data["rows"]:
            rows[int(row["repo_id"])] = row
    return rows


def write_table(path, rows, fields):
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def finalize(db, repos):
    results, counts = [], Counter()
    for repo_id, name, branch, sha, path_oid, status, data, observed in db.execute("SELECT * FROM readmes"):
        row = repos.get(repo_id)
        if not row:
            continue
        text = data.decode("utf-8", errors="ignore")
        readme_hits = {hit.group(0).lower() for hit in PATTERN.finditer(text)}
        # Retain the companion paper scope, which specifies README-only screening.
        release_text = " ".join([row["full_name"], row["topics"], text])
        release_hits = {hit.group(0).lower() for hit in PATTERN.finditer(release_text)}
        readme_state = "candidate" if readme_hits else ("negative" if status in {"fetched", "absent"} else "unknown")
        release_state = "candidate" if release_hits else ("negative" if status in {"fetched", "absent"} else "unknown")
        path, _, oid = path_oid.partition("|")
        counts[(row["query_language"], "initial")] += 1
        counts[(row["query_language"], f"readme_{readme_state}")] += 1
        counts[(row["query_language"], f"release_{release_state}")] += 1
        counts[(row["query_language"], f"status_{status}")] += 1
        results.append(dict(**row, resolved_name=name, snapshot_branch=branch, snapshot_sha=sha,
                            readme_path=path, readme_blob_oid=oid, readme_status=status,
                            readme_bytes=len(data), readme_sha256=hashlib.sha256(data).hexdigest() if data else "",
                            retrieved_utc=observed, readme_screen=readme_state,
                            readme_keywords="|".join(sorted(readme_hits)), release_screen=release_state,
                            candidate_keywords="|".join(sorted(release_hits))))
    if len(results) != len(repos):
        raise ValueError(f"Only {len(results)}/{len(repos)} repositories are accounted for")
    fields = list(results[0])
    write_table(OUT / "repository_screening.csv", results, fields)
    write_table(OUT / "llm_candidate_manifest.csv", [r for r in results if r["release_screen"] == "candidate"], fields)
    write_table(OUT / "readme_only_candidates.csv", [r for r in results if r["readme_screen"] == "candidate"], fields)
    write_table(OUT / "readme_only_negatives.csv", [r for r in results if r["readme_screen"] == "negative"], fields)
    write_table(OUT / "unresolved_readmes.csv", [r for r in results if r["readme_screen"] == "unknown"], fields)
    by_language = {lang: {metric: n for (group, metric), n in counts.items() if group == lang}
                   for lang in sorted({group for group, _ in counts})}
    save_json(OUT / "refresh_summary.json",
              dict(finished_utc=now(), pushed_start=START, pushed_end=END, stars_min=1000,
                   snapshot_repositories=len(results), by_language=by_language,
                   status_counts=dict(Counter(row["readme_status"] for row in results)),
                   readme_only=dict(Counter(row["readme_screen"] for row in results)),
                   released_filter=dict(Counter(row["release_screen"] for row in results)),
                   exactly_1000_stars=sum(int(row["stars"]) == 1000 for row in results),
                   dictionary_file_sha256=hashlib.sha256((ARTIFACT/"atlas/rules.py").read_bytes()).hexdigest()))
    print(f"README screening finished for {len(results)} repositories", flush=True)


def main():
    db = database()
    finished = {row[0] for row in db.execute("SELECT repo_id FROM readmes")}
    with ThreadPoolExecutor(max_workers=3) as pool:
        while True:
            repos = queued_rows()
            pending = [repo for key, repo in repos.items() if key not in finished]
            if not pending:
                if (OUT / "search_summary.json").exists():
                    break
                time.sleep(5)
                continue
            batches = [pending[i:i+32] for i in range(0, min(len(pending), 288), 32)]
            for batch_result in pool.map(resolve_batch, batches):
                with db:
                    db.executemany("INSERT OR REPLACE INTO readmes VALUES(?,?,?,?,?,?,?,?)", batch_result)
                finished.update(row[0] for row in batch_result)
            print(f"README rows checkpointed: {len(finished)}", flush=True)
    unresolved = {row[0] for row in db.execute(
        "SELECT repo_id FROM readmes WHERE status IN ('github_unresolved','request_failed')")}
    retry = [repo for key, repo in repos.items() if key in unresolved]
    if retry:
        print(f"Retrying {len(retry)} unresolved repositories individually", flush=True)
        for rows in (retry[i:i+16] for i in range(0, len(retry), 16)):
            with db:
                db.executemany("INSERT OR REPLACE INTO readmes VALUES(?,?,?,?,?,?,?,?)",
                               resolve_batch(rows))
    finalize(db, repos)
    db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    db.close()


if __name__ == "__main__":
    main()

