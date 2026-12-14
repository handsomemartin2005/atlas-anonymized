"""Replay endpoint gains on continuing file bytes from the two original, read-only blob caches."""
import argparse
from contextlib import ExitStack
from hashlib import sha1, sha256
import json
from pathlib import Path
import sqlite3
import sys
import zlib

from refresh_results import ROOT, labs, read, write

sys.path.insert(0, str(ROOT.parents[1] / "released_static"))
from atlas import evidence, io, rules

PATTERNS = {g.name: g.compile() for g in rules.SUPPLIER_RULES}
KEYWORDS = evidence._keyword_regex()


def load_blob(connections, oid):
    for con in connections:
        row = con.execute("select status, data, prefix_sha256 from blobs where oid=?", (oid,)).fetchone()
        if row and row[0] in {"verified", "pinned_prefix"}:
            data = zlib.decompress(row[1])
            assert sha256(data).hexdigest() == row[2]
            if row[0] == "verified":
                assert sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest() == oid
            return data, row[0]
    raise ValueError(f"Missing blob {oid}")


def replay(data, supplier):
    text = data[:400000].decode("utf8", "ignore")
    keyword = KEYWORDS.search(text)
    lo, hi, context = 0, 0, ""
    if keyword and not evidence._excluded(text):
        lo, hi, context = io.context_around_line(text, io.first_match_line(text, keyword.start()))
    patterns = PATTERNS[supplier]
    lines = sorted({io.first_match_line(text, m.start()) for p in patterns for m in p.finditer(text)})
    return dict(keyword_line=io.first_match_line(text, keyword.start()) if keyword else "",
                excluded=int(evidence._excluded(text)), window_start=lo, window_end=hi,
                rule_lines="|".join(map(str, lines)),
                detected=int(any(p.search(context) for p in patterns)))


def extract(connections):
    out = []
    for r in read("round8_endpoint_events.csv"):
        if r["event"] != "continuing_screened_path":
            continue
        for w in json.loads(r["path_evidence"]):
            if w["before_status"] != "screened" or w["after_status"] != "screened":
                continue
            row = {k: r[k] for k in ("repo_id", "repository", "supplier", "before_sha", "after_sha")}
            row["path"] = w["path"]
            for side in ("before", "after"):
                oid = w[side + "_blob"]
                bits, state = load_blob(connections, oid)
                details = replay(bits, r["supplier"])
                assert bool(details["detected"]) == (r["supplier"] in labs(w[side + "_labels"]))
                row.update({side + "_" + k: v for k, v in
                            dict(blob=oid, verification=state, cached_bytes=len(bits), **details).items()})
            out.append(row)
    write("round8_continuing_blob_audit.csv", out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("history_cache", type=Path)
    parser.add_argument("implementation_cache", type=Path)
    args = parser.parse_args()
    with ExitStack() as stack:
        connections = []
        for path in (args.history_cache, args.implementation_cache):
            db = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
            stack.callback(db.close)
            connections.append(db)
        extract(connections)
