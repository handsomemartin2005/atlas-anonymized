"""Fetch and verify the selected Glances evidence against the frozen commit and Git blob IDs."""
import base64
import csv
import hashlib
from pathlib import Path
import requests

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/"full_update/source/Data"
REPO="nicolargo/glances"
COMMIT="9c8548e8f14c91d928784b2c1897e11c6ff47cf5"
FILES={
"docs/aoa/llm_reporter.rst":("359f9c24663f466ff05f87d11279e92ad65faec7",[
 (16,20,"current CPU, memory","report inputs"),(34,37,"OpenAI-compatible API","installation and compatibility"),
 (73,81,"localhost:11434/v1","named configuration options and default")]),
"glances/plugins/llm_reporter/llm_reporter.py":("21319015cb44a4e4d3dafb80c83c6e1672621e6a",[
 (34,35,"localhost:11434/v1","loopback default"),(49,53,'LLMProvider.OLLAMA: "openai"',"named providers share one module"),
 (96,99,"base_url = base_url or _OLLAMA_DEFAULT_BASE_URL","Ollama fallback and explicit override"),
 (159,174,"r = sdk.completion(","LiteLLM framework route"),(176,189,"client.messages.create","Anthropic request"),(193,206,"client.chat.completions.create","shared OpenAI and Ollama request"),
 (200,204,'"max_tokens" if config.provider is LLMProvider.OLLAMA else "max_completion_tokens"',"provider-specific token limit")])}


if __name__=="__main__":
    rows=[]
    for name,(oid,locators) in FILES.items():
        response=requests.get(f"https://api.github.com/repos/{REPO}/contents/{name}",params={"ref":COMMIT},timeout=25)
        response.raise_for_status()
        result=response.json();raw=base64.b64decode(result["content"])
        assert result["sha"]==hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==oid
        lines=raw.decode().splitlines()
        for start,end,token,interpretation in locators:
            assert token in "\n".join(lines[start-1:end])
            rows.append(dict(repo=REPO,commit=COMMIT,path=name,blob=oid,first=start,last=end,verified_token=token,
                             evidence=interpretation,url=f"https://github.com/{REPO}/blob/{COMMIT}/{name}#L{start}-L{end}"))
    with (DATA/"round6_glances_evidence.csv").open("w",encoding="utf8",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=rows[0].keys());writer.writeheader();writer.writerows(rows)

