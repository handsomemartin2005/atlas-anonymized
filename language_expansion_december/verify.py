"""Verify packaged membership and evidence. Use --online to replay representative witnesses."""
import argparse
import csv
import hashlib
import re
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path, PurePosixPath
from urllib.parse import quote
from urllib.request import Request, urlopen

BASE = Path(__file__).resolve().parent


def read(name):
    with (BASE / name).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def verify(online):
    members = read("cohort_membership.csv")
    by_id = {r["repo_id"]:r for r in members}
    assert len(by_id) == len(members)
    queue = read("queue_outcomes.csv")
    assert len(queue) == len({r["repo_id"] for r in queue})
    ledger = read("nonpython_repositories.csv")
    nonpy = {r["repo_id"] for r in members if r["language"] in {"Java", "C++"}}
    assert nonpy == {r["repo_id"] for r in ledger} and len(nonpy) == len(ledger)
    assert sum(r["membership"] == "baseline" for r in members) == 1258
    assert sum(r["language"] == "Python" for r in members) == 1243
    witnesses = read("witnesses.csv")
    proof = {(w["repo_id"], w["sha"], w["path"], w["blob"], w["marker"], w["locator"]) for w in witnesses}
    for w in ledger:
        assert tuple(w[k] for k in ("repo_id","sha","path","blob","marker","locator")) in proof
        assert w["sha"] == by_id[w["repo_id"]]["sha"]
        assert w["membership"] == by_id[w["repo_id"]]["membership"]
        assert re.fullmatch(r"[0-9a-f]{40}", w["blob"])
    for r in queue:
        assert r["outcome"] == by_id.get(r["repo_id"], {}).get("membership", "no_accepted_witness")
    print("Languages", dict(Counter(r["language"] for r in members)))
    print("Java + C++", len(ledger), "/", len(members), f"({len(ledger)/len(members):.4%})")
    print("Membership", dict(Counter(r["membership"] for r in members)))
    if not online:
        return
    import threading
    sys.path.insert(0, str(BASE / "parser"))
    sys.path.insert(0, str(BASE.parent / "round10_submission_candidate/github_refresh_2026-12-01"))
    from implementation_markers import specific
    lock = threading.Lock()
    decisions = {(w["repo_id"],w["path"]):w for w in read("review_decisions.csv")}
    manifests = set("pom.xml requirements.txt pyproject.toml Pipfile environment.yml package.json build.gradle go.mod Cargo.toml".split())
    def replay(w):
        url = f"https://raw.githubusercontent.com/{w['repo']}/{w['sha']}/{quote(w['path'])}"
        with urlopen(Request(url,headers={"User-Agent":"ATLAS-evidence-replay"}), timeout=45) as response:
            raw = response.read()
        oid = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        assert oid == w["blob"], w["url"]
        body = raw.decode("utf8","ignore")
        if w["rule"] == "released_grammar":
            name = PurePosixPath(w["path"]).name
            with lock:
                _, hits = specific(name, "manifest" if name in manifests else "code", body)
            assert (w["marker"], w["locator"]) in hits, w["url"]
        else:
            review = decisions[(w["repo_id"],w["path"])]
            for mark, loc in [("marker","locator"),("support_marker","support_locator")]:
                assert review[mark] in body.splitlines()[int(review[loc][1:])-1], w["url"]
    with ThreadPoolExecutor(8) as pool:
        list(pool.map(replay, ledger))
    print("Replayed every representative witness")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--online", action="store_true")
    verify(parser.parse_args().online)
