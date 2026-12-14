"""Extract reproducible syntactic evidence from the frozen local collection caches."""
import argparse
import ast
from collections import Counter, defaultdict
from hashlib import sha1, sha256
from pathlib import Path
import sqlite3
import zlib
import warnings
from implementation_markers import specific
from refresh_results import read, write

warnings.filterwarnings("ignore", category=SyntaxWarning)
CONSTRUCTORS = {"openai.OpenAI":"OpenAI", "openai.AsyncOpenAI":"OpenAI",
                "anthropic.Anthropic":"Anthropic", "anthropic.AsyncAnthropic":"Anthropic",
                "google.genai.Client":"Gemini", "llama_cpp.Llama":"llama.cpp", "vllm.LLM":"vLLM"}
OPS = {"OpenAI":{"chat.completions.create":"generation","responses.create":"generation","embeddings.create":"embedding"},
       "Anthropic":{"messages.create":"generation"}, "Gemini":{"models.generate_content":"generation"},
       "llama.cpp":{"create_chat_completion":"generation","create_completion":"generation"},
       "vLLM":{"generate":"generation"}}

def dotted(node):
    if isinstance(node,ast.Name): return node.id
    if isinstance(node,ast.Attribute):
        left=dotted(node.value)
        if left:return left+"."+node.attr
    return ""

def scan(raw, key):
    try: tree=ast.parse(raw)
    except (SyntaxError,ValueError,UnicodeError): return "unparsed",[]
    parents={child:n for n in ast.walk(tree) for child in ast.iter_child_nodes(n)}
    def scope(n):
        while n in parents:
            n=parents[n]
            if isinstance(n,(ast.ClassDef,ast.FunctionDef,ast.AsyncFunctionDef,ast.Lambda)):return n
        return tree
    aliases=defaultdict(list)
    assigns=defaultdict(list)
    for n in ast.walk(tree):
        if isinstance(n,(ast.Import,ast.ImportFrom)) and (not isinstance(n,ast.ImportFrom) or not n.level):
            for a in n.names:
                if isinstance(n,ast.ImportFrom):
                    aliases[a.asname or a.name].append((n,(n.module or "")+"."+a.name))
                else:
                    aliases[a.asname or a.name.split(".")[0]].append((n,a.name if a.asname else a.name.split(".")[0]))
        if isinstance(n,ast.Name) and isinstance(n.ctx,(ast.Store,ast.Del)):
            assigns[scope(n),n.id].append(parents[n])
    hits=[]
    for n in ast.walk(tree):
        if not isinstance(n,ast.Call):continue
        callee=dotted(n.func); base,_,op=callee.partition(".")
        if op not in {m for group in OPS.values() for m in group}:continue
        scope_node=scope(n); writes=assigns[scope_node,base]
        if len(writes)!=1:continue
        var=writes[0]
        if not isinstance(var,(ast.Assign,ast.AnnAssign)) or var.lineno>=n.lineno or not isinstance(var.value,ast.Call):continue
        constructor=var.value; name=dotted(constructor.func)
        alias,_,tail=name.partition("."); available=[(imp,full) for imp,full in aliases[alias]
                    if scope(imp) in (tree,scope_node) and imp.lineno<constructor.lineno]
        if len(available)!=1 or assigns[scope_node,alias] or assigns[tree,alias]:continue
        imp,full=available[0]; cls=full+("."+tail if tail else "")
        family=CONSTRUCTORS.get(cls)
        if family is None or op not in OPS[family]:continue
        if isinstance(scope_node,(ast.FunctionDef,ast.AsyncFunctionDef)):
            if any(isinstance(a,ast.arg) and a.arg==alias for a in ast.walk(scope_node.args)):continue
        kws={kw.arg for kw in constructor.keywords}
        local=family in ("llama.cpp","vLLM")
        endpoint=("local_runtime" if local else ("override_or_forwarded_options" if
                  kws & {None,"base_url","http_client","http_options","vertexai"} or constructor.args
                  else "sdk_default_unspecified"))
        hits.append(dict(**key,import_line=imp.lineno,constructor_line=constructor.lineno,call_line=n.lineno,
                         constructor=cls,method=op,interface=family,operation=OPS[family][op],endpoint=endpoint))
    return "parsed",hits

def current(db):
    cohort={r["repo_id"] for r in read("cohort_attributes.csv")}; hits=[]; parsed=[]
    for r in read("implementation_files.csv"):
        if r["repo_id"] not in cohort or not r["path"].endswith(".py") or r["kind"]!="code":continue
        key={k:r[k] for k in ("repo_id","snapshot_sha","path","blob_oid")}
        raw=zlib.decompress(db.execute("select data from blobs where oid=?",(r["blob_oid"],)).fetchone()[0])
        assert sha256(raw).hexdigest()==r["prefix_sha256"]
        status,records=scan(raw,key);hits.extend(records);parsed.append(dict(**key,status=status,chains=len(records)))
    write("context_files.csv",parsed);write("context_calls.csv",hits)

def bench(db):
    out=[]
    for ref,rid,sha in db.execute("select ref,id,sha from targets where status='resolved' order by ref"):
        files=db.execute("select path,kind,oid,status,data from files join blobs using(oid) where id=? and sha=? order by path",(rid,sha))
        markers=set(); chains=0; n=0; links=[]
        for path,kind,oid,status,blob in files:
            raw=zlib.decompress(blob); n+=1
            _,found=specific(path,kind,raw.decode("utf-8","ignore"))
            markers.update(p for p,l in found)
            if found:links.append(path)
            if path.endswith(".py") and kind=="code":chains+=len(scan(raw,{})[1])
        out.append(dict(repo=ref,snapshot_sha=sha,files=n,marker_components="|".join(sorted(markers)),
                        marker_paths="|".join(links),call_chains=chains))
    write("benchmark_same_snapshot_checks.csv",out)

if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--implementation-db",required=True,type=Path)
    ap.add_argument("--benchmark-db",required=True,type=Path)
    args=ap.parse_args()
    with sqlite3.connect(args.implementation_db.resolve().as_uri()+"?mode=ro",uri=True) as db:current(db)
    with sqlite3.connect(args.benchmark_db.resolve().as_uri()+"?mode=ro",uri=True) as db:bench(db)
