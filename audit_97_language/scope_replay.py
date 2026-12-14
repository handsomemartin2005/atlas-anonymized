"""Replay release grammar at fixed commits; vary path scope independently.

Python requires tree-sitter 0.20.4, tree-sitter-languages and PyYAML.
"""
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import PurePosixPath
from zipfile import ZipFile
import hashlib
import json
import re
import sys
from xml.etree import ElementTree as ET
from inventory import CACHE, DATA, OUT, ROOT, rows

sys.path.insert(0,str(ROOT/"round10_submission_candidate/github_refresh_2026-12-01"))
from implementation_markers import specific, SUFFIX, JVM

MANIFESTS=set("requirements.txt pyproject.toml Pipfile environment.yml package.json Dockerfile docker-compose.yml pom.xml build.gradle go.mod Cargo.toml".split())
SKIP=set(".git node_modules vendor third_party 3rdparty third-party .venv build dist target".split())
NATIVE={".h",".hpp",".hh",".hxx",".c",".cpp",".cc",".cxx"}
EXTRA={"build.gradle.kts","CMakeLists.txt","conanfile.txt","conanfile.py","vcpkg.json","libs.versions.toml"}
JAVA=re.compile(r"(?m)^\s*import\s+(?:static\s+)?((?:org\.springframework\.ai|com\.theokanning\.openai|io\.github\.ollama4j|com\.unfbx\.chatgpt|com\.alibaba\.dashscope|com\.azure\.ai\.openai)\.[\w.]+)")
COORD=re.compile(r"(?:org\.springframework\.ai:spring-ai-[\w-]+|dev\.langchain4j:langchain4j[\w-]*|com\.theokanning\.openai-java:(?:client|service)|com\.azure:azure-ai-openai|com\.alibaba:dashscope-sdk-java)")
HEADER=re.compile(r'(?m)^\s*#\s*include\s*[<"]((?:[^"<> \n]*/)?(?:llama\.h|llama-cpp\.h|openai\.hpp|ort_genai\.h))[">]',re.I)
BUILD=re.compile(r"(?im)^\s*(?:find_package|add_subdirectory|FetchContent_Declare|target_link_libraries)\s*\(\s*[^()\n#]{0,200}?\b(llama(?:\.cpp)?|openai-cpp|onnxruntime-genai)\b")
URL=re.compile(r"https?://(api\.openai\.com|api\.anthropic\.com|api\.deepseek\.com|generativelanguage\.googleapis\.com)\b",re.I)
PKG=re.compile(r"\b(llama-cpp|llama\.cpp|openai-cpp|onnxruntime-genai)/[0-9]")

def matches(p,body):
    if p.name=="pom.xml":
        try:
            tree=ET.fromstring(body)
        except ET.ParseError:
            return
        for i,dep in enumerate(tree.findall(".//{*}dependencies/{*}dependency"),1):
            coord=":".join(dep.findtext("{*}"+k,"").strip() for k in ("groupId","artifactId"))
            if COORD.fullmatch(coord) and coord not in JVM:
                yield "wider_maven",coord,f"dependency[{i}]"
    elif p.name=="vcpkg.json":
        try:
            for i,d in enumerate(json.loads(body).get("dependencies",[])):
                n=d.get("name") if isinstance(d,dict) else d
                if n in ("llama-cpp","llama.cpp","openai-cpp","onnxruntime-genai"):
                    yield "native_build",n,f"dependencies[{i}]"
        except (ValueError,TypeError,AttributeError):
            pass
    else:
        rule=None
        if p.suffix==".java": rule=("wider_java",JAVA)
        elif p.suffix.lower() in NATIVE: rule=("native_header",HEADER)
        elif p.name=="CMakeLists.txt" or p.suffix==".cmake": rule=("native_build",BUILD)
        elif p.name in {"conanfile.txt","conanfile.py"}: rule=("native_build",PKG)
        elif p.name in {"libs.versions.toml","build.gradle.kts","build.gradle"}: rule=("jvm_build_text",COORD)
        if rule and (m:=rule[1].search(body)):
            yield rule[0],m.group(m.lastindex or 0).strip(),"L"+str(body.count("\n",0,m.start())+1)

def inspect(job):
    r,shallow=job
    counts=Counter()
    evidence=[]
    with ZipFile(CACHE/(r["sha"]+".zip")) as z:
        assert z.comment.decode()==r["sha"]
        for entry in z.infolist():
            path=entry.filename.partition("/")[2]
            p=PurePosixPath(path)
            if entry.is_dir() or (entry.external_attr>>16)&0o170000==0o120000:continue
            if path not in shallow and SKIP.intersection(k.lower() for k in p.parts[:-1]):continue
            if p.name in MANIFESTS: kind="manifest"
            elif p.suffix.lower() in SUFFIX:kind="code"
            elif p.suffix.lower() in NATIVE|{".cmake"} or p.name in EXTRA:kind="extra"
            elif p.name.lower().startswith("readme") or p.suffix.lower() in {".yml",".yaml",".properties"}:kind="doc_config"
            else:continue
            scope="additional_path"
            if path in shallow:scope="sampled"
            elif (kind=="manifest" and len(p.parts)==1) or (kind=="code" and str(p.parent) in {".","src"}):scope="shallow_uncapped"
            counts[kind+"_files"]+=1
            counts["java_main_files"]+=("/src/main/java/" in "/"+path and p.suffix==".java")
            counts["native_files"]+=p.suffix.lower() in NATIVE
            with z.open(entry) as f:raw=f.read(400000)
            if path in shallow:
                assert hashlib.sha256(raw).hexdigest()==shallow[path],(r["repo"],path)
                counts["verified_sampled"]+=1
            body=raw.decode("utf8","ignore")
            found=[]
            if kind in {"manifest","code"}:
                state,hits=specific(p.name,kind,body)
                if "error" in state:counts[state]+=1
                if hits:found.append(("released_grammar",*hits[0]))
            if re.search(r"openai|open.ai|llama|genai|springframework\.ai|langchain4j|dashscope|chatgpt",body,re.I):
                found.extend(matches(p,body))
            if m:=URL.search(body):
                found.append(("endpoint_text_"+kind,m[1],"L"+str(body.count("\n",0,m.start())+1)))
            for label,marker,loc in found:
                evidence.append(dict(id=r["id"],repo=r["repo"],sha=r["sha"],path=path,scope=scope,
                                     kind=label,marker=marker,locator=loc))
    assert counts["verified_sampled"]==len(shallow),(r["repo"],counts,len(shallow))
    return dict(id=r["id"],counts=counts,evidence=evidence)

if __name__=="__main__":
    target=CACHE/"scope_v1"
    target.mkdir(exist_ok=True)
    shallow=defaultdict(dict)
    for f in rows(DATA/"implementation_files.csv"):shallow[f["repo_id"]][f["path"]]=f["prefix_sha256"]
    jobs=[(r,shallow[r["id"]]) for r in rows(OUT/"round10_fate.csv") if r["sha"] and
          (CACHE/(r["sha"]+".zip")).exists() and not (target/(r["sha"]+".json")).exists()]
    from concurrent.futures import as_completed
    with ProcessPoolExecutor(5) as pool:
        futures={pool.submit(inspect,job):job[0] for job in jobs}
        for future in as_completed(futures):
            r=futures[future]
            try:result=future.result()
            except Exception as exc:
                print(r["repo"],str(exc)[:240],flush=True)
                continue
            p=target/(r["sha"]+".json")
            p.write_text(json.dumps(result),encoding="utf8")
    print("completed",len(list(target.glob("*.json"))),flush=True)
