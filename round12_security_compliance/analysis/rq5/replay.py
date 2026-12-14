"""Aggregate the RQ5 screens on the frozen December cohort (Python 3.11+, packaging).

Run with no arguments from the ATLAS checkout. --refresh-pypi refreshes only
release license metadata. The credential calculation runs entirely offline and
exports only cohort counts.
"""
import argparse
import csv
import json
import re
import sqlite3
import sys
import tomllib
import zlib
from collections import Counter
from pathlib import Path
from urllib.request import urlopen

from packaging.requirements import InvalidRequirement, Requirement
from packaging.utils import canonicalize_name

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[2]
PERMISSIVE = {"MIT", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause", "ISC", "Unlicense", "CC0-1.0", "0BSD"}
PACKAGES = {"pymupdf", "ultralytics"}


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def save_csv(name, rows, fields):
    with (OUT / name).open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def cache(folder, name):
    return sqlite3.connect((folder / name).resolve().as_uri() + "?mode=ro", uri=True)


def manifest(path, body):
    """Return structured project license fields and direct Python requirements."""
    try:
        if path in {"pyproject.toml", "Cargo.toml"}:
            doc = tomllib.loads(body)
            project = doc.get("project" if path == "pyproject.toml" else "package", {})
            poetry = doc.get("tool", {}).get("poetry", {})
            fields = [project.get("license"), poetry.get("license")]
            return fields, project.get("dependencies", []) if path == "pyproject.toml" else []
        if path == "package.json":
            return [json.loads(body).get("license")], []
        if path == "requirements.txt":
            return [], body.splitlines()
    except (ValueError, AttributeError):
        pass
    return [], []


def named_license(field):
    if isinstance(field, dict):
        field = field.get("text") or field.get("type")
    return isinstance(field, str) and field.strip().lower() not in {
        "", "unknown", "none", "noassertion", "see license in license",
    } and not field.strip().lower().startswith("see license in ")


def pinned_package(line):
    try:
        req = Requirement(re.split(r"\s+#", line.strip())[0])
    except InvalidRequirement:
        return None
    name = canonicalize_name(req.name)
    if name in PACKAGES and len(req.specifier) == 1:
        spec = next(iter(req.specifier))
        if spec.operator == "==" and "*" not in spec.version:
            return name, spec.version
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release", type=Path, default=ROOT / "round10_submission_candidate")
    parser.add_argument("--cache", type=Path, default=ROOT / "revision_2026-12-01/github_refresh_2026-12-01")
    parser.add_argument("--refresh-pypi", action="store_true")
    args = parser.parse_args()
    sys.path.insert(0, str(args.release / "released_static"))
    from atlas.evidence import Evidence
    from atlas.security import detect_plaintext_credentials
    from atlas.rules import SECRET_PATTERNS

    data = args.release / "full_update/source/Data"
    meta = read_csv(data / "cohort_metadata.csv")
    attrs = {r["repo_id"]: r for r in read_csv(data / "cohort_attributes.csv")}
    cohort = {r["repo_id"]: r["snapshot_sha"] for r in read_csv(data / "implementation_by_repo.csv")
              if r["any_marker"] == "1"}
    assert len(meta) == len(attrs) == len(cohort) == 1258
    totals = Counter()
    witnesses = {r["repo_id"]: r for r in read_csv(OUT / "readme_license_review.csv")}
    seen_witnesses = set()
    token_patterns = [pattern for group in SECRET_PATTERNS for pattern in group.compile()]
    pins = []
    impl = cache(args.cache, "implementation_snapshot.sqlite3")
    rd = cache(args.cache, "readme_snapshot.sqlite3")
    for row in meta:
        rid, sha = row["repo_id"], row["snapshot_sha"]
        assert cohort[rid] == attrs[rid]["snapshot_sha"] == sha
        license_id = row["github_license"]
        root_file = bool(row["root_license_paths"])
        recognized = license_id not in {"", "NOASSERTION"}
        missing = not root_file and not recognized
        totals.update({"repositories": 1, "root_file": root_file, "recognized": recognized,
                       "neither": missing, "environment_lookup": int(attrs[rid]["env_access_syntax"]),
                       "permissive": license_id in PERMISSIVE, "permissive_and_header":
                       license_id in PERMISSIVE and attrs[rid]["copyleft_spdx_header"] == "1"})
        readme_state, body = rd.execute(
            "select status,content from readmes where repo_id=? and commit_sha=?", (rid, sha)
        ).fetchone()
        assert readme_state in {"fetched", "absent"}
        files = [("README", "readme", "", body)] if readme_state == "fetched" else []
        for path, kind, oid, state, compressed in impl.execute(
            "select path,kind,oid,status,data from files join blobs using(oid) where id=? and sha=?",
            (rid, sha),
        ):
            assert state in {"verified", "pinned_prefix"}
            totals["prefix_files"] += state == "pinned_prefix"
            files.append((path, kind, oid, zlib.decompress(compressed)))
        found_in = set()
        unresolved = False
        declared = False
        for path, kind, oid, body in files:
            totals[kind + "_files"] += 1
            text = body.decode("utf-8", "replace")
            # The released detector accepts evidence records. Use the entire
            # retained file or prefix without the integration-keyword gate.
            item = Evidence("", kind, "", [], 1, 1, text)
            if detect_plaintext_credentials([item])["count"]:
                found_in.add(kind)
                if kind == "readme":
                    # Redacted review found two instructions to insert one's
                    # own key and one set of deliberately sequential examples.
                    def remove_example(match):
                        value = match.group().lower()
                        instruction = all(word in value for word in ("your", "openai", "key", "here"))
                        sequence = "abcdef" in value and "123456" in value
                        return "" if instruction or sequence else match.group()
                    for pattern in token_patterns:
                        item.context = pattern.sub(remove_example, item.context)
                unresolved |= bool(detect_plaintext_credentials([item])["count"])
            if kind == "readme" and rid in witnesses:
                witness = witnesses[rid]
                assert missing and witness["anchor"] in text.splitlines()[int(witness["line"]) - 1]
                seen_witnesses.add(rid)
            if kind != "manifest":
                continue
            fields, requirements = manifest(path, text)
            declared |= any(named_license(f) for f in fields)
            if license_id in PERMISSIVE:
                for line in requirements:
                    pin = pinned_package(line)
                    if pin:
                        pins.append(dict(repo_id=rid, snapshot_sha=sha, path=path, blob_oid=oid,
                                         repository_license=license_id, package=pin[0], version=pin[1]))
        totals["plaintext_candidates"] += bool(found_in)
        totals["unresolved_plaintext_candidates"] += unresolved
        for kind in found_in:
            totals["candidate_in_" + kind] += 1
        totals["neither_with_manifest_license"] += missing and declared
        totals["neither_with_manifest_or_readme_license"] += missing and (declared or rid in seen_witnesses)

    assert seen_witnesses == set(witnesses)
    totals["neither_with_readme_license"] = len(witnesses)
    pairs = sorted({(p["package"], p["version"]) for p in pins})
    if args.refresh_pypi:
        records = []
        for name, version in pairs:
            url = f"https://pypi.org/pypi/{name}/{version}/json"
            with urlopen(url, timeout=30) as response:
                info = json.load(response)["info"]
            assert canonicalize_name(info["name"]) == name and info["version"] == version
            records.append(dict(package=name, version=version, license=info.get("license"),
                                expression=info.get("license_expression") or "", source=url))
        save_csv("release_licenses.csv", records, ("package", "version", "license", "expression", "source"))
    releases = {(r["package"], r["version"]): r for r in read_csv(OUT / "release_licenses.csv")}
    assert set(releases) == set(pairs)
    reviewed = [p for p in pins if re.search(r"AGPL|AFFERO", releases[p["package"], p["version"]]["license"], re.I)]
    save_csv("dependency_pins.csv", reviewed,
             ("repo_id", "snapshot_sha", "path", "blob_oid", "repository_license", "package", "version"))
    totals["agpl_pin_repositories"] = len({p["repo_id"] for p in reviewed})
    totals["agpl_pin_releases"] = len({(p["package"], p["version"]) for p in reviewed})
    for name in PACKAGES:
        totals[name + "_repositories"] = len({p["repo_id"] for p in reviewed if p["package"] == name})
    save_csv("counts.csv", (dict(measure=k, count=v) for k, v in sorted(totals.items())), ("measure", "count"))
    print(dict(sorted(totals.items())))


if __name__ == "__main__":
    main()
