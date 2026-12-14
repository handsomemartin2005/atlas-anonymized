"""Extract address or library witnesses at the frozen call sites. Run only to refresh evidence."""
import argparse
import ast
from pathlib import Path
import sqlite3
from urllib.parse import urlsplit
from audit_frozen_files import contents
from refresh_results import read, write

NATIVE = {"OpenAI":("OPENAI_API_KEY", ("gpt-",)), "Gemini":("GEMINI_API_KEY",("gemini-",)),
          "Anthropic":("ANTHROPIC_API_KEY",("claude-",))}
HOSTS = {"api.deepseek.com":"DeepSeek", "dashscope.aliyuncs.com":"DashScope",
         "api.groq.com":"Groq","openrouter.ai":"OpenRouter","api.together.xyz":"Together",
         "api.bianxie.ai":"Bianxie","api.openai.com":"OpenAI"}


def native_witness(scope, ctor, site, family):
    """Require a credential actually supplied to the native client and a named provider helper or model cue."""
    credential, model_prefix = NATIVE[family]
    key = next((kw.value for kw in ctor.keywords if kw.arg=="api_key"),None)
    nodes = list(ast.walk(scope))
    def reads_key(node):
        return (isinstance(node,ast.Call) and ast.unparse(node.func) in {"os.getenv","os.environ.get"}
                and node.args and isinstance(node.args[0],ast.Constant) and node.args[0].value==credential)
    evidence = []
    if key is not None and reads_key(key):
        evidence.append(key.lineno)
    elif isinstance(key,ast.Name):
        assignments=[n for n in nodes if isinstance(n,ast.Assign) and n.lineno<ctor.lineno
                     and any(isinstance(t,ast.Name) and t.id==key.id for t in n.targets)]
        if len(assignments)==1 and reads_key(assignments[0].value):
            evidence.append(assignments[0].lineno)
    elif key is None and not ctor.keywords:
        for n in nodes:
            if isinstance(n,ast.Assign) and n.lineno<ctor.lineno and any(
                    isinstance(t,ast.Subscript) and ast.unparse(t.value)=="os.environ" and
                    isinstance(t.slice,ast.Constant) and t.slice.value==credential for t in n.targets):
                evidence.append(n.lineno)
    if not evidence:
        return []
    name=getattr(scope,"name","").lower()
    for token in {"OpenAI":("openai","gpt"),"Anthropic":("claude","anthropic"),"Gemini":("gemini",)}[family]:
        if token in name:
            return [scope.lineno,*evidence]
    # A qualified model string within the same helper provides a naming cue only.
    models=[n.lineno for n in nodes if isinstance(n,ast.Constant) and isinstance(n.value,str)
            and n.value.lower().startswith(model_prefix) and len(n.value)<75]
    return [*evidence,min(models)] if models else []


def dispatch_witness(repo, path, construction, lines):
    # Pinned AutoFigure pilot trace. Only named default routes reaching a sampled wrapper qualify.
    if repo!="ResearAI/AutoFigure-Edit" or path!="autofigure2.py" or construction not in {337,364,502,527}:
        return None
    common={3251:"config = PROVIDER_CONFIGS[provider]",3256:"if base_url is None",3257:'base_url = config["base_url"]'}
    if construction in {337,364}:
        target="Bianxie"
        specific={100:"https://api.bianxie.ai/",139:'"bianxie"',140:'"base_url": BIANXIE_BASE_URL'}
        branch={222:'"bianxie", "custom"',223:"return _call_openai_compatible_text"} if construction==337 else {
            256:'"bianxie", "custom"',257:"return _call_openai_compatible_multimodal"}
    else:
        target="OpenAI"
        specific={154:'"openai_response"',155:"https://api.openai.com/"}
        branch={226:'provider == "openai_response"',227:"return _call_openai_response_text"} if construction==502 else {
            260:'provider == "openai_response"',261:"return _call_openai_response_multimodal"}
    checks={**specific,**common,**branch,construction:"OpenAI(base_url=base_url"}
    if construction in {364,527}:
        checks.update({3423:"generate_svg_template(",3430:"base_url=base_url",3431:"provider=provider",
                       2445:"call_llm_multimodal(",2449:"base_url=base_url",2450:"provider=provider"})
    for line,token in checks.items():
        assert token in lines[line-1], (repo,line)
    return target,sorted(checks)


def extract(db):
    files={(r["repo_id"],r["path"]):r for r in read("implementation_files.csv")}
    names={r["repo_id"]:r["full_name"] for r in read("repository_screening.csv")}
    evidence=[]
    for r in read("call_argument_audit.csv"):
        repo=names[r["repo_id"]]; path=r["path"]; record=files[r["repo_id"],path]
        assert (record["snapshot_sha"],record["blob_oid"])==(r["snapshot_sha"],r["blob_oid"])
        raw=contents(db,record)
        import hashlib
        assert hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==r["blob_oid"]
        tree=ast.parse(raw); lines=raw.decode("utf-8-sig").splitlines()
        loc=int(r["constructor_line"]);use=int(r["call_line"]);family=r["interface"]
        scopes=[n for n in ast.walk(tree) if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)) and n.lineno<=loc<=n.end_lineno]
        scope=min(scopes,key=lambda n:n.end_lineno-n.lineno) if scopes else tree
        nodes=list(ast.walk(scope))
        sites=[n for n in nodes if isinstance(n,ast.Call) and n.lineno==use and ast.unparse(n.func).endswith("."+r["method"])]
        assert len(sites)==1
        receiver=ast.unparse(sites[0].func).removesuffix("."+r["method"])
        cs=[n.value for n in nodes if isinstance(n,ast.Assign) and n.lineno==loc and isinstance(n.value,ast.Call)
            and any(isinstance(t,ast.Name) and t.id==receiver for t in n.targets)]
        assert len(cs)==1
        ctor=cs[0];url=next((k.value for k in ctor.keywords if k.arg=="base_url"),None)
        target=""; kind="interface only"; anchors=[];host=""
        if family=="vLLM":
            kind="library invocation";target="vLLM"
        elif url is not None:
            arg=url
            if isinstance(url,ast.Name):
                assigns=[n for n in nodes if isinstance(n,ast.Assign) and n.lineno<loc and
                         any(isinstance(t,ast.Name) and t.id==url.id for t in n.targets)]
                if len(assigns)==1 and isinstance(assigns[0].value,ast.Constant):
                    arg=assigns[0].value;anchors.append(assigns[0].lineno)
            if isinstance(arg,ast.Constant) and isinstance(arg.value,str):
                host=urlsplit(arg.value).hostname or ""
                if host in HOSTS:
                    kind="named endpoint";target=HOSTS[host];anchors.append(arg.lineno)
                elif host in {"localhost","127.0.0.1","::1"}:
                    kind="loopback; process unknown"
            if not target:
                dispatch=dispatch_witness(repo,path,loc,lines)
                if dispatch:
                    target,anchors=dispatch;kind="named configuration default"
                elif kind=="interface only":
                    kind="address expression; target unknown"
        elif family in NATIVE:
            proof=native_witness(scope,ctor,sites[0],family)
            if proof:
                kind="provider-qualified SDK default";target=family;anchors=proof
            else:
                kind="SDK default; target unknown"
        locators=sorted({int(r["import_line"]),loc,use,*anchors})
        evidence.append(dict(repo_id=r["repo_id"],repo=repo,commit=r["snapshot_sha"],path=path,blob=r["blob_oid"],
                            import_line=r["import_line"],constructor_line=loc,call_line=use,interface=family,method=r["method"],
                            target=target,witness=kind,host_literal=host,source_lines="|".join(map(str,locators)),
                            link=f"https://github.com/{repo}/blob/{r['snapshot_sha']}/{path}#L{loc}-L{use}"))
    write("round6_route_evidence.csv",evidence)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("database",type=Path);args=p.parse_args()
    with sqlite3.connect(args.database.resolve().as_uri()+"?mode=ro",uri=True) as db:
        extract(db)

