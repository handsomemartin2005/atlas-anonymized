"""Fetch lightweight GitHub artifacts for Atlas scanning.

The script downloads README files, dependency/configuration files, and a small
set of root or src code files for repositories listed in a CSV manifest. It
does not require a token, but setting GITHUB_TOKEN improves rate limits.
"""

from __future__ import annotations

import argparse
import base64
import csv
import time
from pathlib import Path
from typing import Any

import requests
from tqdm import tqdm


API = "https://api.github.com"
DEPENDENCY_FILES = [
    "requirements.txt",
    "pyproject.toml",
    "Pipfile",
    "environment.yml",
    "package.json",
    "Dockerfile",
    "docker-compose.yml",
    "pom.xml",
    "build.gradle",
    "go.mod",
    "Cargo.toml",
]
CODE_EXTENSIONS = {".py", ".js", ".ts", ".java", ".go", ".rs", ".cpp", ".c", ".h"}


def repo_key(full_name: str) -> str:
    return full_name.strip().replace("/", "___")


def headers(token: str) -> dict[str, str]:
    out = {"Accept": "application/vnd.github+json", "User-Agent": "atlas-artifact-fetch"}
    if token:
        out["Authorization"] = f"Bearer {token}"
    return out


def get_json(url: str, token: str, delay: float) -> Any:
    time.sleep(delay)
    response = requests.get(url, headers=headers(token), timeout=30)
    if response.status_code == 404:
        return None
    response.raise_for_status()
    return response.json()


def decode_content(item: dict[str, Any]) -> bytes:
    if item.get("encoding") == "base64" and item.get("content"):
        return base64.b64decode(item["content"])
    return b""


def fetch_content(full_name: str, path: str, token: str, delay: float) -> bytes:
    item = get_json(f"{API}/repos/{full_name}/contents/{path}", token, delay)
    if isinstance(item, dict) and item.get("type") == "file":
        return decode_content(item)
    return b""


def list_dir(full_name: str, path: str, token: str, delay: float) -> list[dict[str, Any]]:
    suffix = f"/{path.strip('/')}" if path else ""
    data = get_json(f"{API}/repos/{full_name}/contents{suffix}", token, delay)
    return data if isinstance(data, list) else []


def read_manifest(path: Path) -> list[str]:
    with path.open("r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        if not reader.fieldnames:
            return []
        repo_col = next((col for col in ("full_name", "repo", "repository") if col in reader.fieldnames), reader.fieldnames[0])
        return [row[repo_col].strip() for row in reader if row.get(repo_col, "").strip()]


def write_blob(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def fetch_repo(full_name: str, out_root: Path, token: str, delay: float, max_code_files: int) -> dict[str, int]:
    root = out_root / repo_key(full_name)
    stats = {"readme": 0, "dependencies": 0, "code": 0}

    readme_meta = get_json(f"{API}/repos/{full_name}/readme", token, delay)
    if isinstance(readme_meta, dict):
        blob = decode_content(readme_meta)
        if blob:
            write_blob(root / "README.md", blob)
            stats["readme"] += 1

    for filename in DEPENDENCY_FILES:
        blob = fetch_content(full_name, filename, token, delay)
        if blob:
            write_blob(root / filename, blob)
            stats["dependencies"] += 1

    selected = []
    for directory in ("", "src"):
        for item in list_dir(full_name, directory, token, delay):
            if len(selected) >= max_code_files:
                break
            if item.get("type") == "file" and Path(item.get("name", "")).suffix.lower() in CODE_EXTENSIONS:
                rel = f"{directory}/{item['name']}".lstrip("/")
                selected.append(rel)
        if len(selected) >= max_code_files:
            break

    for rel in selected:
        blob = fetch_content(full_name, rel, token, delay)
        if blob:
            write_blob(root / rel, blob)
            stats["code"] += 1
    return stats


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch lightweight GitHub artifacts")
    parser.add_argument("--manifest", default="data/final_repos_1036.csv")
    parser.add_argument("--out", default="cache/repositories")
    parser.add_argument("--token", default="")
    parser.add_argument("--delay", type=float, default=0.2)
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--max-code-files", type=int, default=10)
    args = parser.parse_args()

    repos = read_manifest(Path(args.manifest))
    if args.limit:
        repos = repos[: args.limit]
    out_root = Path(args.out)
    totals = {"readme": 0, "dependencies": 0, "code": 0}
    for repo in tqdm(repos, desc="fetch", unit="repo"):
        stats = fetch_repo(repo, out_root, args.token, args.delay, args.max_code_files)
        for key, value in stats.items():
            totals[key] += value
    print(totals)


if __name__ == "__main__":
    main()
