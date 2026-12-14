"""Cross-check the extras denominator and every reported call against frozen bytes."""
import argparse
import ast
from collections import Counter, defaultdict
from hashlib import sha1, sha256
from pathlib import Path
import re
import sqlite3
import tomllib
import zlib
from urllib.parse import urlsplit

from packaging.requirements import Requirement, InvalidRequirement
from packaging.utils import canonicalize_name
from refresh_results import read, write, labs

PACKAGES = {
    "openai":{"openai","langchain-openai","llama-index-llms-openai"},
    "anthropic":{"anthropic","langchain-anthropic"},
    "mistral":{"mistralai","langchain-mistralai"},
    "cohere":{"cohere"}, "ollama":{"ollama","langchain-ollama","llama-index-llms-ollama"},
    "gemini":{"google-genai","google-generativeai","langchain-google-genai"}
}
def contents(db, item):
    oid=item["blob_oid"]
    raw=zlib.decompress(db.execute("select data from blobs where oid=?",(oid,)).fetchone()[0])
    assert sha256(raw).hexdigest()==item["prefix_sha256"]
    if len(raw)==int(item["bytes_total"]):
        assert sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==oid
    return raw

def extras(db,files,strategies):
    output=[];details=[]
    for rid,r in strategies.items():
        key=dict(repo_id=rid,snapshot_sha=r["snapshot_sha"]); f=files.get((rid,"pyproject.toml"))
        entry=dict(**key,blob_oid="",manifest="not_sampled",has_extras=0,family_names="",distinct_options=0)
        output.append(entry)
        if not f:continue
        assert f["snapshot_sha"]==r["snapshot_sha"]
        raw=contents(db,f);entry["blob_oid"]=f["blob_oid"]
        if len(raw)!=int(f["bytes_total"]):
            entry["manifest"]="partial";continue
        try:doc=tomllib.loads(raw.decode("utf-8"))
        except (ValueError,UnicodeError):
            entry["manifest"]="parse_failure";continue
        entry["manifest"]="parsed"
        groups=doc.get("project",{}).get("optional-dependencies",{})
        entry["has_extras"]=int(isinstance(groups,dict) and bool(groups))
        hits=[]
        for group,values in groups.items():
            tokens=set(re.split(r"[-_.]",group.lower()))
            for requirement in values:
                try: name=canonicalize_name(Requirement(requirement).name)
                except InvalidRequirement:continue
                for family,allow in PACKAGES.items():
                    if family in tokens and name in allow:
                        hits.append((group,family))
                        details.append(dict(**key,blob_oid=f["blob_oid"],group=group,package=name,family=family,
                                            purpose="optional_installation",runtime_choice="unresolved_from_manifest"))
        entry["family_names"]="|".join(sorted({family for _,family in hits}))
        entry["distinct_options"]=int(any(g!=h and v!=w for g,v in hits for h,w in hits))
    write("extras_coverage_audit.csv",output);write("extras_field_audit.csv",details)
    old={r["repo_id"] for r in strategies.values() if len(labs(r["named_install_options"]))>=2}
    new={r["repo_id"] for r in output if r["distinct_options"]}
    print("manifests",Counter(r["manifest"] for r in output),"with extras",sum(r["has_extras"] for r in output),
          "old and new",len(old),len(new),"disagreements",old^new)

def calls(db,files):
    output=[]
    for row in read("context_calls.csv"):
        f=files[row["repo_id"],row["path"]]
        assert (row["blob_oid"],row["snapshot_sha"])==(f["blob_oid"],f["snapshot_sha"])
        tr=ast.parse(contents(db,f));nodes=list(ast.walk(tr))
        imported=int(row["import_line"]);created=int(row["constructor_line"]); used=int(row["call_line"])
        aliases={}
        for node in nodes:
            if getattr(node,"lineno",None)==imported and isinstance(node,(ast.Import,ast.ImportFrom)):
                for a in node.names:
                    if isinstance(node,ast.ImportFrom):aliases[a.asname or a.name]=node.module+"."+a.name
                    else:aliases[a.asname or a.name.split(".")[0]]=a.name if a.asname else a.name.split(".")[0]
        def resolve(node):
            head,sep,tail=ast.unparse(node).partition(".")
            return aliases.get(head,head)+sep+tail
        bindings=[]
        for n in nodes:
            if isinstance(n,(ast.Assign,ast.AnnAssign)) and n.lineno==created and isinstance(n.value,ast.Call):
                if resolve(n.value.func)==row["constructor"]:
                    targets=n.targets if isinstance(n,ast.Assign) else [n.target]
                    bindings.extend((t.id,n.value) for t in targets if isinstance(t,ast.Name))
        matches=[(name,ctor) for name,ctor in bindings if any(isinstance(n,ast.Call) and n.lineno==used
                  and ast.unparse(n.func)==name+"."+row["method"] for n in nodes)]
        assert len(matches)==1,row
        _,ctor=matches[0]
        keys={k.arg for k in ctor.keywords}
        flags=dict(explicit_base_url=int("base_url" in keys),http_client=int("http_client" in keys),
                   http_options=int("http_options" in keys),vertexai=int("vertexai" in keys),
                   keyword_unpack=int(None in keys),positional_args=int(bool(ctor.args)))
        url_arg=next((k.value for k in ctor.keywords if k.arg=="base_url"),None)
        url_form="absent"
        if url_arg is not None:
            if isinstance(url_arg,ast.Constant) and isinstance(url_arg.value,str):
                host=(urlsplit(url_arg.value).hostname or "").lower()
                url_form="literal_loopback" if host in {"localhost","127.0.0.1","::1"} else "literal_other"
            else:
                url_form="expression"
        cue=Path(row["path"]).stem.casefold()
        purpose=("test" if re.search(r"(?:^|_)tests?(?:_|$)",cue) else
                 "demo_or_example" if re.search("demo|example",cue) else
                 "benchmark" if "benchmark" in cue else "unspecified")
        output.append(dict(**row,**flags,base_url_form=url_form,path_purpose_cue=purpose))
    write("call_argument_audit.csv",output)
    repos=lambda rows:len({r["repo_id"] for r in rows})
    for key in [*flags,"path_purpose_cue"]:
        print(key,[(v,repos([r for r in output if r[key]==v])) for v in {r[key] for r in output}])
    print("SDK-bearing",repos([r for r in output if r["interface"] in ("OpenAI","Anthropic","Gemini")]))
if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("implementation_db",type=Path);args=ap.parse_args()
    files={(r["repo_id"],r["path"]):r for r in read("implementation_files.csv")}
    strategies={r["repo_id"]:r for r in read("integration_strategy.csv")}
    with sqlite3.connect(args.implementation_db.resolve().as_uri()+"?mode=ro",uri=True) as db:
        extras(db,files,strategies);calls(db,files)
