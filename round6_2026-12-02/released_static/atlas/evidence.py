"""Repository-level LLM evidence extraction and confidence scoring."""

from __future__ import annotations

import csv
import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from .io import classify_source, context_around_line, first_match_line, iter_text_files, read_text
from .rules import EXCLUSION_KEYWORDS, LLM_KEYWORDS


@dataclass
class Evidence:
    repo: str
    source: str
    file_path: str
    hits: list[str]
    line_start: int
    line_end: int
    context: str
    extra: dict[str, Any] = field(default_factory=dict)


def _keyword_regex() -> re.Pattern[str]:
    escaped = [re.escape(word) for word in LLM_KEYWORDS]
    return re.compile("|".join(escaped), re.IGNORECASE)


def _excluded(text: str) -> bool:
    low = text.lower()
    return any(term.lower() in low for term in EXCLUSION_KEYWORDS)


def scan_repository(repo_path: str | Path, repo_name: str | None = None, context_window: int = 1200) -> list[Evidence]:
    root = Path(repo_path)
    if not root.exists():
        raise FileNotFoundError(f"Repository path not found: {root}")

    repo = repo_name or root.name
    matcher = _keyword_regex()
    evidence: list[Evidence] = []

    for path in iter_text_files(root):
        rel = path.relative_to(root).as_posix()
        text = read_text(path)
        if not text or _excluded(text):
            continue
        matches = list(matcher.finditer(text))
        if not matches:
            continue
        hits = sorted({m.group(0).lower() for m in matches})
        line_no = first_match_line(text, matches[0].start())
        start, end, context = context_around_line(text, line_no, context_window)
        evidence.append(
            Evidence(
                repo=repo,
                source=classify_source(rel),
                file_path=rel,
                hits=hits,
                line_start=start,
                line_end=end,
                context=context,
                extra={"match_count": len(matches)},
            )
        )
    return evidence


def score_evidence(evidence: list[Evidence], fresh: bool = False) -> dict[str, Any]:
    static_hits = sum(len(item.hits) for item in evidence if item.source not in {"issue", "commit"})
    dependency_hits = sum(len(item.hits) for item in evidence if item.source == "dependency")
    commit_hits = sum(len(item.hits) for item in evidence if item.source == "commit")
    issue_hits = sum(len(item.hits) for item in evidence if item.source == "issue")
    total_items = max(1, len(evidence))
    issue_hit_rate = issue_hits / total_items

    score = (
        3 * int(static_hits > 0)
        + 2 * min(dependency_hits, 3)
        + min(commit_hits, 2)
        + 3 * min(issue_hits, 5)
        + 2 * issue_hit_rate
        + int(fresh)
    )

    if static_hits >= 9 or score >= 9:
        confidence = "High"
    elif static_hits >= 3 or score >= 6:
        confidence = "Medium"
    else:
        confidence = "Low"

    return {
        "static_hits": static_hits,
        "dependency_hits": dependency_hits,
        "commit_hits": commit_hits,
        "issue_hits": issue_hits,
        "issue_hit_rate": round(issue_hit_rate, 4),
        "fresh": int(fresh),
        "score": round(score, 4),
        "confidence": confidence,
    }


def evidence_to_dicts(evidence: list[Evidence]) -> list[dict[str, Any]]:
    return [asdict(item) for item in evidence]


def write_json_report(path: str | Path, report: dict[str, Any]) -> None:
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")


def read_repo_list(csv_path: str | Path) -> list[str]:
    with Path(csv_path).open("r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        if not reader.fieldnames:
            return []
        candidates = ["full_name", "repo", "repository", "name", "project"]
        repo_col = next((col for col in candidates if col in reader.fieldnames), reader.fieldnames[0])
        return [row[repo_col].strip() for row in reader if row.get(repo_col, "").strip()]
