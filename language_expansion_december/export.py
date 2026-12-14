"""Join pinned evidence on repository ID and commit, then write the two nested cohorts."""
import csv
import hashlib
import json
import re
import tempfile
from collections import Counter, defaultdict
from pathlib import Path, PurePosixPath
from urllib.parse import quote
from zipfile import ZipFile

OUT = Path(__file__).resolve().parent
ROOT = OUT.parent
DATA = ROOT / "round10_submission_candidate/full_update/source/Data"
CACHE = Path(tempfile.gettempdir()) / "atlas-dec-nonpython-expansion"


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def write(name, records):
    with (OUT / name).open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=records[0].keys())
        writer.writeheader()
        writer.writerows(records)


def native(language, path):
    p = PurePosixPath(path)
    if language == "Java":
        return p.name == "pom.xml" or p.suffix.lower() in {".java", ".kt", ".kts", ".gradle"}
    return p.name in {"CMakeLists.txt", "vcpkg.json", "conanfile.txt", "conanfile.py"} or p.suffix.lower() in {".cpp", ".cxx", ".cc", ".c", ".h", ".hpp", ".hh", ".hxx", ".cmake"}


def context(path):
    parts = PurePosixPath(path.lower()).parts
    for label, pattern in [("test/benchmark", r"tests?|testing|benchmarks?|fixtures?"),
                           ("example/tutorial", r"examples?|samples?|demos?|tutorials?|cookbooks?"),
                           ("docs/tools", r"docs?|documentation|tools?|scripts?"),
                           ("vendor", r"third.party|vendors?|external|externals|3rdparty")]:
        if any(re.search(r"(?:^|[-_.])(?:" + pattern + r")(?:$|[-_.])", part) for part in parts):
            return label
    return "unmarked_path"


def main():
    frame = {r["repo_id"]: r for r in rows(DATA / "repository_screening.csv")}
    base = {r["repo_id"] for r in rows(DATA / "implementation_by_repo.csv") if r["any_marker"] == "1"}
    assert len(frame) == 15299 and len(base) == 1258
    evidence = defaultdict(dict)
    queue = rows(OUT / "candidate_queue.csv")
    if (OUT / "additional_queue.csv").exists():
        queue += rows(OUT / "additional_queue.csv")
    jobs = {r["repo_id"]: r for r in queue}
    assert len(queue) == len(jobs)
    def add(rid, sha, path, blob, rule, marker, locator, source):
        f = frame[rid]
        assert f["snapshot_sha"] == sha and f["query_language"] in {"C++", "Java"}
        assert re.fullmatch("[0-9a-f]{40}", blob)
        repo = f["resolved_name"] or f["full_name"]
        url = f"https://github.com/{repo}/blob/{sha}/" + quote(path)
        if re.fullmatch(r"L[1-9]\d*", locator):
            url += "#" + locator
        key = (path, rule, marker, locator)
        evidence[rid].setdefault(key, dict(repo_id=rid, repo=repo, language=f["query_language"], sha=sha,
            path=path, blob=blob, rule=rule, marker=marker, locator=locator,
            native_ecosystem=int(native(f["query_language"], path)), path_context=context(path), source=source, url=url))

    for w in rows(DATA / "implementation_markers.csv"):
        rid = w["repo_id"]
        if rid in base and frame[rid]["query_language"] != "Python":
            add(rid, w["snapshot_sha"], w["path"], w["blob_oid"], "released_grammar", w["component"], w["locator"], "original_sample")
    stats = {}
    for r in queue:
        rid, sha = r["repo_id"], r["sha"]
        assert rid not in base and frame[rid]["query_language"] == r["language"]
        first = json.loads((CACHE / "results" / (sha + ".json")).read_text())
        assert first["repo_id"] == rid and first["sha"] == sha
        deepfile = CACHE / "deep" / (sha + ".json")
        deep = json.loads(deepfile.read_text()) if deepfile.exists() else {}
        if deep:
            assert deep["repo_id"] == rid and deep["sha"] == sha
        stats[rid] = dict(first_checked=first["checked"], first_errors=first["errors"], tree_truncated=int(first["truncated"]),
                          archive_pass=int(bool(deep)), archive_checked=deep.get("checked", ""))
        for w, source in [(first["hit"], "recursive_priority")] + [(v, "archive_scan") for v in deep.get("best", {}).values()]:
            if w and w["rule"] == "released_grammar":
                add(rid, sha, w["path"], w["blob"], w["rule"], w["marker"], w["locator"], source)
    for path in [DATA / "depth_audit_files.csv", ROOT / "round11_review_revision/analysis/depth_extension_files.csv"]:
        for w in rows(path):
            rid = w["repo_id"]
            if w["markers"] and frame[rid]["query_language"] != "Python":
                for item in w["locators"].split("|"):
                    marker, loc = item.rsplit("@", 1)
                    add(rid, w["sha"], w["path"], w["blob"], "released_grammar", marker, loc, path.stem)
    historic = defaultdict(list)
    for w in rows(ROOT / "audit_97_language/scope_file_evidence.csv"):
        if w["kind"] == "released_grammar" and frame[w["id"]]["query_language"] != "Python":
            historic[w["id"]].append(w)
    for rid, witnesses in historic.items():
        sha = frame[rid]["snapshot_sha"]
        with ZipFile(Path(tempfile.gettempdir()) / "atlas-audit97-pinned" / (sha + ".zip")) as z:
            assert z.comment.decode() == sha
            prefix = z.namelist()[0].partition("/")[0] + "/"
            for w in witnesses:
                raw = z.read(prefix + w["path"])
                blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
                add(rid, w["sha"], w["path"], blob, w["kind"], w["marker"], w["locator"], "historic_97")
    review = OUT / "review_decisions.csv"
    if review.exists():
        for w in rows(review):
            if w["decision"] == "accept":
                add(w["repo_id"], w["sha"], w["path"], w["blob"], w["rule"], w["marker"], w["locator"], "source_review")
    def rank(w):
        return (w["path_context"] != "unmarked_path", -w["native_ecosystem"], len(w["path"]), w["path"], w["locator"])
    ledger = []
    members = []
    allfiles = []
    for rid in sorted(base | set(evidence), key=int):
        f = frame[rid]
        group = "baseline"
        if f["query_language"] != "Python":
            ws = sorted(evidence[rid].values(), key=rank)
            strict = [w for w in ws if w["rule"] == "released_grammar"]
            native_ws = [w for w in ws if w["native_ecosystem"]]
            selected = (strict or ws)[0]
            if rid not in base:
                group = "recovered_original_rule" if strict else "reviewed_additional_rule"
            ledger.append(dict(**selected, membership=group, native_evidence=int(bool(native_ws)),
                               native_evidence_url=native_ws[0]["url"] if native_ws else ""))
            allfiles.extend(ws)
        members.append(dict(repo_id=rid, repo=f["resolved_name"] or f["full_name"], sha=f["snapshot_sha"],
                            language=f["query_language"], membership=group))
    write("nonpython_repositories.csv", ledger)
    write("witnesses.csv", allfiles)
    write("cohort_membership.csv", members)
    membership = {r["repo_id"]: r["membership"] for r in members}
    write("queue_outcomes.csv", [dict(**r, **stats[r["repo_id"]], outcome=membership.get(r["repo_id"], "no_accepted_witness")) for r in queue])
    counts = Counter((r["language"], r["membership"]) for r in members)
    print(sorted(counts.items()))
    print("native evidence", Counter(r["language"] for r in ledger if r["native_evidence"]))
    print("queue",len(jobs),"archive pass",sum(r["archive_pass"] for r in stats.values()))
    assert set(base) <= set(membership) and len(ledger) + 1243 == len(members)


if __name__ == "__main__":
    main()
