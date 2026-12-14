"""Search fixed-commit archives for original ATLAS markers, preferring native witnesses."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
import argparse
import os
from pathlib import Path, PurePosixPath
import tempfile
from zipfile import ZipFile
import expand as scan
from expand import CACHE, DEPENDENCIES, OUT, PATH_TERMS, SUFFIX, classify, hashlib, json, priority, re, requests, rows, zlib

DEEP=CACHE/"deep"
DEEP.mkdir(exist_ok=True)
ARCHIVES=CACHE/"archives"
ARCHIVES.mkdir(exist_ok=True)

def lang_path(path,lang):
    p=PurePosixPath(path)
    if lang=="Java":
        return p.suffix.lower() in {".java",".kt",".kts",".gradle"} or p.name=="pom.xml"
    return p.suffix.lower() in {".cpp",".cc",".cxx",".c",".h",".hpp",".hh",".hxx",".cmake"} or p.name in {"CMakeLists.txt","vcpkg.json","conanfile.txt","conanfile.py"}

NATIVE_HINT=re.compile(rb"openai|open.ai|llama|ollama|anthropic|langchain|langgraph|transformers|cohere|mistral|generative.ai|generativeai|gemini|genai|deepseek|vllm|dashscope|springframework\.ai|chatgpt",re.I)

def deep(r):
    sha=r["sha"]; ident=r["repo"]
    target=DEEP/(sha+".json")
    if target.exists():return
    archive=Path(tempfile.gettempdir())/"atlas-audit97-pinned"/(sha+".zip")
    if not archive.exists():
        meta=CACHE/"trees"/(sha+".z")
        if not meta.exists():return
        tree=json.loads(zlib.decompress(meta.read_bytes()))
        total=sum(x[2] for x in tree["files"])
        if total>320_000_000 or tree["truncated"]:return
        archive=ARCHIVES/(sha+".zip")
        if not archive.exists():
            tmp=archive.with_suffix(".part")
            with requests.get(f"https://codeload.github.com/{ident}/zip/{sha}",stream=True,timeout=(8,45)) as response:
                response.raise_for_status()
                with tmp.open("wb") as out:
                    for b in response.iter_content(262144):out.write(b)
            os.replace(tmp,archive)
    checked=0
    best={}
    with ZipFile(archive) as z:
        assert z.comment.decode()==sha
        choices=[]
        for obj in z.infolist():
            p=obj.filename.partition("/")[2]
            if obj.is_dir() or not obj.file_size or obj.file_size>400000 or ((obj.external_attr>>16)&0o170000)==0o120000:continue
            score=priority(p)
            if score<=-1000:continue
            native=lang_path(p,r["language"])
            choices.append((not native,-score,len(p),p,obj))
        for nonnative,_,__,p,obj in sorted(choices,key=lambda t:t[:4]):
            raw=z.read(obj);checked+=1
            if not NATIVE_HINT.search(raw):continue
            found=classify(p,raw.decode("utf8","ignore"))
            if not found:continue
            rule,marker,loc=found
            label="original" if rule=="released_grammar" else "additional"
            if label not in best:
                best[label]=dict(path=p,blob=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest(),
                                 rule=rule,marker=marker,locator=loc)
            if label=="original" and (not nonnative or "additional" in best):break
            if label=="original" and nonnative:break
    target.write_text(json.dumps(dict(**r,best=best,checked=checked)),encoding="utf8")

if __name__=="__main__":
    parser=argparse.ArgumentParser();parser.add_argument("--workers",type=int,default=12)
    args=parser.parse_args()
    jobs=rows(OUT/"candidate_queue.csv")
    with ThreadPoolExecutor(args.workers) as pool:
        futures={pool.submit(deep,r):r for r in jobs}
        for i,f in enumerate(as_completed(futures),1):
            try:f.result()
            except Exception as exc:print(futures[f]["repo"],str(exc)[:150],flush=True)
            if i%75==0:print(i,flush=True)
