"""Security and license checks used for RQ5 style analysis."""

from __future__ import annotations

import math
import re
from pathlib import Path
from typing import Any

from .evidence import Evidence
from .io import iter_text_files, read_text
from .rules import PLACEHOLDER_PATTERNS, SECRET_PATTERNS


def _entropy(value: str) -> float:
    if not value:
        return 0.0
    counts = {ch: value.count(ch) for ch in set(value)}
    return -sum((count / len(value)) * math.log2(count / len(value)) for count in counts.values())


def _mask(value: str) -> str:
    if len(value) <= 10:
        return "*" * len(value)
    return f"{value[:4]}...{value[-4:]}"


def _looks_placeholder(value: str) -> bool:
    return any(pattern.search(value) for pattern in PLACEHOLDER_PATTERNS)


def detect_plaintext_credentials(evidence: list[Evidence]) -> dict[str, Any]:
    findings = []
    compiled = [(group.name, group.compile()) for group in SECRET_PATTERNS]
    for item in evidence:
        for kind, patterns in compiled:
            for pattern in patterns:
                for match in pattern.finditer(item.context):
                    token = match.group(0)
                    if _looks_placeholder(token):
                        continue
                    if _entropy(token) < 3.0:
                        continue
                    findings.append(
                        {
                            "type": kind,
                            "file_path": item.file_path,
                            "source": item.source,
                            "masked": _mask(token),
                        }
                    )
    return {"count": len(findings), "findings": findings}


def _license_files(root: Path) -> list[Path]:
    names = {"license", "license.md", "license.txt", "copying", "notice"}
    return [p for p in root.iterdir() if p.is_file() and p.name.lower() in names]


def detect_license_risks(repo_path: Path) -> dict[str, Any]:
    if not repo_path.exists():
        return {"missing_license": True, "copyleft_conflict": False, "evidence_files": []}

    license_files = _license_files(repo_path)
    missing_license = not license_files
    license_text = "\n".join(read_text(path, max_bytes=100_000) for path in license_files).lower()
    declared_permissive = any(term in license_text for term in ("mit license", "apache license", "bsd license"))

    copyleft_files = []
    copyleft_pattern = re.compile(r"\b(agpl|gpl|lgpl|gnu general public license)\b", re.IGNORECASE)
    for path in iter_text_files(repo_path):
        rel = path.relative_to(repo_path).as_posix()
        if rel.lower() in {p.name.lower() for p in license_files}:
            continue
        text = read_text(path, max_bytes=120_000)
        if copyleft_pattern.search(text):
            copyleft_files.append(rel)
            if len(copyleft_files) >= 25:
                break

    return {
        "missing_license": missing_license,
        "copyleft_conflict": bool(declared_permissive and copyleft_files),
        "evidence_files": copyleft_files,
    }
