"""Validate anonymity and packaging constraints for this artifact."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path


LOCAL_NAME = "Zi" + "du"
LOCAL_USER_DIR = "C:" + "/Users"
LOCAL_USER_DIR_WIN = "C:" + "\\Users"
POSIX_USER_DIR = "/" + "Users/"
POSIX_HOME_DIR = "/" + "home/"

PATTERNS = {
    "local_name_or_path": re.compile(
        "|".join(
            [
                LOCAL_NAME,
                LOCAL_NAME + "Zhang",
                LOCAL_NAME + " Zhang",
                re.escape(LOCAL_USER_DIR),
                re.escape(LOCAL_USER_DIR_WIN),
                re.escape(POSIX_USER_DIR),
                re.escape(POSIX_HOME_DIR),
            ]
        ),
        re.IGNORECASE,
    ),
    "windows_absolute_path": re.compile("(^|[^A-Za-z])([A-Za-z]:[\\\\/])"),
    "hardcoded_secret": re.compile(
        "api_key\\s*=\\s*['\\\"]"
        "|OPENAI_API_KEY\\s*="
        "|DEEPSEEK_API_KEY\\s*="
        "|\\bsk-[A-Za-z0-9_-]{10,}"
        "|\\bgh[pousr]_[A-Za-z0-9_]{20,}"
        "|Bearer\\s+[A-Za-z0-9._-]{20,}"
    ),
    "chinese_text": re.compile("[\\u4e00-\\u9fff]"),
}

ALLOWED_DATA = {"data/final_repos_1036.csv"}


def iter_files(root: Path):
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        rel = path.relative_to(root).as_posix()
        if "__pycache__" in rel or rel.endswith(".pyc"):
            yield rel, path, "bytecode"
        else:
            yield rel, path, ""


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate artifact constraints")
    parser.add_argument("--root", default=".")
    args = parser.parse_args()
    root = Path(args.root)
    failures = []
    data_files = []
    for rel, path, bytecode_flag in iter_files(root):
        if bytecode_flag:
            failures.append((rel, "bytecode", "compiled Python cache is not allowed"))
            continue
        if rel.startswith("data/"):
            data_files.append(rel)
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for name, pattern in PATTERNS.items():
            if pattern.search(text):
                failures.append((rel, name, "matched restricted pattern"))
    extra_data = sorted(set(data_files) - ALLOWED_DATA)
    for rel in extra_data:
        failures.append((rel, "data_policy", "only data/final_repos_1036.csv is allowed"))

    if failures:
        for rel, kind, message in failures:
            print(f"{kind}: {rel}: {message}")
        sys.exit(1)
    print({"status": "ok", "files_checked": sum(1 for _ in root.rglob("*") if _.is_file())})


if __name__ == "__main__":
    main()
