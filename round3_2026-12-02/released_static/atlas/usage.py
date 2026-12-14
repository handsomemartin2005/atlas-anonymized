"""Component resolution and LLM usage characterization."""

from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from .evidence import Evidence, evidence_to_dicts, scan_repository, score_evidence
from .rules import COMPONENT_RULES, FUNCTION_RULES, LOAD_MODE_RULES, SUPPLIER_RULES, RuleGroup
from .security import detect_license_risks, detect_plaintext_credentials


@dataclass
class RuleHit:
    label: str
    file_path: str
    source: str
    hits: list[str]


def _apply_rule_groups(evidence: list[Evidence], groups: list[RuleGroup]) -> list[RuleHit]:
    compiled = [(group.name, group.compile()) for group in groups]
    results: list[RuleHit] = []
    for item in evidence:
        text = item.context
        for label, patterns in compiled:
            hits = sorted({match.group(0) for pattern in patterns for match in pattern.finditer(text)})
            if hits:
                results.append(RuleHit(label=label, file_path=item.file_path, source=item.source, hits=hits[:20]))
    return results


def summarize_hits(hits: list[RuleHit]) -> dict[str, Any]:
    grouped: dict[str, dict[str, Any]] = defaultdict(lambda: {"count": 0, "files": set(), "examples": []})
    for hit in hits:
        bucket = grouped[hit.label]
        bucket["count"] += len(hit.hits)
        bucket["files"].add(hit.file_path)
        bucket["examples"].extend(hit.hits[:3])
    out: dict[str, Any] = {}
    for label, bucket in sorted(grouped.items()):
        out[label] = {
            "count": bucket["count"],
            "files": sorted(bucket["files"]),
            "examples": sorted(set(bucket["examples"]))[:10],
        }
    return out


def resolve_components(evidence: list[Evidence]) -> dict[str, Any]:
    return summarize_hits(_apply_rule_groups(evidence, COMPONENT_RULES))


def infer_load_modes(evidence: list[Evidence]) -> dict[str, Any]:
    return summarize_hits(_apply_rule_groups(evidence, LOAD_MODE_RULES))


def infer_suppliers(evidence: list[Evidence]) -> dict[str, Any]:
    return summarize_hits(_apply_rule_groups(evidence, SUPPLIER_RULES))


def infer_functions(evidence: list[Evidence]) -> dict[str, Any]:
    return summarize_hits(_apply_rule_groups(evidence, FUNCTION_RULES))


def build_llm_refinement_prompt(repo: str, evidence: list[Evidence], limit_chars: int = 12000) -> str:
    blocks = []
    used = 0
    for item in evidence:
        header = f"FILE: {item.file_path} | SOURCE: {item.source} | HITS: {', '.join(item.hits)}"
        body = item.context[:2000]
        block = f"{header}\n{body}"
        if used + len(block) > limit_chars:
            break
        blocks.append(block)
        used += len(block)

    return (
        "You are auditing an open-source repository for LLM integration. "
        "Use only the evidence below. Return strict JSON with keys: "
        "llm_integrated (boolean), load_modes (array), suppliers (array), functions (array), "
        "components (array), and rationale (short string).\n\n"
        f"Repository: {repo}\n\nEvidence:\n" + "\n\n---\n\n".join(blocks)
    )


def analyze_repository(repo_path: str | Path, repo_name: str | None = None, use_llm: bool = False) -> dict[str, Any]:
    evidence = scan_repository(repo_path, repo_name=repo_name)
    repo = repo_name or Path(repo_path).name
    report = {
        "repo": repo,
        "confidence": score_evidence(evidence),
        "components": resolve_components(evidence),
        "load_modes": infer_load_modes(evidence),
        "suppliers": infer_suppliers(evidence),
        "functions": infer_functions(evidence),
        "security": detect_plaintext_credentials(evidence),
        "license": detect_license_risks(Path(repo_path)),
        "evidence": evidence_to_dicts(evidence),
    }
    if use_llm:
        from .llm_client import chat_json

        report["llm_refinement"] = chat_json(build_llm_refinement_prompt(repo, evidence), timeout=180)
    return report


def labels_from_summary(summary: dict[str, Any]) -> list[str]:
    return sorted(summary.keys())
