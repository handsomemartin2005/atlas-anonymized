"""Build the two-level source evidence from pinned, read-only caches."""
import argparse
import ast
import hashlib
from pathlib import Path
import sqlite3
import zlib
from collections import defaultdict
from audit_frozen_files import contents
from refresh_results import read,write
from architecture_witnesses import AGENT,AUTO,MOA,AMAI,HIDREAM,DUAL,PHONE,VISION,TEXT,GRAPH,FEATURE_LINKS,DOC_LINKS


def digest(raw):
    return hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()


def verify_lines(lines, tests):
    for n,t in tests.items():
        assert t in lines[n-1], (n,t)
    return "|".join(map(str,sorted(tests)))


def feature_name(repo,path,loc,scope):
    if repo==AGENT and path=="inference.py":return "query_model"
    if repo==AUTO and loc in (337,502):return "text generation"
    if repo==AUTO and loc in (364,527):return "multimodal generation"
    if repo==MOA:return "reference-conditioned generation"
    if repo==AMAI:return "profile generation"
    if repo==HIDREAM:return "prompt rewriting"
    return path+" / "+scope


def extract(db,rd):
    repo_rows={r["full_name"]:r for r in read("repository_screening.csv")}
    fields={(r["repo_id"],r["path"]):r for r in read("implementation_files.csv")}
    sites=read("round6_route_evidence.csv")
    audit={(r["repo_id"],r["path"],r["call_line"]):r for r in read("call_argument_audit.csv")}
    repos=sorted({r["repo"] for r in sites});support=[]; inventory=[];docs={}
    def blob(repo,path):
        row=fields[repo_rows[repo]["repo_id"],path]
        raw=contents(db,row);assert digest(raw)==row["blob_oid"] and row["snapshot_sha"]==repo_rows[repo]["snapshot_sha"]
        return raw,row["blob_oid"]
    def witness(repo,feature,path,oid,tests,lines,kind):
        ns=verify_lines(lines,tests); rr=repo_rows[repo]
        support.append(dict(repo=repo,repo_id=rr["repo_id"],commit=rr["snapshot_sha"],feature=feature,path=path,
                            blob=oid,lines=ns,type=kind,checks=" | ".join(f"{i} {tests[i]}" for i in sorted(tests)),
                            link=f"https://github.com/{repo}/blob/{rr['snapshot_sha']}/{path}#L{min(tests)}"))
    for (repo,feature),paths in FEATURE_LINKS.items():
        for path,tests in paths.items():
            raw,oid=blob(repo,path)
            witness(repo,feature,path,oid,tests,raw.decode("utf-8-sig").splitlines(),"linked feature code")
    for repo in repos:
        rr=repo_rows[repo]
        row=rd.execute("SELECT commit_sha,path_and_blob_oid,content FROM readmes WHERE repo_id=?",(rr["repo_id"],)).fetchone()
        state="no pinned full README blob"
        if row and row[0]==rr["snapshot_sha"] and rr["readme_blob_oid"]:
            raw=row[2]
            try:raw=zlib.decompress(raw)
            except zlib.error:pass
            if digest(raw)==rr["readme_blob_oid"]:
                state="pinned README checked"
                for (project,path),(tests,targets) in DOC_LINKS.items():
                    if project!=repo:continue
                    witness(repo,path,rr["readme_path"],digest(raw),tests,raw.decode("utf-8-sig").splitlines(),"declared targets "+"|".join(targets))
                    docs[repo,path]=targets
        inventory.append(dict(repo=repo,repo_id=rr["repo_id"],commit=rr["snapshot_sha"],readme_status=state,
                              sampled_call_files=len({r["path"] for r in sites if r["repo"]==repo})))
    # Match provider-selected sibling helpers in the two sampled callers by
    # symbol and then verify the alternate helper's actual Gemini request.
    # Store only the SDK locator and the opaque function identity.
    raw,dual_oid=blob(DUAL,"ai_utils.py")
    module=ast.parse(raw); functions={n.name:n for n in module.body if isinstance(n,ast.FunctionDef)}
    branches={}
    for path in ("main.py","puzzle_solver.py"):
        raw,oid=blob(DUAL,path);tree=ast.parse(raw)
        for node in ast.walk(tree):
            if not isinstance(node,ast.If) or ast.unparse(node.test) not in {"provider == 'openai'","provider == 'gemini'"}:continue
            def callees(stmts):
                return [(k.func.id,k.lineno) for stmt in stmts for k in ast.walk(stmt)
                        if isinstance(k,ast.Call) and isinstance(k.func,ast.Name) and k.func.id in functions]
            a,b=callees(node.body),callees(node.orelse)
            if len(a)!=1 or len(b)!=1:continue
            normal,other=(a[0],b[0]) if node.test.comparators[0].value=="openai" else (b[0],a[0])
            alternate=functions[other[0]]
            generation=[n for n in ast.walk(alternate) if isinstance(n,ast.Call) and ast.unparse(n.func)=="gemini_client.models.generate_content"]
            if not generation:continue
            feature=("provider-selected text request" if normal[0]=="ask_text_to_chatgpt" else "provider-selected operation L"+str(functions[normal[0]].lineno))
            branches[normal[0]]=feature
            witness(DUAL,feature,path,oid,{node.lineno:"provider",normal[1]:normal[0],other[1]:other[0]},raw.decode("utf-8-sig").splitlines(),"linked feature code")
            witness(DUAL,feature,"ai_utils.py",dual_oid,{14:"GOOGLE_API_KEY",15:"genai.Client(",alternate.lineno:other[0],generation[0].lineno:"gemini_client.models.generate_content"},contents(db,fields[repo_rows[DUAL]["repo_id"],"ai_utils.py"]).decode("utf8").splitlines(),"linked feature code")
    ledger=[]
    for site in sites:
        repo=site["repo"];path=site["path"];loc=int(site["constructor_line"]);use=int(site["call_line"])
        r=audit[site["repo_id"],path,site["call_line"]]
        raw,oid=blob(repo,path);tree=ast.parse(raw)
        scopes=[n for n in ast.walk(tree) if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)) and n.lineno<=loc<=n.end_lineno]
        scope=min(scopes,key=lambda n:n.end_lineno-n.lineno).name if scopes else "<module>"
        feature=branches.get(scope,feature_name(repo,path,loc,scope)) if repo==DUAL else feature_name(repo,path,loc,scope)
        grade="E1" if site["target"] else "E3"
        target=site["target"]; branch=""; alternate=""
        if site["witness"]=="provider-qualified SDK default":
            grade="E2"
            if (repo==MOA or repo==AMAI or (repo==DUAL and scope in branches)):
                grade="E1"
        if (repo,feature) in FEATURE_LINKS or repo==DUAL and scope in branches:
            branch=feature+" (see feature_source_witnesses.csv)"
        docs_targets=docs.get((repo,path),[]) if repo!=GRAPH else []
        if docs_targets and grade=="E3":grade="E2"
        if repo==AUTO and loc in (337,364):alternate="user-supplied custom base URL"
        if repo==AUTO and loc==403:branch="custom image-generation route"
        purpose={"demo_or_example":"demo/example","test":"test","benchmark":"benchmark"}.get(r["path_purpose_cue"],"unknown")
        if repo==AUTO and loc in (364,527):purpose="generation feature (traced SVG workflow)"
        if repo==AMAI:purpose="data generation utility"
        if repo==HIDREAM:purpose="prompt rewriting CLI"
        if repo==PHONE:purpose="API preflight check"
        if repo==MOA:purpose="chat or evaluation entry point (see linked caller)"
        if repo==AUTO and loc not in (364,527):purpose="generation helper"
        scheme= ("in-process" if site["interface"]=="vLLM" else "fixed host" if site["host_literal"] else
                "selectable configuration default" if site["witness"]=="named configuration default" else
                "dynamic" if r["explicit_base_url"]=="1" else "SDK default")
        def support_for(k):
            return " | ".join(f"{w['path']}@{w['blob']}:L{w['lines']}" for w in support
                              if w["repo"]==repo and w["feature"]==k)
        notes=[site["witness"]]
        if branch:notes.append("named feature paths linked at the recorded code lines")
        if docs_targets:notes.append("documentation identifies example target(s) "+", ".join(docs_targets))
        if grade=="E2" and target:notes.append("named credential and provider/model cue; no explicit selector or fixed host on this trace")
        if alternate:notes.append(alternate)
        med=("provider-independent multi-SDK wrapper" if (repo==AGENT and feature=="query_model" or repo==AUTO and feature in ("text generation","multimodal generation"))
             else "shared generation callback" if repo==MOA else "separate CLI implementations" if repo==AMAI else
             "feature-level provider branch" if (repo==DUAL and scope in branches) or repo==HIDREAM else "direct SDK leaf; further mediation unestablished")
        # Look for a call on a framework-qualified object inside this measured
        # callable and its explicitly linked feature bodies. A bare import
        # elsewhere in the file does not qualify.
        local_scope=min(scopes,key=lambda n:n.end_lineno-n.lineno) if scopes else tree
        constructors=[n.value for n in ast.walk(local_scope) if isinstance(n,ast.Assign) and n.lineno==loc and isinstance(n.value,ast.Call)]
        assert len(constructors)==1
        urlnode=next((kw.value for kw in constructors[0].keywords if kw.arg=="base_url"),None)
        def safe_expr(node):
            if node is None:return "not passed"
            if isinstance(node,(ast.Name,ast.Attribute)):return ast.unparse(node)
            if isinstance(node,ast.Constant):return "literal host "+site["host_literal"]
            if isinstance(node,ast.JoinedStr):
                return "formatted from "+", ".join(ast.unparse(x.value) for x in node.values if isinstance(x,ast.FormattedValue))
            if isinstance(node,ast.Call):
                return ast.unparse(node.func)+"("+", ".join(x.value for x in node.args if isinstance(x,ast.Constant)
                    and isinstance(x.value,str) and x.value.replace("_","").isalnum() and len(x.value)<=50)+")"
            return type(node).__name__
        address=safe_expr(urlnode)
        if isinstance(urlnode,ast.Name):
            bindings=[n for n in ast.walk(local_scope) if isinstance(n,ast.Assign) and n.lineno<loc and
                      any(isinstance(t,ast.Name) and t.id==urlnode.id for t in n.targets)]
            if len(bindings)==1:address+=f" <- L{bindings[0].lineno} "+safe_expr(bindings[0].value)
        framework_lines=[]
        modules={"litellm","langchain","langchain_core","langchain_openai","llama_index","semantic_kernel"}
        names={}
        for node in ast.walk(tree):
            if isinstance(node,ast.Import):
                for alias in node.names:
                    if alias.name.split(".")[0] in modules:names[alias.asname or alias.name.split(".")[0]]=alias.name
            if isinstance(node,ast.ImportFrom) and (node.module or "").split(".")[0] in modules:
                for alias in node.names:names[alias.asname or alias.name]=node.module+"."+alias.name
        listed={n for k,v in FEATURE_LINKS.get((repo,feature),{}).items() if k==path for n in v}
        owner=min(scopes,key=lambda n:n.end_lineno-n.lineno) if scopes else tree
        for node in ast.walk(tree):
            if not isinstance(node,ast.Call):continue
            encl=[f for f in ast.walk(tree) if isinstance(f,(ast.AsyncFunctionDef,ast.FunctionDef)) and
                  f.lineno<=node.lineno<=f.end_lineno] if names else []
            if not names:break
            current=min(encl,key=lambda n:n.end_lineno-n.lineno) if encl else tree
            if current is not owner and node.lineno not in listed:continue
            name=ast.unparse(node.func);prefix=name.split(".")[0]
            if prefix in names and (names[prefix]+name[len(prefix):]).split(".")[-1] in {"completion","acompletion","invoke","ainvoke","predict","apredict"}:
                framework_lines.append(node.lineno)
        direct=scope in ("main","<module>") and not med.startswith("provider-independent") or repo==DUAL and scope in branches
        ledger.append(dict(repo_id=site["repo_id"],repo=repo,commit=site["commit"],feature=feature,source_scope=scope,path=path,blob=oid,
               import_line=site["import_line"],constructor_line=loc,call_line=use,sdk=site["interface"],client_constructor=r["constructor"],
               method=site["method"],endpoint_kind=scheme,endpoint_source=site["host_literal"] or site["witness"],
               address_expression=address,explicit_base_url=r["explicit_base_url"],configuration=branch or ("URL supplied" if r["explicit_base_url"]=="1" else "no selector traced"),
               provider_branch=branch or "no named selector tied to this seed",code_supported_target=target if grade=="E1" else "",
               configured_or_documented_targets="|".join(sorted(set(docs_targets+([target] if target and grade=="E2" else [])))),
               serving_operator="unobserved",purpose=purpose,provider_evidence_grade=grade,
               unresolved_alternative=alternate,mediation=med,unified_abstraction_present=int(med=="provider-independent multi-SDK wrapper"),
               direct_feature_entry=int(direct),framework_call_lines="|".join(map(str,sorted(framework_lines))),rationale=". ".join(notes),source_lines=site["source_lines"],source_link=site["link"],feature_locators=support_for(feature),
               configuration_locators=support_for(path) if docs_targets else ""))
    write("call_chain_evidence.csv",ledger)
    write("feature_source_witnesses.csv",support);write("architecture_scope.csv",inventory)

if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument("implementation_db",type=Path);ap.add_argument("readme_db",type=Path)
    args=ap.parse_args()
    with sqlite3.connect(args.implementation_db.resolve().as_uri()+"?mode=ro",uri=True) as db, sqlite3.connect(args.readme_db.resolve().as_uri()+"?mode=ro",uri=True) as rd:
        extract(db,rd)

