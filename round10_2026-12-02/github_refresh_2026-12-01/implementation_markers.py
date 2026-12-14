"""Named package declarations and imports used for the December sensitivity analysis."""
import ast
from functools import lru_cache
import json
from pathlib import PurePosixPath
import re
import tomllib
from xml.etree import ElementTree as ET

from tree_sitter_languages import get_language, get_parser
import yaml

# Names are explicit. A generic transformer, CUDA, or networking package is insufficient.
PYTHON = set("""openai anthropic mistralai cohere google-generativeai google-genai
    ollama vllm llama-cpp-python litellm llama-index llama-index-core
    langchain langchain-core langchain-community langchain-openai langchain-anthropic
    langchain-ollama langchain-google-genai langchain-mistralai langchain-text-splitters
    langgraph llama-index-llms-openai llama-index-llms-ollama""".split())
NPM = set("""openai @anthropic-ai/sdk @mistralai/mistralai cohere-ai @google/generative-ai
    @google/genai ollama langchain @langchain/core @langchain/openai @langchain/anthropic
    @langchain/ollama @langchain/community llamaindex @llamaindex/core""".split())
JVM = {"com.openai:openai-java","com.anthropic:anthropic-java","com.google.genai:google-genai",
       "dev.langchain4j:langchain4j","dev.langchain4j:langchain4j-open-ai",
       "org.springframework.ai:spring-ai-openai","org.springframework.ai:spring-ai-starter-model-openai"}
GO = ("github.com/openai/openai-go","github.com/sashabaranov/go-openai",
      "github.com/anthropics/anthropic-sdk-go","github.com/ollama/ollama","google.golang.org/genai")
CARGO = {"async-openai","ollama-rs","llama-cpp-2"}
JIMPORT = ("com.openai","com.anthropic","com.google.genai","dev.langchain4j","org.springframework.ai.openai")
PREFILTER = re.compile(r"openai|open.ai|anthropic|cohere|mistral|ollama|vllm|llama|litellm|langchain|langgraph|generativeai|generative.ai|genai|transformers",re.I)


def pyname(value):
    match = re.match(r"\s*([A-Za-z0-9][\w.-]*)",str(value))
    return re.sub(r"[._-]+","-",match[1]).lower() if match else ""


def go_module(value):
    return next((p for p in GO if value == p or value.startswith(p+"/")),None)


def declarations(path,text):
    hits = set()

    def python_deps(values,loc):
        for item in values or ():
            pkg = pyname(item)
            if pkg in PYTHON:
                hits.add((pkg,loc))

    if path == "requirements.txt":
        for n,line in enumerate(text.splitlines(),1):
            python_deps([line],f"L{n}")
    elif path in {"pyproject.toml","Pipfile","Cargo.toml"}:
        obj = tomllib.loads(text)
        if path == "pyproject.toml":
            project = obj.get("project",{})
            python_deps(project.get("dependencies",[]),"project.dependencies")
            for key,values in project.get("optional-dependencies",{}).items():
                python_deps(values,"project.optional-dependencies."+key)
            for key,values in obj.get("dependency-groups",{}).items():
                python_deps(values,"dependency-groups."+key)
            poetry = obj.get("tool",{}).get("poetry",{})
            for key in ("dependencies","dev-dependencies"):
                python_deps(poetry.get(key,{}),"tool.poetry."+key)
            for key,group in poetry.get("group",{}).items():
                python_deps(group.get("dependencies",{}),"tool.poetry.group."+key+".dependencies")
        elif path == "Pipfile":
            for key in ("packages","dev-packages"):
                python_deps(obj.get(key,{}),key)
        else:
            for key in ("dependencies","build-dependencies","dev-dependencies"):
                for name,meta in obj.get(key,{}).items():
                    pkg=meta.get("package",name) if isinstance(meta,dict) else name
                    if pkg in CARGO:
                        hits.add((pkg,key+"."+name))
    elif path == "environment.yml":
        obj = yaml.safe_load(text) or {}
        for i,entry in enumerate(obj.get("dependencies",[])):
            if isinstance(entry,str):
                python_deps([entry.split("::")[-1]],f"dependencies[{i}]")
            elif isinstance(entry,dict):
                python_deps(entry.get("pip",[]),f"dependencies[{i}].pip")
    elif path == "package.json":
        obj=json.loads(text)
        for key in ("dependencies","optionalDependencies","peerDependencies","devDependencies"):
            for pkg in set(obj.get(key,{})) & NPM:
                hits.add((pkg,key+"."+pkg))
    elif path == "pom.xml":
        tree=ET.fromstring(text)
        for i,dep in enumerate(tree.findall(".//{*}dependencies/{*}dependency")):
            pkg=dep.findtext("{*}groupId","").strip()+":"+dep.findtext("{*}artifactId","").strip()
            if pkg in JVM:
                hits.add((pkg,f"dependency[{i+1}]"))
    elif path == "build.gradle":
        for n,line in enumerate(text.splitlines(),1):
            m=re.match(r"""\s*(?:implementation|api|compile|compileOnly|runtimeOnly|testImplementation)\s*\(?\s*['"]([^:'"]+:[^:'"]+)(?:[:'"])""",line)
            if m and m[1] in JVM:
                hits.add((m[1],f"L{n}"))
    elif path == "go.mod":
        group=False
        for n,line in enumerate(text.splitlines(),1):
            line=line.partition("//")[0].strip()
            if line.startswith("require ("):
                group=True
            elif line == ")":
                group=False
            elif group or line.startswith("require "):
                parts=line.removeprefix("require ").split()
                if len(parts)>=2 and go_module(parts[0]):
                    hits.add((go_module(parts[0]),f"L{n}"))
    return hits


SUFFIX = {".py":"python",".js":"javascript",".ts":"typescript",".java":"java",
          ".go":"go",".rs":"rust",".cpp":"cpp",".c":"c",".h":"cpp"}
NODES = {"python":["import_statement","import_from_statement"],"javascript":["import_statement","call_expression"],
         "typescript":["import_statement","call_expression"],"java":["import_declaration"],"go":["import_spec"],
         "rust":["use_declaration"],"cpp":["preproc_include"],"c":["preproc_include"]}


@lru_cache(None)
def parser_query(language):
    q=" ".join("("+node+") @decl" for node in NODES[language])
    return get_parser(language),get_language(language).query(q)


def py_module(module):
    if module in ("google.genai","google.generativeai") or module.startswith(("google.genai.","google.generativeai.")):
        return "google-genai" if "generativeai" not in module else "google-generativeai"
    name=module.split(".")[0].replace("_","-")
    if name == "llama-cpp":
        return "llama-cpp-python"
    return name if name in PYTHON else None


def parse_import(language,node):
    if node.has_error:
        return ()
    if language in ("javascript","typescript"):
        if node.type=="import_statement":
            spec=node.child_by_field_name("source")
        else:
            func=node.child_by_field_name("function")
            args=node.child_by_field_name("arguments")
            if not func or func.text not in (b"require",b"import") or not args or len(args.named_children)!=1:
                return ()
            spec=args.named_children[0]
        if not spec or spec.type!="string":
            return ()
        path=spec.text[1:-1].decode("utf-8","ignore")
        name="/".join(path.split("/")[:2]) if path.startswith("@") else path.split("/")[0]
        return [name] if name in NPM else ()
    value=node.text.decode("utf-8","ignore")
    if language=="python":
        try:
            item=ast.parse(value).body[0]
        except (SyntaxError,ValueError):
            return ()
        if isinstance(item,ast.Import):
            return filter(None,(py_module(p.name) for p in item.names))
        if isinstance(item,ast.ImportFrom) and item.module and not item.level:
            if item.module=="transformers" and any(p.name.endswith("ForCausalLM") for p in item.names):
                return ["transformers:ForCausalLM"]
            if item.module=="google":
                return filter(None,(py_module("google."+p.name) for p in item.names))
            return filter(None,[py_module(item.module)])
    if language=="java":
        m=re.match(r"import\s+(?:static\s+)?([\w.]+)",value)
        return [p for p in JIMPORT if m and m[1].startswith(p+".")]
    if language=="go":
        spec=node.child_by_field_name("path")
        return filter(None,[go_module(spec.text[1:-1].decode())]) if spec else ()
    if language=="rust":
        m=re.match(r"(?:pub\s+)?use\s+(?:::)?(\w+)::",value)
        return [m[1].replace("_","-")] if m and m[1].replace("_","-") in CARGO else ()
    if language in ("cpp","c"):
        spec=node.child_by_field_name("path")
        if spec and spec.text[1:-1] in (b"llama.h",b"llama/llama.h",b"llama-cpp.h"):
            return ["llama.cpp:header"]
    return ()


def specific(path,kind,text):
    if not PREFILTER.search(text):
        return "screened",[]
    if kind=="manifest":
        if path in {"Dockerfile","docker-compose.yml"}:
            return "deployment_not_scored",[]
        try:
            return "screened",sorted(declarations(path,text))
        except (ValueError, yaml.YAMLError, ET.ParseError, TypeError, AttributeError):
            return "manifest_parse_error",[]
    lang=SUFFIX[PurePosixPath(path).suffix.lower()]
    parser,query=parser_query(lang)
    tree=parser.parse(text.encode())
    hits=set()
    for node,_ in query.captures(tree.root_node):
        hits.update((p,f"L{node.start_point[0]+1}") for p in parse_import(lang,node))
    return ("parsed_with_errors" if tree.root_node.has_error else "screened"),sorted(hits)
