"""File-system helpers for repository scanning."""

from __future__ import annotations

from pathlib import Path
from typing import Iterable

from .rules import DEPENDENCY_FILES, IGNORE_DIRS, TEXT_EXTENSIONS


def repo_cache_key(full_name: str) -> str:
    return str(full_name).strip().replace("/", "___")


def is_ignored(path: Path) -> bool:
    parts = {part.lower() for part in path.parts}
    return bool(parts & IGNORE_DIRS)


def is_text_candidate(path: Path) -> bool:
    name = path.name.lower()
    if name in DEPENDENCY_FILES:
        return True
    if name.startswith("readme") or name in {"license", "notice", "dockerfile"}:
        return True
    return path.suffix.lower() in TEXT_EXTENSIONS


def iter_text_files(root: Path) -> Iterable[Path]:
    root = root.resolve()
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        rel = path.relative_to(root)
        if is_ignored(rel):
            continue
        if is_text_candidate(path):
            yield path


def read_text(path: Path, max_bytes: int = 400_000) -> str:
    try:
        return path.read_bytes()[:max_bytes].decode("utf-8", "ignore")
    except OSError:
        return ""


def classify_source(relative_path: str) -> str:
    path = Path(relative_path)
    name = path.name.lower()
    suffix = path.suffix.lower()
    if name.startswith("readme"):
        return "readme"
    if name in DEPENDENCY_FILES:
        return "dependency"
    if name in {"dockerfile", "docker-compose.yml", "compose.yml"}:
        return "deployment"
    if suffix in {".yaml", ".yml", ".toml", ".ini", ".cfg", ".json", ".env", ".properties"}:
        return "configuration"
    if suffix in {".md", ".rst", ".txt"}:
        return "documentation"
    return "source"


def context_around_line(text: str, line_no: int, window: int = 1200) -> tuple[int, int, str]:
    lines = text.splitlines()
    start = max(1, line_no - window)
    end = min(len(lines), line_no + window)
    excerpt = "\n".join(lines[start - 1 : end])
    return start, end, excerpt


def first_match_line(text: str, match_start: int) -> int:
    return text.count("\n", 0, match_start) + 1
