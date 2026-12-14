"""Extract constructor keyword names and argument shapes at the frozen call locators."""
import argparse
import ast
import sqlite3
from pathlib import Path

from audit_frozen_files import contents
from refresh_results import read, write


def extract(db):
    files = {(r["repo_id"], r["path"]): r for r in read("implementation_files.csv")}
    output = []
    for call in read("call_argument_audit.csv"):
        record = files[call["repo_id"], call["path"]]
        assert (record["snapshot_sha"], record["blob_oid"]) == (call["snapshot_sha"], call["blob_oid"])
        nodes = list(ast.walk(ast.parse(contents(db, record))))
        methods = [n for n in nodes if isinstance(n, ast.Call) and n.lineno == int(call["call_line"])
                   and ast.unparse(n.func).endswith("." + call["method"])]
        assert len(methods) == 1
        receiver = ast.unparse(methods[0].func).removesuffix("." + call["method"])
        candidates = []
        for node in nodes:
            if not isinstance(node, (ast.Assign, ast.AnnAssign)) or node.lineno != int(call["constructor_line"]):
                continue
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            if any(isinstance(t, ast.Name) and t.id == receiver for t in targets):
                candidates.append(node.value)
        assert len(candidates) == 1 and isinstance(candidates[0], ast.Call)
        ctor = candidates[0]
        keys = sorted(k.arg for k in ctor.keywords if k.arg is not None)
        unpack = any(k.arg is None for k in ctor.keywords)
        assert int(call["explicit_base_url"]) == int("base_url" in keys)
        assert int(call["keyword_unpack"]) == int(unpack)
        assert int(call["positional_args"]) == int(bool(ctor.args))
        output.append({**{k: call[k] for k in ("repo_id","snapshot_sha","path","blob_oid","constructor_line","call_line","interface","method")},
                       "keyword_names": "|".join(keys), "star_args": int(any(isinstance(n, ast.Starred) for n in ctor.args)),
                       "star_kwargs": int(unpack), "positional_count": len(ctor.args)})
    write("constructor_fields.csv", output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("implementation_db", type=Path)
    args = parser.parse_args()
    with sqlite3.connect(args.implementation_db.resolve().as_uri() + "?mode=ro", uri=True) as connection:
        extract(connection)

