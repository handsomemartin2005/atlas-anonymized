"""Increase the recursive-tree file budget for repositories over the archive size limit."""
from concurrent.futures import ThreadPoolExecutor
import json
import zlib
from expand import CACHE, OUT, inspect, rows


def large(r):
    meta = CACHE / "trees" / (r["sha"] + ".z")
    if not meta.exists():
        return False
    tree = json.loads(zlib.decompress(meta.read_bytes()))
    return tree["truncated"] or sum(size for _, _, size in tree["files"]) > 320_000_000


if __name__ == "__main__":
    jobs = [r for r in rows(OUT / "candidate_queue.csv") if large(r)]
    with ThreadPoolExecutor(12) as pool:
        results = list(pool.map(lambda r: inspect(r, 80), jobs))
    print(len(jobs), "large trees", sum(bool(r["hit"]) for r in results), "with a first-pass witness")
