"""Materialize adjudicated source calls from pinned files; assert the reviewed lines."""
from pathlib import Path
from tempfile import gettempdir
import json
import zlib
from zipfile import ZipFile
from export import OUT, CACHE, rows, write
from hashlib import sha1


# Each record gives the decisive source line and a corroborating line in that file.
REVIEW = [
    ("b4rtaz/distributed-llama", "src/dllama-api.cpp", 253, "inference->forward()", 255, "sampler->sample(inference->outputPipe)"),
    ("google/gemma.cpp", "gemma/api_server.cc", 252, "state.gemma->Generate(", 246, "Tokenizer().Decode("),
    ("tjake/Jlama", "jlama-net/src/main/java/com/github/tjake/jlama/net/openai/OpenAIChatService.java", 112, "model.generate(", 119, "ChatCompletionStreamResponseDelta().content(t)"),
    ("agents-flex/agents-flex", "agents-flex-graph/agents-flex-graph-extractor/src/main/java/com/agentsflex/graph/extractor/LlmGraphExtractor.java", 93, "chatModel.chat(", 94, "parser.parse(response"),
    ("RWKV/rwkv.cpp", "tests/test_context_cloning.c", 23, "rwkv_eval(ctx, prompt[0]", 26, "state, state, logits"),
    ("techa03/goodsKill", "goodskill-ai/src/main/java/com/goodskill/ai/service/QaService.java", 78, "chatClient.prompt(prompt).call().chatResponse()", 78, "ChatResponse"),
    ("smartloli/EFAK", "efak-web/src/main/java/org/kafka/eagle/web/service/gateway/OpenAIGatewayServiceImpl.java", 139, ".POST(HttpRequest.BodyPublishers.ofString(requestBody))", 151, "httpClient.send(httpRequest"),
    ("Grt1228/chatgpt-java", "OpenAiClient.java", 700, "this.openAiApi.chatCompletion(", 698, "ChatCompletionResponse"),
    ("TheoKanning/openai-java", "OpenAiService.java", 148, "api.createChatCompletion(", 147, "ChatCompletionRequest"),
    ("hncboy/ai-beehive", "RoomOpenAiChatApiResponseEmitter.java", 127, ".streamChatCompletion(", 127, "chatCompletion"),
    ("novicezk/midjourney-proxy", "GPTTranslateServiceImpl.java", 72, ".chatCompletion(", 66, "ChatCompletion.builder()"),
    ("microsoft/XStudio", "AzureOpenAIServiceClient.java", 62, ".getChatCompletions(", 59, "ChatCompletionsOptions"),
    ("aress31/burpgpt", "GPTClient.java", 93, "api.openai.com/v1/completions", 107, ".post(body)"),
    ("YuvDwi/Steve", "OpenAIClient.java", 16, "api.openai.com/v1/chat/completions", 43, ".POST("),
    ("royshil/obs-localvocal", "openai.cpp", 53, "api.openai.com/v1/chat/completions", 88, "CURLOPT_POSTFIELDS"),
    ("pbek/QOwnNotes", "openaiservice.cpp", 179, "api.openai.com/v1/chat/completions", 454, "->post(request, data)"),
    ("dvorka/mindforger", "openai_wingman.cpp", 263, "api.openai.com/v1/chat/completions", 271, "networkManager.post("),
    ("lealone/Lealone", "DeepSeekCodeAgent.java", 34, "api.deepseek.com/chat/completions", 41, 'setRequestMethod("POST")'),
    ("itwanger/paicoding", "DeepSeekTest.java", 37, "api.deepseek.com/chat/completions", 37, ".postForObject("),
    ("apache/eventmesh", "ChatgptSourceConnector.java", 125, "api.openai.com/v1/chat/completions", 126, 'setRequestMethod("POST")'),
    ("LaurieWired/Malimite", "AIBackend.java", 55, "api.openai.com/v1/chat/completions", 157, 'setRequestMethod("POST")'),
    ("zongzibinbin/MallChat", "ChatGPTUtils.java", 25, "api.openai.com/v1/chat/completions", 176, ".post("),
    ("iwxyi/MagicalDanmaku", "AI弹幕过滤.js", 87, "api.deepseek.com/v1/chat/completions", 97, 'method: "POST"'),
]


def read_blob(r, w):
    blob = CACHE / "blobs" / (w["blob"] + ".z")
    if blob.is_file():
        raw = zlib.decompress(blob.read_bytes())
    else:
        archived = [Path(gettempdir()) / "atlas-audit97-pinned", CACHE / "archives"]
        path = next(d / (r["sha"] + ".zip") for d in archived if (d / (r["sha"] + ".zip")).is_file())
        with ZipFile(path) as z:
            assert z.comment.decode() == r["sha"]
            raw = z.read(z.namelist()[0].split("/")[0] + "/" + w["path"])
    assert sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest() == w["blob"]
    return raw


def candidates(r):
    first = json.loads((CACHE / "results" / (r["sha"] + ".json")).read_text())["hit"]
    if first:
        yield first
    deep = CACHE / "deep" / (r["sha"] + ".json")
    if deep.exists():
        yield from json.loads(deep.read_text())["best"].values()
    yield from (w for w in rows(OUT / "native_proposals.csv") if w["repo_id"] == r["repo_id"])


if __name__ == "__main__":
    jobs = {r["repo"]:r for r in rows(OUT / "candidate_queue.csv")}
    decisions = []
    for repo, tail, line, mark, second, assertion in REVIEW:
        r = jobs[repo]
        if "/" in tail:
            from native_review import bytes_for_review, git_blob
            raw = next(raw for path, raw in bytes_for_review(r) if path == tail)
            w = dict(path=tail, blob=git_blob(raw))
        else:
            w = next(w for w in candidates(r) if w["path"].split("/")[-1] == tail)
            raw = read_blob(r, w)
        lines = raw.decode("utf-8", "replace").splitlines()
        assert mark in lines[line-1] and assertion in lines[second-1], (repo, line, second)
        if repo in {"b4rtaz/distributed-llama", "google/gemma.cpp", "tjake/Jlama", "RWKV/rwkv.cpp"}:
            rule = "reviewed_local_inference"
        elif ".com/" in mark or repo == "smartloli/EFAK":
            rule = "reviewed_provider_request"
        else:
            rule = "reviewed_generation_sdk_call"
        decisions.append(dict(repo_id=r["repo_id"], repo=repo, sha=r["sha"], path=w["path"], blob=w["blob"],
            rule=rule, marker=mark, locator=f"L{line}", support_locator=f"L{second}", support_marker=assertion, decision="accept"))
    write("review_decisions.csv", decisions)
