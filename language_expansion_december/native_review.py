"""Locate native code for review. These hits do not automatically enter the cohort."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha1
from pathlib import Path, PurePosixPath
from tempfile import gettempdir
from zipfile import ZipFile
import json
import re
import zlib

from expand import CACHE, OUT, priority, rows, write


SDK = re.compile(r"^\s*import\s+(?:static\s+)?(?:com\.(?:openai|anthropic|unfbx\.chatgpt|theokanning\.openai|azure\.ai\.openai|alibaba\.dashscope)|org\.springframework\.ai|dev\.langchain4j|io\.github\.ollama4j)\.", re.M)
JAVA_CALL = re.compile(r"\.\s*(?:createChatCompletion|streamChatCompletion|chatCompletion|chatCompletions|getChatCompletions(?:Stream)?|chatStream|generateContent|streamGenerateContent|chat|prompt|call)\s*\(")
LLAMA = re.compile(r"\b(?:llama_decode|llama_eval|OgaGenerator_GenerateNextToken)\s*\(")
ENDPOINT = re.compile(r"(?:api\.(?:openai|deepseek)\.com/(?:v1/)?(?:chat/completions|responses|completions)|api\.anthropic\.com/v1/messages)", re.I)
POST = re.compile(r"\.post\s*\(|\.POST\s*\(|postFor(?:Object|Entity)\s*\(|\bHttpPost\s*\(|CURLOPT_POSTFIELDS|(?:->|\.)post\s*\(|setRequestMethod\s*\(\s*\"POST\"|\.method\s*\(\s*\"POST\"", re.I)


def bytes_for_review(r):
    sha = r["sha"]
    archive = Path(gettempdir()) / "atlas-audit97-pinned" / (sha + ".zip")
    if not archive.is_file():
        archive = CACHE / "archives" / (sha + ".zip")
    cpp = {".c", ".cpp", ".cxx", ".cc", ".h", ".hpp", ".hh", ".hxx"}
    extensions = {".java", ".kt"} if r["language"] == "Java" else cpp
    def priority_key(p):
        return (-priority(p), len(p), p)
    def eligible(p, size):
        return 0 < size <= 400000 and PurePosixPath(p).suffix.lower() in extensions and priority(p) > -1000
    if archive.is_file():
        with ZipFile(archive) as z:
            assert z.comment.decode() == sha
            entries = [(x.filename.partition("/")[2], x) for x in z.infolist()
                       if not x.is_dir() and ((x.external_attr >> 16) & 0o170000) != 0o120000]
            for p, x in sorted(entries, key=lambda pair: priority_key(pair[0])):
                if eligible(p, x.file_size):
                    yield p, z.read(x)
    else:
        meta = CACHE / "trees" / (sha + ".z")
        if not meta.is_file():
            return
        entries = json.loads(zlib.decompress(meta.read_bytes()))["files"]
        for p, oid, size in sorted(entries, key=lambda item: priority_key(item[0])):
            blob = CACHE / "blobs" / (oid + ".z")
            if eligible(p, size) and blob.is_file():
                raw = zlib.decompress(blob.read_bytes())
                assert oid == git_blob(raw)
                yield p, raw


def git_blob(raw):
    return sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


def find(r):
    for path, raw in bytes_for_review(r):
        if not re.search(rb"openai|chatgpt|springframework\.ai|anthropic|dashscope|langchain4j|llama_decode|llama_eval|OgaGenerator|deepseek|ollama4j", raw, re.I):
            continue
        body = raw.decode("utf-8", "replace")
        groups = []
        if ENDPOINT.search(body) and POST.search(body):
            groups.append(("generation_endpoint_post", ENDPOINT.search(body), POST.search(body)))
        if r["language"] == "Java" and SDK.search(body) and re.search(r"ChatModel|ChatClient|ChatCompletion|ChatMessage|OpenAiService|ChatResponse|GenerationParam", body):
            for call in JAVA_CALL.finditer(body):
                groups.append(("sdk_generation_source", call, SDK.search(body)))
        if r["language"] == "C++":
            for call in LLAMA.finditer(body):
                prefix = body[body.rfind("\n", 0, call.start()) + 1:call.start()]
                if re.search(r"=\s*$|\breturn\s+$|(?:if|while)\s*\(\s*$", prefix):
                    groups.append(("native_inference_call", call, call))
        for rule, hit, supporting in groups:
            line_start = body.rfind("\n", 0, hit.start()) + 1
            if body[line_start:hit.start()].lstrip().startswith(("//", "/*", "*", "#")):
                continue
            return dict(repo_id=r["repo_id"], repo=r["repo"], sha=r["sha"], language=r["language"],
                        path=path, blob=git_blob(raw), rule=rule, marker=hit.group().strip(), 
                        locator="L"+str(body.count("\n", 0, hit.start())+1),
                        support_locator="L"+str(body.count("\n", 0, supporting.start())+1))


if __name__ == "__main__":
    jobs = rows(OUT / "candidate_queue.csv")
    with ThreadPoolExecutor(8) as pool:
        hits = [hit for hit in pool.map(find, jobs) if hit]
    write(OUT / "native_proposals.csv", hits)
