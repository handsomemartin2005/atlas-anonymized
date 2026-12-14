"""Change only the treatment of yi, rag and phi on the frozen full README screen."""
import csv
import argparse
from collections import Counter
import hashlib
from pathlib import Path
import re
import sqlite3
import sys
import json

ROOT=Path(__file__).resolve().parent
SHORT={"yi","rag","phi"}
BOUND=re.compile(r"(?<![a-z0-9])(?:yi|rag|phi)(?![a-z0-9])",re.I|re.ASCII)
EXAMPLES=("storage","coverage","average","trying","copying","graphics","graphical")
WORDS={w:re.compile(r"(?<![a-z0-9])"+w+r"(?![a-z0-9])",re.I|re.ASCII) for w in EXAMPLES}


def write(path,rows):
    with path.open("w",encoding="utf-8",newline="") as dest:
        writer=csv.DictWriter(dest,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main(atlas_dir):
    sys.path.insert(0,str(atlas_dir.resolve()))
    from atlas.rules import LLM_KEYWORDS
    expected=json.loads((ROOT/"refresh_summary.json").read_text(encoding="utf-8"))["dictionary_file_sha256"]
    assert hashlib.sha256((atlas_dir/"atlas/rules.py").read_bytes()).hexdigest()==expected
    # Re-run the entire alternation: blocking "rag" can uncover an overlapping "agent".
    parts=[r"(?a:(?<![a-z0-9])"+re.escape(word)+r"(?![a-z0-9]))" if word in SHORT
           else re.escape(word) for word in LLM_KEYWORDS]
    revised=re.compile("|".join(parts),re.I)
    other=re.compile("|".join(re.escape(w) for w in LLM_KEYWORDS if w not in SHORT),re.I)
    with (ROOT/"repository_screening.csv").open(encoding="utf-8-sig",newline="") as f:
        manifest={int(r["repo_id"]):r for r in csv.DictReader(f)}
    db=sqlite3.connect(f"file:{(ROOT/'readme_snapshot.sqlite3').as_posix()}?mode=ro",uri=True)
    rows,stats=[],{}
    for rid,sha,status,data in db.execute("SELECT repo_id,commit_sha,status,content FROM readmes ORDER BY repo_id"):
        r=manifest[rid]
        assert sha==r["snapshot_sha"] and status==r["readme_status"]
        assert (hashlib.sha256(data).hexdigest() if data else "")==r["readme_sha256"]
        terms=set(filter(None,r["readme_keywords"].split("|")))
        short_only=bool(terms) and terms<=SHORT
        text=data.decode("utf-8","ignore")
        bounded=sorted(set(m[0].lower() for m in BOUND.finditer(text)))
        found=sorted({m[0].lower() for m in revised.finditer(text)})
        retained=bool(found)
        assert retained==bool(bounded or other.search(text))
        assert not retained or r["readme_screen"]=="candidate"
        lost=short_only and not retained
        words=[w for w,rx in WORDS.items() if lost and rx.search(text)]
        row=dict(repo_id=rid,snapshot_sha=sha,language=r["query_language"],readme_status=status,
                 original_keywords=r["readme_keywords"],short_only=int(short_only),
                 bounded_short_terms="|".join(bounded),revised_keywords="|".join(found),boundary_screen=int(retained),
                 lost_by_boundary=int(lost),illustrative_words="|".join(words))
        rows.append(row)
        for lang in (row["language"],"All"):
            c=stats.setdefault(lang,Counter())
            c.update(dict(eligible=1,original_hits=int(bool(terms)),short_only=int(short_only),
                          short_retained=int(short_only and retained),lost=int(lost),revised_hits=int(retained)))
            c.update(words)
    assert len(rows)==len(manifest)
    write(ROOT/"readme_boundary_by_repo.csv",rows)
    summary=[dict(language=lang,**{k:stats[lang][k] for k in ("eligible","original_hits","short_only","short_retained","lost","revised_hits",*EXAMPLES)})
             for lang in ("Python","Java","C++","All")]
    write(ROOT/"readme_boundary_summary.csv",summary)
    for r in summary:
        print(r)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--atlas-dir",type=Path,required=True)
    main(parser.parse_args().atlas_dir)
