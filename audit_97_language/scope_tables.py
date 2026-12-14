"""Build one audited record per legacy repository and per-file witnesses."""
from collections import Counter, defaultdict
from pathlib import PurePosixPath
from urllib.parse import quote
import json
import re
import sqlite3
from inventory import CACHE, DATA, OUT, ROOT, rows, save

base=rows(OUT/"round10_fate.csv")
outside={r["id"]:r for r in rows(OUT/"outside_search.csv")}
old={r["full_name"].lower():r for r in rows(ROOT/"legacy/final_repos_llm_updated.csv")}
legacy_overlap={r["old_repository"].lower():r for r in rows(ROOT/"revision_2026-12-01/github_refresh_2026-12-01/previous_1036_overlap.csv")}
all_rows=[]
files=[]
readmes=sqlite3.connect((ROOT/"revision_2026-12-01/github_refresh_2026-12-01/readme_snapshot.sqlite3").resolve().as_uri()+"?mode=ro",uri=True)
readme_terms=re.compile(r"\b(?:LLMs?|large language models?|OpenAI|ChatGPT|GPT-[345]|Ollama|Anthropic|LangChain4j|Spring AI|llama\.cpp|Gemini|DeepSeek)\b|大语言模型|大模型",re.I)
for r in base:
    s=old[r["old_repo"].lower()]
    m=outside.get(r["id"],{})
    extra={}
    evidence=[]
    readme_marker=readme_line=""
    if r["sha"]:
        record=json.loads((CACHE/"scope_v1"/(r["sha"]+".json")).read_text())
        assert record["id"]==r["id"]
        extra=record["counts"]
        evidence=record["evidence"]
        saved=readmes.execute("select content from readmes where repo_id=? and commit_sha=?",(r["id"],r["sha"])).fetchone()
        if saved:
            body=saved[0].decode("utf8","replace")
            hit=readme_terms.search(body)
            if hit:
                readme_marker=hit.group()
                readme_line=body.count("\n",0,hit.start())+1
    for e in evidence:
        anchor="#"+e["locator"] if e["locator"].startswith("L") else ""
        e["url"]="https://github.com/"+r["repo"]+"/blob/"+r["sha"]+"/"+quote(e["path"])+anchor
    files.extend(evidence)
    oldhits=[e for e in evidence if e["kind"]=="released_grammar"]
    assert any(e["scope"]=="sampled" for e in oldhits)==(r["stage"]=="positive")
    ex=[e for e in evidence if e["kind"]!="released_grammar" and not e["kind"].startswith("endpoint_text")]
    urls=[e for e in evidence if e["kind"].startswith("endpoint_text")]
    native=[e for e in oldhits if PurePosixPath(e["path"]).suffix.lower() in (".cpp",".h",".c")]
    jvm=[e for e in oldhits if e["path"].endswith((".java","pom.xml","build.gradle"))]
    srcmain=[e for e in jvm if "/src/main/java/" in "/"+e["path"]]
    candidates=srcmain or native or oldhits or ex or urls
    representative=min(candidates,key=lambda e:(len(e["path"]),e["path"])) if candidates else {}
    outcome=("outside_search" if not r["sha"] else "original_positive" if r["stage"]=="positive"
             else "same_grammar_recovered" if oldhits else "additional_rule_candidate" if ex
             else "endpoint_text_only" if urls else "unresolved")
    row=dict(**r,previous_name_join=legacy_overlap[r["old_repo"].lower()]["current_repo_id"],
             outside_observation=m.get("explanation",""),outside_observation_utc=m.get("observation_utc",""),
             audited_candidate=int(bool(r["sha"])),outcome=outcome,
             sampled_files_verified=extra.get("verified_sampled",0),
             java_main_files=extra.get("java_main_files",0),native_files=extra.get("native_files",0),
             same_grammar_shallow_uncapped=int(any(e["scope"]=="shallow_uncapped" for e in oldhits)),
             same_grammar_additional_path=int(any(e["scope"]=="additional_path" for e in oldhits)),
             same_grammar_jvm=int(bool(jvm)),same_grammar_java_main=int(bool(srcmain)),same_grammar_native=int(bool(native)),
             extended_in_original_files=int(any(e["scope"]=="sampled" for e in ex)),
             frozen_readme_term=readme_marker,frozen_readme_line=readme_line,
             chosen_path=representative.get("path",""),chosen_marker=representative.get("marker",""),
             evidence_url=representative.get("url",""),legacy_static_hits=s["llm_static_hits"],
             legacy_dep_hits=s["dep_hits_llm"],legacy_commit_hits=s["commit_hits_llm"],legacy_issue_hits=s["llm_issue_hits"])
    all_rows.append(row)
assert len(all_rows)==len({r["id"] for r in all_rows})==97
assert sum(r["audited_candidate"] for r in all_rows)==88
save(OUT/"scope_97_repositories.csv",all_rows)
save(OUT/"scope_file_evidence.csv",files)
ids=defaultdict(set)
with (ROOT/"legacy/repos_raw.jsonl").open(encoding="utf8") as stream:
    for line in stream:
        row=json.loads(line);ids[row["full_name"].lower()].add(str(row["id"]))
assert all(len(ids[n])==1 for n in old)
positive={r["repo_id"] for r in rows(DATA/"implementation_by_repo.csv") if r["any_marker"]=="1"}
overlap=[dict(old_repo=r["full_name"],old_language=r["language"],repo_id=next(iter(ids[n])),
              name_match_positive=int(legacy_overlap[n]["current_repo_id"] in positive),
              stable_id_positive=int(next(iter(ids[n])) in positive)) for n,r in old.items()]
assert len(overlap)==len({r["repo_id"] for r in overlap})==1036
save(OUT/"id_overlap_1036.csv",overlap)
for g in ("Java","C++"):
    group=[r for r in all_rows if r["old_language"]==g]
    new=[r for r in group if r["outcome"]=="same_grammar_recovered"]
    print(g,Counter(r["outcome"] for r in group))
    print("recoveries",Counter(r["stage"] for r in new),{k:sum(r[k] for r in new) for k in
          ("same_grammar_shallow_uncapped","same_grammar_java_main","same_grammar_jvm","same_grammar_native")})
    print("depth coverage",sum(r["java_main_files"]>0 for r in group),sum(r["native_files"]>0 for r in group))
print("name and id overlap",sum(r["name_match_positive"] for r in overlap),sum(r["stable_id_positive"] for r in overlap))
