"""Validate the refreshed manifests and compare to the locally stored old candidate cohort."""
import csv
from collections import Counter
import hashlib
import json
from pathlib import Path
import re

from collect import END, LANGUAGES, OUT, START, save_json, write_csv
from screen import database, finalize, queued_rows


def load(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def verify():
    manifest = OUT / "github_repositories.csv"
    rows = load(manifest)
    repos = {int(row["repo_id"]): row for row in rows}
    assert len(repos) == len(rows)
    assert len({row["full_name"].casefold() for row in rows}) == len(rows)
    assert all(row["visibility"] == "public" for row in rows)
    assert all(START <= row["pushed_at"][:10] <= END for row in rows)
    assert all(int(row["stars"]) >= 1000 for row in rows)
    language_checks = OUT / "language_metadata_checks.json"
    checked = json.loads(language_checks.read_text(encoding="utf-8")) if language_checks.exists() else {}
    discrepancies = {row["repo_id"]: row for row in rows if row["language"] != row["query_language"]}
    assert discrepancies.keys() == checked.keys()
    assert all(checked[key]["predominant_language_by_bytes"] == row["query_language"]
               for key, row in discrepancies.items())
    by_language = Counter(row["query_language"] for row in rows)
    assert set(by_language) == set(LANGUAGES)

    ledger = load(OUT / "search_ledger.csv")
    expected = Counter()
    incomplete = []
    for row in ledger:
        expected[row["language"]] += int(row["reported"])
        if int(row["unique"]) != int(row["reported"]) or int(row["rows"]) != int(row["unique"]):
            incomplete.append(row["query"])

    with database() as db:
        assert db.execute("PRAGMA quick_check").fetchone() == ("ok",)
        assert repos == queued_rows()
        finalize(db, repos)
    screening = load(OUT / "repository_screening.csv")
    assert {row["repo_id"] for row in screening} == {row["repo_id"] for row in rows}
    assert len(screening) == len(rows)
    for row in screening:
        if row["readme_status"] in {"fetched", "absent"}:
            assert re.fullmatch(r"[0-9a-f]{40}", row["snapshot_sha"])
        else:
            assert row["readme_screen"] == "unknown"
        assert not row["readme_keywords"] or row["readme_screen"] == "candidate"
        assert not row["candidate_keywords"] or row["release_screen"] == "candidate"
    subsets = {
        "llm_candidate_manifest.csv": ("release_screen", "candidate"),
        "readme_only_candidates.csv": ("readme_screen", "candidate"),
        "readme_only_negatives.csv": ("readme_screen", "negative"),
        "unresolved_readmes.csv": ("readme_screen", "unknown"),
    }
    for name, (key, value) in subsets.items():
        assert [row for row in screening if row[key] == value] == load(OUT / name)

    old_path = OUT.parents[1] / "legacy/final_repos_llm_updated.csv"
    current_by_name = {row["full_name"].casefold(): row for row in screening}
    current_resolved = {row["resolved_name"].casefold(): row for row in screening if row["resolved_name"]}
    old = load(old_path)
    comparison = []
    for row in old:
        key = row["full_name"].casefold()
        match = current_by_name.get(key) or current_resolved.get(key)
        comparison.append(dict(old_repository=row["full_name"], old_confidence=row["confidence"],
                               old_pushed_at=row["pushed_at"],
                               current_repository=match["full_name"] if match else "",
                               current_repo_id=match["repo_id"] if match else "",
                               current_pushed_at=match["pushed_at"] if match else "",
                               current_readme_screen=match["readme_screen"] if match else "",
                               current_release_screen=match["release_screen"] if match else "",
                               current_snapshot_sha=match["snapshot_sha"] if match else ""))
    write_csv(OUT / "previous_1036_overlap.csv", comparison)
    search_report = json.loads((OUT / "search_summary.json").read_text(encoding="utf-8"))
    check = dict(collected_by_language=dict(by_language), reported_partition_totals=dict(expected),
                 initial_query_counts=search_report["initial_query_counts"],
                 incomplete_queries=incomplete,
                 partition_minus_manifest={lang: expected[lang] - by_language[lang] for lang in LANGUAGES},
                 language_metadata_discrepancies=len(discrepancies),
                 cohort_old_size=len(old),
                 cohort_old_matched_in_new_universe=sum(bool(row["current_repo_id"]) for row in comparison),
                 cohort_old_matched_readme_candidates=sum(row["current_readme_screen"] == "candidate"
                                                        for row in comparison),
                 cohort_old_matched_release_candidates=sum(row["current_release_screen"] == "candidate"
                                                         for row in comparison),
                 input_old_sha256=hashlib.sha256(old_path.read_bytes()).hexdigest())
    check["file_sha256"] = {path.name: hashlib.sha256(path.read_bytes()).hexdigest()
                            for path in (manifest, OUT / "repository_screening.csv",
                                         OUT / "search_ledger.csv", OUT / "readme_snapshot.sqlite3")}
    save_json(OUT / "verification.json", check)
    print(json.dumps(check, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    verify()

