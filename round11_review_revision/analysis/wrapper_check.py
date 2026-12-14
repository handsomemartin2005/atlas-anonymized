"""Screen parsed files for generation calls fed by simple, same-module SDK factories.
Only top-level, undecorated factories with a single return statement qualify.
The synthetic constructor name is used only to replay the released binding checks.
"""
import ast
import csv
import hashlib
import sqlite3
import sys
import warnings
import zlib
from collections import Counter
from pathlib import Path
out=Path(__file__).resolve().parent
release=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else out.parents[1]/"round10_submission_candidate"
cache=Path(sys.argv[2]).resolve() if len(sys.argv)>2 else out.parents[1]/"revision_2026-12-01/github_refresh_2026-12-01/implementation_snapshot.sqlite3"
sys.path.insert(0,str(release/"full_update/source/scripts"))
from context_evidence import CONSTRUCTORS, OPS, dotted, scan
warnings.filterwarnings("ignore",category=SyntaxWarning)
def read(n):
    with (release/"full_update/source/Data"/(n+".csv")).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))
known={(r["repo_id"],r["path"],int(r["call_line"])) for r in read("context_calls")}
hashes={(r["repo_id"],r["path"]):r["prefix_sha256"] for r in read("implementation_files")}
result=[]
n_factories=0
with sqlite3.connect(cache.resolve().as_uri()+"?mode=ro",uri=True) as db:
    for row in read("context_files"):
        if row["status"]!="parsed": continue
        rid,path=row["repo_id"],row["path"]
        raw=zlib.decompress(db.execute("select data from blobs where oid=?",(row["blob_oid"],)).fetchone()[0])
        assert hashlib.sha256(raw).hexdigest()==hashes[rid,path]
        tree=ast.parse(raw)
        aliases={}
        all_nodes=list(ast.walk(tree))
        def_names=Counter(n.name for n in all_nodes if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef)))
        bound={n.id for n in all_nodes if isinstance(n,ast.Name) and isinstance(n.ctx,(ast.Store,ast.Del))}
        bound.update(n.arg for n in all_nodes if isinstance(n,ast.arg))
        imported=Counter((a.asname or (a.name if isinstance(n,ast.ImportFrom) else a.name.split(".")[0])) for n in all_nodes if isinstance(n,(ast.Import,ast.ImportFrom)) for a in n.names)
        for n in tree.body:
            if not isinstance(n,(ast.Import,ast.ImportFrom)) or getattr(n,"level",0):continue
            for a in n.names:
                key=a.asname or (a.name if isinstance(n,ast.ImportFrom) else a.name.split(".")[0])
                if imported[key]==1 and key not in bound and not def_names[key]:
                    aliases[key]=(n.lineno,((n.module or "")+"."+a.name) if isinstance(n,ast.ImportFrom) else (a.name if a.asname else key))
        factories={}
        for f in tree.body:
            if not isinstance(f,ast.FunctionDef) or f.decorator_list or f.name in bound or f.name in imported or def_names[f.name]!=1:continue
            statements=list(f.body)
            if statements and isinstance(statements[0],ast.Expr) and isinstance(statements[0].value,ast.Constant) and isinstance(statements[0].value.value,str):
                statements=statements[1:]
            if len(statements)!=1 or not isinstance(statements[0],ast.Return) or not isinstance(statements[0].value,ast.Call):continue
            call=statements[0].value
            base,_,tail=dotted(call.func).partition(".")
            if base not in aliases:continue
            import_line,prefix=aliases[base]
            full=prefix+("."+tail if tail else "")
            if full not in CONSTRUCTORS or import_line>=f.lineno:continue
            factories[f.name]=(f.lineno,call,full)
        if not factories:continue
        n_factories+=len(factories)
        # Substitute a transparent factory call only at the unique local assignment.
        # Keep the file's physical line numbers by replacing just the callee bytes.
        lines=raw.splitlines(keepends=True)
        changed={}
        for n in all_nodes:
            if not isinstance(n,(ast.Assign,ast.AnnAssign)) or not isinstance(n.value,ast.Call) or not isinstance(n.value.func,ast.Name):continue
            name=n.value.func.id
            if name not in factories:continue
            start,call,full=factories[name]
            if n.lineno<=start or n.lineno in changed:continue
            changed[n.lineno]=(name,call,full)
        for no,(name,ret,full) in changed.items():
            original=lines[no-1]
            assignment=[x for x in all_nodes if isinstance(x,(ast.Assign,ast.AnnAssign)) and x.lineno==no and isinstance(x.value,ast.Call) and isinstance(x.value.func,ast.Name) and x.value.func.id==name]
            if len(assignment)!=1:continue
            func=assignment[0].value.func
            if func.lineno!=no or func.end_lineno!=no:continue
            new=original[:func.col_offset]+dotted(ret.func).encode()+original[func.end_col_offset:]
            replay=list(lines); replay[no-1]=new
            status,hits=scan(b"".join(replay),{})
            for hit in hits:
                if hit["constructor_line"]!=no or hit["constructor"]!=full or hit["operation"]!="generation" or (rid,path,hit["call_line"]) in known:continue
                result.append(dict(repo_id=rid,commit=row["snapshot_sha"],path=path,blob=row["blob_oid"],factory=name,
                                   factory_return=ret.lineno,caller_assignment=no,generation_line=hit["call_line"],sdk=full,method=hit["method"]))
with (out/"factory_calls.csv").open("w",newline="",encoding="utf-8") as f:
    w=csv.DictWriter(f,fieldnames="repo_id commit path blob factory factory_return caller_assignment generation_line sdk method".split())
    w.writeheader(); w.writerows(result)
print("Eligible factory definitions",n_factories,"additional call witnesses",len(result))
print(result)
