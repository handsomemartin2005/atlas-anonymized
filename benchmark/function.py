# -*- coding: utf-8 -*-
from __future__ import annotations

"""
function_benchmark_packed_softacc.py

python function.py --run all --threshold 2

把你贴的“打包版 function.py（含 openrouter_client/common/method1-4/run_all）”
中的评测指标从 strict exact-match 改为“吻合度 match_acc”:

  match_acc = |GT ∩ Pred| / |GT|

因此：GT=4 个功能，Pred 命中 3 个 => 0.75（不再是 0）。

说明：
- 保留 micro_precision / micro_recall / micro_f1（集合 TP/FP/FN）
- 同时保留 exact_match_acc 作为参考（可忽略）
"""

# ====== Embedded: llm_client.py ======
import os
import json
from typing import Any, Dict

OPENROUTER_BASE = "https://openrouter.ai/api/v1"
DEEPSEEK_BASE = "https://api.deepseek.com"
BENCHMARK_LLM_PROVIDER = "openrouter"
BENCHMARK_DEEPSEEK_MODEL = ""
BENCHMARK_DEEPSEEK_THINKING = ""
BENCHMARK_DEEPSEEK_REASONING_EFFORT = ""


def normalize_llm_provider(provider: str | None) -> str:
    p = (provider or "openrouter").strip().lower().replace("_", "-")
    if p in ("openrouter", "or"):
        return "openrouter"
    if p in ("deepseek", "deepseek-v4-flash", "deepseek-v4-pro", "ds", "ds-v4-flash", "ds-v4-pro"):
        return "deepseek"
    raise ValueError(f"不支持的 llm provider: {provider}")


def set_benchmark_llm_provider(provider: str | None) -> None:
    global BENCHMARK_LLM_PROVIDER
    BENCHMARK_LLM_PROVIDER = normalize_llm_provider(provider)


def set_deepseek_options(model: str | None = None, thinking: str | None = None, reasoning_effort: str | None = None) -> None:
    global BENCHMARK_DEEPSEEK_MODEL, BENCHMARK_DEEPSEEK_THINKING, BENCHMARK_DEEPSEEK_REASONING_EFFORT
    if model:
        BENCHMARK_DEEPSEEK_MODEL = model.strip()
    if thinking:
        BENCHMARK_DEEPSEEK_THINKING = thinking.strip().lower()
    if reasoning_effort:
        BENCHMARK_DEEPSEEK_REASONING_EFFORT = reasoning_effort.strip().lower()


def get_openrouter_env() -> Dict[str, str]:
    api_key = (os.getenv("OPENROUTER_API_KEY") or "").strip()
    model = (os.getenv("OPENROUTER_MODEL") or "").strip()
    if not api_key:
        raise RuntimeError("缺少环境变量 OPENROUTER_API_KEY（例如 sk-or-v1-xxxxxx）")
    if not model:
        raise RuntimeError("缺少环境变量 OPENROUTER_MODEL（例如 openai/gpt-5.2）")
    return {
        "api_key": api_key,
        "base_url": OPENROUTER_BASE,
        "model": model,
        "http_referer": (os.getenv("OPENROUTER_HTTP_REFERER") or "http://localhost").strip(),
        "x_title": (os.getenv("OPENROUTER_X_TITLE") or "atlas-benchmark").strip(),
    }


def get_deepseek_env() -> Dict[str, str]:
    api_key = (os.getenv("DEEPSEEK_API_KEY") or "").strip()
    if not api_key:
        raise RuntimeError("缺少环境变量 DEEPSEEK_API_KEY")
    return {
        "api_key": api_key,
        "base_url": (os.getenv("DEEPSEEK_BASE") or DEEPSEEK_BASE).strip().rstrip("/"),
        "model": (BENCHMARK_DEEPSEEK_MODEL or os.getenv("DEEPSEEK_MODEL") or "deepseek-v4-pro").strip(),
        "thinking": (BENCHMARK_DEEPSEEK_THINKING or os.getenv("DEEPSEEK_THINKING") or "enabled").strip().lower(),
        "reasoning_effort": (BENCHMARK_DEEPSEEK_REASONING_EFFORT or os.getenv("DEEPSEEK_REASONING_EFFORT") or "").strip().lower(),
    }


def get_llm_env() -> Dict[str, str]:
    if BENCHMARK_LLM_PROVIDER == "deepseek":
        env = get_deepseek_env()
        env["provider"] = "deepseek"
        return env
    env = get_openrouter_env()
    env["provider"] = "openrouter"
    return env


def build_client() -> Any:
    try:
        from openai import OpenAI
    except ImportError as e:
        raise RuntimeError("缺少依赖 openai，请先运行：python -m pip install -r requirements.txt") from e
    env = get_llm_env()
    return OpenAI(base_url=env["base_url"], api_key=env["api_key"])


def chat_json_llm(
    client: Any,
    prompt: str,
    system: str = "严格按要求，仅输出 JSON。",
    temperature: float = 0.1,
    timeout: int = 120,
    enable_reasoning: bool = False,
) -> Dict[str, Any]:
    """
    统一 JSON 输出：如果模型输出夹杂文本，会尝试截取 { ... } 解析。
    """
    env = get_llm_env()
    extra_headers = None
    extra_body = None
    response_format = None
    if env["provider"] == "openrouter":
        extra_headers = {
            "HTTP-Referer": env["http_referer"],
            "X-Title": env["x_title"],
        }
        extra_body = {"reasoning": {"enabled": True}} if enable_reasoning else None
    elif env["provider"] == "deepseek":
        response_format = {"type": "json_object"}
        extra_body = {}
        thinking = env.get("thinking", "enabled")
        reasoning_effort = env.get("reasoning_effort", "")
        if thinking in ("enabled", "disabled"):
            extra_body["thinking"] = {"type": thinking}
        if reasoning_effort in ("low", "medium", "high", "max"):
            extra_body["reasoning_effort"] = reasoning_effort
        elif reasoning_effort == "xhigh":
            extra_body["reasoning_effort"] = "max"
        if not extra_body:
            extra_body = None

    kwargs = {
        "model": env["model"],
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": prompt},
        ],
        "temperature": float(temperature),
        "timeout": timeout,
    }
    if extra_headers is not None:
        kwargs["extra_headers"] = extra_headers
    if extra_body is not None:
        kwargs["extra_body"] = extra_body
    if response_format is not None:
        kwargs["response_format"] = response_format

    resp = client.chat.completions.create(**kwargs)
    content = resp.choices[0].message.content or ""

    try:
        return json.loads(content)
    except Exception:
        l = content.find("{")
        r = content.rfind("}")
        if l != -1 and r != -1 and r > l:
            return json.loads(content[l : r + 1])
        raise


def chat_json_openrouter(
    client: Any,
    prompt: str,
    system: str = "严格按要求，仅输出 JSON。",
    temperature: float = 0.1,
    timeout: int = 120,
    enable_reasoning: bool = False,
) -> Dict[str, Any]:
    return chat_json_llm(
        client=client,
        prompt=prompt,
        system=system,
        temperature=temperature,
        timeout=timeout,
        enable_reasoning=enable_reasoning,
    )


# ====== Embedded: common.py ======
import re
from pathlib import Path
from typing import Dict, List, Tuple, Set, Any

import pandas as pd


def provider_suffix() -> str:
    if BENCHMARK_LLM_PROVIDER == "openrouter":
        return ""
    env = get_deepseek_env()
    model = env["model"].replace("-", "_")
    thinking = env.get("thinking", "enabled").replace("-", "_")
    return f"_{model}_thinking_{thinking}"


def output_path(path: str) -> str:
    p = Path(path)
    suffix = provider_suffix()
    if not suffix:
        return str(p)
    return str(p.with_name(f"{p.stem}{suffix}{p.suffix}"))

# 你的 17 功能编号 -> 标签
FUNC_ID_MAP: Dict[int, str] = {
    1: "对话/文本生成",
    2: "检索/向量嵌入",
    3: "文档解析/OCR/表格抽取",
    4: "图像识别/检测",
    5: "图像生成/编辑",
    6: "视频分析/增强",
    7: "语音识别(ASR)/说话人",
    8: "语音合成/语音生成(TTS)",
    9: "语音降噪/音频处理",
    10: "翻译/摘要/信息抽取",
    11: "安全/审核/过滤",
    12: "Agent/自动化/工具调用",
    13: "训练/微调/蒸馏",
    14: "推理服务/加速",
    15: "网页抓取/清洗",
    16: "网络流量分析/日志",
    17: "推荐/搜索/排序",
}
TAG_TO_ID = {v: k for k, v in FUNC_ID_MAP.items()}


def parse_full_name_from_url(url: str) -> str:
    if not isinstance(url, str):
        return ""
    m = re.search(r"github\.com/([^/\s]+)/([^/\s#?]+)", url)
    if not m:
        return ""
    owner, repo = m.group(1).strip(), m.group(2).strip()
    repo = repo.replace(".git", "")
    return f"{owner}/{repo}"


def parse_ids(cell: Any, lo: int = 1, hi: int = 17) -> List[int]:
    if cell is None:
        return []
    s = str(cell)
    nums = re.findall(r"\d+", s)
    out: List[int] = []
    for n in nums:
        try:
            v = int(n)
            if lo <= v <= hi:
                out.append(v)
        except Exception:
            pass
    # 去重保序
    seen = set()
    uniq = []
    for v in out:
        if v not in seen:
            seen.add(v)
            uniq.append(v)
    return uniq


def ids_to_tags(ids: List[int]) -> List[str]:
    return [FUNC_ID_MAP[i] for i in ids if i in FUNC_ID_MAP]


def tags_to_ids(tags: List[str]) -> List[int]:
    ids = []
    for t in tags:
        if t in TAG_TO_ID:
            ids.append(TAG_TO_ID[t])
    return sorted(set(ids))


def load_benchmark_csv(path: str) -> pd.DataFrame:
    df = pd.read_csv(path, encoding="utf-8-sig", dtype=str, keep_default_na=False)
    cols = {c.strip(): c for c in df.columns}
    if "URL" not in cols:
        raise ValueError(f"benchmark.csv 缺少 URL 列，现有列：{list(df.columns)}")
    func_col = cols.get("功能") or cols.get("鍔熻兘")
    if not func_col and len(df.columns) >= 2:
        func_col = df.columns[1]
    if not func_col:
        raise ValueError(f"benchmark.csv 缺少 功能 列，现有列：{list(df.columns)}")
    df[func_col] = df[func_col].replace({"??": "", "????": ""})
    df = df[df[func_col].astype(str).str.strip().ne("")].copy()
    df["_URL"] = df[cols["URL"]].astype(str)
    df["_full_name"] = df["_URL"].apply(parse_full_name_from_url)
    df["_gt_func_ids"] = df[func_col].apply(parse_ids)
    df["_gt_func_tags"] = df["_gt_func_ids"].apply(ids_to_tags)
    return df


def set_metrics(gt: Set[int], pred: Set[int]) -> Tuple[float, float, float]:
    # precision, recall, f1
    if not pred and not gt:
        return 1.0, 1.0, 1.0
    if not pred and gt:
        return 0.0, 0.0, 0.0
    if pred and not gt:
        return 0.0, 0.0, 0.0
    inter = len(gt & pred)
    p = inter / max(1, len(pred))
    r = inter / max(1, len(gt))
    f1 = 0.0 if (p + r) == 0 else (2 * p * r / (p + r))
    return p, r, f1


def match_score(gt: Set[int], pred: Set[int]) -> float:
    """
    吻合度得分（主指标）：|GT ∩ Pred| / |GT|
    - GT=4, 命中3个 => 0.75
    - GT 为空：Pred 也空 => 1；Pred 非空 => 0
    """
    if not gt:
        return 1.0 if not pred else 0.0
    return len(gt & pred) / max(1, len(gt))


def evaluate(df: pd.DataFrame, pred_col: str) -> Dict[str, float]:
    # pred_col 里存的是 "1|2|12" 或者 "1,2" 等
    total = len(df)
    exact = 0
    micro_tp = micro_fp = micro_fn = 0
    match_sum = 0.0
    sum_pred = sum_inter = sum_gt = 0

    for _, row in df.iterrows():
        gt = set(row["_gt_func_ids"] or [])
        pred_ids = set(parse_ids(row.get(pred_col, "")))

        if gt == pred_ids:
            exact += 1

        micro_tp += len(gt & pred_ids)
        micro_fp += len(pred_ids - gt)
        micro_fn += len(gt - pred_ids)
        sum_gt += len(gt)
        sum_pred += len(pred_ids)
        sum_inter += len(gt & pred_ids)

        match_sum += match_score(gt, pred_ids)

    micro_p = micro_tp / max(1, micro_tp + micro_fp)
    micro_r = micro_tp / max(1, micro_tp + micro_fn)
    micro_f1 = 0.0 if (micro_p + micro_r) == 0 else (2 * micro_p * micro_r / (micro_p + micro_r))

    return {
        "n": total,
        "match_acc": match_sum / max(1, total),  # ✅ 你要的吻合度准确率
        "exact_match_acc": exact / max(1, total),  # 参考（可忽略）
        "micro_precision": micro_p,
        "micro_recall": micro_r,
        "micro_f1": micro_f1,
        "sum_gt": int(sum_gt),
        "sum_pred": int(sum_pred),
        "sum_inter": int(sum_inter),
    }


# ====== Embedded: method1_regex ======
import re as _re
from typing import List as _List

try:
    from tqdm import tqdm
except ImportError:
    def tqdm(iterable, **_kwargs):
        return iterable

BENCHMARK_CSV = r"E:\pycharm\atlas\benchmark\benchmark.csv"
OUT_CSV = r"E:\pycharm\atlas\benchmark\output\func_eval_method1_regex.csv"
README_DIR = Path(r"E:\pycharm\atlas\legacy\readme_cache")

AI_FUNCTION_MAP = {
    "functions": {
        "对话/文本生成": [
            r"chatbot",
            r"chat[-_ ]?(gpt|bot)",
            r"\bllm\b",
            r"text[-_ ]?generation",
            r"completion",
        ],
        "检索/向量嵌入": [
            r"embedding",
            r"sentence[-_ ]?transformers?",
            r"\bfaiss\b",
            r"\bchroma\b",
            r"\bmilvus\b",
            r"\bpgvector\b",
            r"\bann(search)?\b",
            r"semantic[-_ ]?search",
            r"\bretrieval\b",
            r"vector[-_ ]?(db|store)",
        ],
        "文档解析/OCR/表格抽取": [
            r"\bocr\b",
            r"\bpaddleocr\b",
            r"\btesseract\b",
            r"doc(layout|parser)",
            r"layout(parser|lm|analysis)",
            r"table( ?(extraction|recognition|structure))",
            r"pdf( ?(parser|extract|miner|plumber))",
            r"documents? (parsing|extraction)",
            r"\bunstructured\b",
            r"\bdocling\b",
            r"\btextract\b",
            r"\bmarkdownify\b",
            r"\breadability\b",
        ],
        "图像识别/检测": [
            r"image (classification|recognition|tagging)",
            r"object[-_ ]?detection",
            r"\byolo(v[345678x]?)?\b",
            r"\bultralytics\b",
            r"\bmmdetection\b",
            r"\bsegmentation\b",
            r"\bsam\b",
            r"\bdetectron2\b",
            r"\bopencv\b",
        ],
        "图像生成/编辑": [
            r"stable[-_ ]diffusion",
            r"\bdiffusers\b",
            r"\bsdxl\b",
            r"inpaint(ing)?",
            r"\bcontrolnet\b",
            r"\blora\b",
            r"\bimg2img\b",
            r"\btext2img\b",
            r"latent diffusion",
        ],
        "视频分析/增强": [
            r"video (super[-_ ]?resolution|sr)",
            r"de(interlace|blur)",
            r"frame interpolation",
            r"\bvfi\b",
            r"scene detection",
            r"action recognition",
            r"video caption",
            r"video summar(y|ization)",
        ],
        "语音识别(ASR)/说话人": [
            r"\bwhisper(\.cpp)?\b",
            r"\basr\b",
            r"automatic speech recognition",
            r"\bvad\b",
            r"speaker (diarization|verification)",
            r"\bwebrtcvad\b",
        ],
        "语音合成/语音生成(TTS)": [
            r"\btts\b",
            r"text[-_ ]to[-_ ]speech",
            r"\bcoqui[-_ ]tts\b",
            r"\bvits\b",
            r"\bxtts\b",
            r"\brvc\b",
        ],
        "语音降噪/音频处理": [
            r"denoise|noise reduction",
            r"audio (enhancement|separation|source)",
            r"beamforming",
            r"dereverberation",
            r"\bnsnet\b",
            r"\bdemucs\b",
        ],
        "翻译/摘要/信息抽取": [
            r"translation",
            r"translate",
            r"summar(y|ization)",
            r"\bqa( ?system)?\b",
            r"information extraction",
            r"\bner\b",
            r"relation extraction",
        ],
        "安全/审核/过滤": [
            r"content (safety|moderation|filter)",
            r"red[-_ ]teaming",
            r"jailbreak detection",
            r"toxicity",
            r"\bnsfw\b",
        ],
        "Agent/自动化/工具调用": [
            r"\bagent\b",
            r"tool[-_ ]use",
            r"function call",
            r"action graph",
            r"\bautogen\b",
            r"crew(ai)?",
        ],
        "训练/微调/蒸馏": [
            r"finetune|fine[-_ ]tuning",
            r"\bsft\b",
            r"\bdpo\b",
            r"\bppo\b",
            r"\blora\b",
            r"\bqlora\b",
            r"distill(ation)?",
            r"\brlhf\b",
            r"pretrain",
        ],
        "推理服务/加速": [
            r"\bvllm\b",
            r"tgi|text[-_ ]generation[-_ ]inference",
            r"tensor(rt)?",
            r"\bonnxruntime\b",
            r"gguf|llama\.cpp",
        ],
        "网页抓取/清洗": [
            r"crawler|scraper",
            r"playwright|selenium",
            r"\breadability\b",
            r"markdown output|result\.markdown",
            r"\btrafilatura\b",
            r"extraction pipeline",
        ],
        "网络流量分析/日志": [
            r"pcap|wireshark|netflow|zeek|suricata",
            r"traffic (analysis|anomaly)",
            r"ids|ips",
            r"packet (parse|inspect)",
            r"log (ingestion|parsing|analy(sis|tics))",
        ],
        "推荐/搜索/排序": [
            r"recommender|recommendation",
            r"ranking",
            r"\bctr\b|\bcvr\b",
            r"search engine",
            r"\bbm25\b",
            r"elasticsearch|opensearch",
        ],
    }
}


def repo_key(full_name: str) -> str:
    return str(full_name).strip().replace("/", "___")


def read_readme(full_name: str, max_bytes: int = 400_000) -> str:
    p = README_DIR / f"{repo_key(full_name)}.md"
    if p.exists():
        return p.read_bytes()[:max_bytes].decode("utf-8", "ignore")
    return ""


def predict_tags_by_regex(text: str) -> _List[str]:
    if not text:
        return []
    t = text.lower()
    hits: _List[str] = []
    for tag, patterns in AI_FUNCTION_MAP["functions"].items():
        for pat in patterns:
            if _re.search(pat, t, flags=_re.I):
                hits.append(tag)
                break
    # 去重保序
    seen = set()
    out = []
    for x in hits:
        if x not in seen:
            seen.add(x)
            out.append(x)
    return out


def run_method1_regex():
    df = load_benchmark_csv(BENCHMARK_CSV)

    preds = []
    for _, row in tqdm(df.iterrows(), total=len(df), ncols=90, desc="M1 regex"):
        repo = row["_full_name"]
        readme = read_readme(repo)
        tags = predict_tags_by_regex(readme)
        ids = tags_to_ids(tags)
        preds.append("|".join(map(str, ids)))

    df["m1_pred_func_ids"] = preds
    metrics = evaluate(df, "m1_pred_func_ids")
    print("[M1] metrics:", metrics)

    Path(OUT_CSV).parent.mkdir(parents=True, exist_ok=True)
    df_out = df[["_URL", "_full_name", "_gt_func_ids", "m1_pred_func_ids"]].copy()
    df_out.rename(columns={"_URL": "URL", "_full_name": "full_name"}, inplace=True)
    df_out.to_csv(OUT_CSV, index=False, encoding="utf-8-sig")
    print("[DONE] wrote:", OUT_CSV)


# ====== Embedded: method2_llm_url ======
OUT_CSV_M2 = r"E:\pycharm\atlas\benchmark\output\func_eval_method2_llm_url.csv"
ALL_FUNCTION_TAGS = list(FUNC_ID_MAP.values())

PROMPT_M2 = """你是代码仓库功能标签的分类审核助手。
仅根据仓库 URL（不允许访问网页内容、不要假设你能打开网页），推断该仓库可能涉及哪些“AI 相关功能”。
在给出功能标签时，只能从候选集里选择（可多选）：
{candidates}

规则：
- 如果你不确定，请宁可少选或返回空列表。
- 输出必须是 JSON：
{{
  "functions": ["标签1","标签2"],
  "reason": "20-80字中文理由（基于URL/仓库名关键词推断，若无把握就说明不确定）"
}}

仓库 URL：{url}
"""


def llm_predict_url(url: str):
    client = build_client()
    prompt = PROMPT_M2.format(candidates="; ".join(ALL_FUNCTION_TAGS), url=url)
    js = chat_json_openrouter(client, prompt, temperature=0.1, timeout=120)
    funcs = js.get("functions") or []
    if isinstance(funcs, str):
        funcs = [funcs]
    funcs = [f for f in funcs if f in ALL_FUNCTION_TAGS]
    reason = (js.get("reason") or "").strip()[:200]
    return funcs, reason


def run_method2_llm_url():
    df = load_benchmark_csv(BENCHMARK_CSV)

    pred_ids_list = []
    reasons = []
    for _, row in tqdm(df.iterrows(), total=len(df), ncols=90, desc="M2 llm-url"):
        url = row["_URL"]
        try:
            funcs, reason = llm_predict_url(url)
        except Exception as e:
            funcs = []
            reason = f"ERROR: {type(e).__name__}: {str(e)[:200]}"
        ids = tags_to_ids(funcs)
        pred_ids_list.append("|".join(map(str, ids)))
        reasons.append(reason)

    df["m2_pred_func_ids"] = pred_ids_list
    df["m2_reason"] = reasons

    metrics = evaluate(df, "m2_pred_func_ids")
    print("[M2] metrics:", metrics)

    out_csv = output_path(OUT_CSV_M2)
    Path(out_csv).parent.mkdir(parents=True, exist_ok=True)
    df_out = df[["_URL", "_full_name", "_gt_func_ids", "m2_pred_func_ids", "m2_reason"]].copy()
    df_out.rename(columns={"_URL": "URL", "_full_name": "full_name"}, inplace=True)
    df_out.to_csv(out_csv, index=False, encoding="utf-8-sig")
    print("[DONE] wrote:", out_csv)


# ====== Embedded: method3_llm_readme_prompt ======
OUT_CSV_M3 = r"E:\pycharm\atlas\benchmark\output\func_eval_method3_llm_readme_prompt.csv"

AI_FUNCTION_MAP_M3 = {
    "schema": "ai_function_map.v1",
    "functions": {k: [] for k in FUNC_ID_MAP.values()},
    "component_to_function": {
        "openai": "对话/文本生成",
        "gpt-": "对话/文本生成",
        "langchain": "Agent/自动化/工具调用",
        "llama-index": "检索/向量嵌入",
        "sentence-transformers": "检索/向量嵌入",
        "faiss": "检索/向量嵌入",
        "chroma": "检索/向量嵌入",
        "milvus": "检索/向量嵌入",
        "whisper": "语音识别(ASR)/说话人",
        "coqui-tts": "语音合成/语音生成(TTS)",
        "ultralytics": "图像识别/检测",
        "mmdetection": "图像识别/检测",
        "diffusers": "图像生成/编辑",
        "stable-diffusion": "图像生成/编辑",
        "onnxruntime": "推理服务/加速",
        "vllm": "推理服务/加速",
        "llama.cpp": "推理服务/加速",
        "crawl4ai": "网页抓取/清洗",
    },
}

COMP_HINTS_M3 = "; ".join([f"{k}→{v}" for k, v in AI_FUNCTION_MAP_M3["component_to_function"].items()])


PROMPT_TMPL_M3 = """你是代码仓库功能标签的分类审核助手。
请根据下方 README 文本，判断该仓库主要涉及哪些“AI 相关功能”。
在给出功能标签时，只能从这个候选集里选择（可多选）：
{candidates}

额外提示（组件→功能对照，仅供参考）：
{comp_hints}

规则：
- 只看 README 中明确体现的功能；能举出证据词更好（库名/接口名/示例命令等）。
- 若功能模糊或无证据，请不要勉强勾选。
- 输出必须是 JSON：
{{
  "functions": ["标签1","标签2", ...],
  "reason": "<30-120字中文理由，引用1-3个证据词>"
}}

README（截断前 4000 字）：
```
{readme}
```"""


def llm_predict_readme(readme: str):
    if not readme or len(readme.strip()) < 120:
        return [], "README太短或为空"
    prompt = PROMPT_TMPL_M3.format(
        candidates="; ".join(ALL_FUNCTION_TAGS),
        comp_hints=COMP_HINTS_M3,
        readme=readme[:4000],
    )
    client = build_client()
    js = chat_json_openrouter(client, prompt, temperature=0.1, timeout=180)
    funcs = js.get("functions") or []
    if isinstance(funcs, str):
        funcs = [funcs]
    funcs = [f for f in funcs if f in ALL_FUNCTION_TAGS]
    reason = (js.get("reason") or "").strip()[:200]
    return funcs, reason


def run_method3_llm_readme_prompt():
    df = load_benchmark_csv(BENCHMARK_CSV)

    pred_ids_list = []
    reasons = []
    readme_lens = []
    for _, row in tqdm(df.iterrows(), total=len(df), ncols=90, desc="M3 llm-readme"):
        repo = row["_full_name"]
        readme = read_readme(repo)
        try:
            funcs, reason = llm_predict_readme(readme)
        except Exception as e:
            funcs = []
            reason = f"ERROR: {type(e).__name__}: {str(e)[:200]}"
        ids = tags_to_ids(funcs)
        pred_ids_list.append("|".join(map(str, ids)))
        reasons.append(reason)
        readme_lens.append(len(readme or ""))

    df["m3_pred_func_ids"] = pred_ids_list
    df["m3_reason"] = reasons
    df["m3_readme_len"] = readme_lens

    metrics = evaluate(df, "m3_pred_func_ids")
    print("[M3] metrics:", metrics)

    out_csv = output_path(OUT_CSV_M3)
    Path(out_csv).parent.mkdir(parents=True, exist_ok=True)
    df_out = df[["_URL", "_full_name", "_gt_func_ids", "m3_pred_func_ids", "m3_reason", "m3_readme_len"]].copy()
    df_out.rename(columns={"_URL": "URL", "_full_name": "full_name"}, inplace=True)
    df_out.to_csv(out_csv, index=False, encoding="utf-8-sig")
    print("[DONE] wrote:", out_csv)


# ====== Embedded: method4_llm_review_hardhits ======
HARDHIT_CSV = r"E:\pycharm\atlas\benchmark\final_repos_functions.csv"
OUT_CSV_M4 = r"E:\pycharm\atlas\benchmark\output\func_eval_method4_llm_review_hardhits.csv"

COMPONENT_TO_FUNCTION_M4 = {
    "openai": "对话/文本生成",
    "gpt-": "对话/文本生成",
    "langchain": "Agent/自动化/工具调用",
    "llama-index": "检索/向量嵌入",
    "sentence-transformers": "检索/向量嵌入",
    "faiss": "检索/向量嵌入",
    "chroma": "检索/向量嵌入",
    "milvus": "检索/向量嵌入",
    "whisper": "语音识别(ASR)/说话人",
    "coqui-tts": "语音合成/语音生成(TTS)",
    "ultralytics": "图像识别/检测",
    "mmdetection": "图像识别/检测",
    "diffusers": "图像生成/编辑",
    "stable-diffusion": "图像生成/编辑",
    "onnxruntime": "推理服务/加速",
    "vllm": "推理服务/加速",
    "llama.cpp": "推理服务/加速",
    "crawl4ai": "网页抓取/清洗",
}
COMP_HINTS_M4 = "; ".join([f"{k}→{v}" for k, v in COMPONENT_TO_FUNCTION_M4.items()])


def parse_scores(s: str) -> Dict[str, int]:
    if not isinstance(s, str) or not s.strip():
        return {}
    try:
        s2 = s.replace("'", '"')
        obj = json.loads(s2)
        out: Dict[str, int] = {}
        for k, v in obj.items():
            if k in ALL_FUNCTION_TAGS:
                out[k] = int(v)
        return out
    except Exception:
        return {}


PROMPT_TMPL_M4 = """你是代码仓库功能标签的分类审核助手。
请根据下方 README 文本，判断该仓库主要涉及哪些“AI 相关功能”。
在给出功能标签时，**只能从这个候选集里选择**（可以多选）：
{candidates}

额外提示（组件→功能对照，仅供参考）：
{comp_hints}

规则：
- 只看 README 中明确体现的功能；能举出证据词更好（库名/接口名/示例命令等）。
- 若功能模糊或无证据，请不要勉强勾选。
- 输出必须是 JSON，字段如下：
{{
  "functions": ["标签1","标签2", ...],
  "reason": "<30-120字中文理由，引用1-3个证据词>"
}}

README（截断前 4000 字）：
```
{readme}
```"""


def llm_functions_from_readme_m4(readme: str):
    if not readme or len(readme.strip()) < 120:
        return [], "README太短或为空"
    prompt = PROMPT_TMPL_M4.format(
        candidates="; ".join(ALL_FUNCTION_TAGS),
        comp_hints=COMP_HINTS_M4,
        readme=readme[:4000],
    )
    client = build_client()
    js = chat_json_openrouter(client, prompt, temperature=0.1, timeout=180)
    funcs = js.get("functions") or []
    if isinstance(funcs, str):
        funcs = [funcs]
    funcs = [f for f in funcs if f in ALL_FUNCTION_TAGS]
    reason = (js.get("reason") or "").strip()[:200]
    return funcs, reason


def decide_changes(original_scores: Dict[str, int], llm_funcs: List[str], hit_threshold: int):
    orig_set = set([k for k, v in original_scores.items() if v > 0])
    llm_set = set(llm_funcs)

    low_hit = set([k for k, v in original_scores.items() if (0 <= v <= hit_threshold) and (k in ALL_FUNCTION_TAGS)])

    added = sorted(list(llm_set - orig_set))
    removed = sorted(list((orig_set - llm_set) & low_hit))

    high_hit = set([k for k, v in original_scores.items() if v > hit_threshold])
    high_missing = sorted(list(high_hit - llm_set))
    if high_missing and len(high_missing) >= max(1, len(high_hit) // 2):
        supported = "False"
    elif added or removed or high_missing:
        supported = "Mixed"
    else:
        supported = "True"

    return supported, added, removed, sorted(list(low_hit))


def corrected_funcs(original_scores: Dict[str, int], added: List[str], removed: List[str]) -> List[str]:
    orig_set = set([k for k, v in original_scores.items() if v > 0])
    final = (orig_set | set(added)) - set(removed)
    return sorted([f for f in final if f in ALL_FUNCTION_TAGS])


def run_method4_llm_review_hardhits(threshold: int = 2):
    th = max(0, int(threshold))
    df = load_benchmark_csv(BENCHMARK_CSV)

    hard = pd.read_csv(HARDHIT_CSV, encoding="utf-8", dtype=str, keep_default_na=False)
    if "full_name" not in hard.columns or "function_scores" not in hard.columns:
        raise ValueError(f"final_repos_functions.csv 必须包含 full_name, function_scores；现有列：{list(hard.columns)}")
    hard_map = {r["full_name"].strip(): r.get("function_scores", "") for _, r in hard.iterrows()}

    pred_ids_list = []
    reasons = []
    cand_sizes = []

    llm_ids_list = []
    supported_list = []
    added_ids_list = []
    removed_ids_list = []
    low_checked_ids_list = []

    for _, row in tqdm(df.iterrows(), total=len(df), ncols=90, desc="M4 strict(06) hardhit-review"):
        repo = row["_full_name"]
        scores = parse_scores(hard_map.get(repo, ""))
        orig_tags = sorted([k for k, v in scores.items() if isinstance(v, int) and v > 0])
        cand_sizes.append(len(orig_tags))

        readme = read_readme(repo)
        llm_funcs, reason = llm_functions_from_readme_m4(readme)

        supported, added, removed, low_checked = decide_changes(scores, llm_funcs, th)
        final_funcs = corrected_funcs(scores, added, removed)

        pred_ids_list.append("|".join(map(str, tags_to_ids(final_funcs))))
        reasons.append(reason)

        llm_ids_list.append("|".join(map(str, tags_to_ids(llm_funcs))))
        supported_list.append(supported)
        added_ids_list.append("|".join(map(str, tags_to_ids(added))))
        removed_ids_list.append("|".join(map(str, tags_to_ids(removed))))
        low_checked_ids_list.append("|".join(map(str, tags_to_ids(low_checked))))

    df["m4_pred_func_ids"] = pred_ids_list
    df["m4_reason"] = reasons
    df["m4_candidate_size"] = cand_sizes

    df["m4_llm_functions"] = llm_ids_list
    df["m4_supported"] = supported_list
    df["m4_added"] = added_ids_list
    df["m4_removed"] = removed_ids_list
    df["m4_low_hit_checked"] = low_checked_ids_list

    metrics = evaluate(df, "m4_pred_func_ids")
    print(f"[M4 strict(06)] metrics (threshold={th}):", metrics)

    out_csv = output_path(OUT_CSV_M4)
    Path(out_csv).parent.mkdir(parents=True, exist_ok=True)
    df_out = df[
        [
            "_URL",
            "_full_name",
            "_gt_func_ids",
            "m4_pred_func_ids",
            "m4_candidate_size",
            "m4_reason",
            "m4_llm_functions",
            "m4_supported",
            "m4_added",
            "m4_removed",
            "m4_low_hit_checked",
        ]
    ].copy()
    df_out.rename(columns={"_URL": "URL", "_full_name": "full_name"}, inplace=True)
    df_out.to_csv(out_csv, index=False, encoding="utf-8-sig")
    print("[DONE] wrote:", out_csv)


# ====== run_all ======
def run_all(threshold: int = 2):
    run_method1_regex()
    run_method2_llm_url()
    run_method3_llm_readme_prompt()
    run_method4_llm_review_hardhits(threshold=threshold)
    print("\n[DONE] 全部完成。请到 benchmark/output 查看 CSV 结果。")


def run_selected(run: str, threshold: int = 2) -> None:
    if run == "all":
        run_all(threshold=threshold)
    elif run == "m1":
        run_method1_regex()
    elif run == "m2":
        run_method2_llm_url()
    elif run == "m3":
        run_method3_llm_readme_prompt()
    elif run == "m4":
        run_method4_llm_review_hardhits(threshold=threshold)
    else:
        raise ValueError(f"unknown run: {run}")


def print_llm_preview(run: str) -> None:
    env_preview = get_llm_env().copy() if run in ("all", "m2", "m3", "m4") else {"provider": BENCHMARK_LLM_PROVIDER}
    if env_preview.get("api_key"):
        env_preview["api_key"] = env_preview["api_key"][:6] + "***" + env_preview["api_key"][-4:]
    print("[INFO] benchmark LLM:", env_preview)


def run_deepseek_ablation(run: str, threshold: int = 2) -> None:
    combos = [
        ("deepseek-v4-flash", "disabled"),
        ("deepseek-v4-flash", "enabled"),
        ("deepseek-v4-pro", "disabled"),
        ("deepseek-v4-pro", "enabled"),
    ]
    set_benchmark_llm_provider("deepseek")
    for model, thinking in combos:
        set_deepseek_options(model=model, thinking=thinking)
        print(f"\n[ABLATION] model={model} thinking={thinking} run={run}")
        print_llm_preview(run)
        run_selected(run, threshold=threshold)


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("--threshold", type=int, default=2, help="M4: <=threshold 的功能视为低命中")
    ap.add_argument(
        "--run",
        type=str,
        default="all",
        choices=["all", "m1", "m2", "m3", "m4"],
        help="选择运行哪一种方法",
    )
    ap.add_argument(
        "--llm-provider",
        type=str,
        default=os.getenv("BENCHMARK_LLM_PROVIDER", "openrouter"),
        choices=["openrouter", "deepseek"],
        help="M2/M3/M4 使用的 LLM；deepseek 会读取 DEEPSEEK_API_KEY，模型/思考模式可由参数指定",
    )
    ap.add_argument(
        "--deepseek-model",
        type=str,
        default=os.getenv("DEEPSEEK_MODEL", "deepseek-v4-pro"),
        choices=["deepseek-v4-flash", "deepseek-v4-pro"],
        help="DeepSeek 模型，仅 --llm-provider deepseek 时生效",
    )
    ap.add_argument(
        "--deepseek-thinking",
        type=str,
        default=os.getenv("DEEPSEEK_THINKING", "enabled"),
        choices=["enabled", "disabled"],
        help="DeepSeek thinking 开关，仅 --llm-provider deepseek 时生效",
    )
    ap.add_argument(
        "--deepseek-reasoning-effort",
        type=str,
        default=os.getenv("DEEPSEEK_REASONING_EFFORT", ""),
        choices=["", "low", "medium", "high", "max", "xhigh"],
        help="DeepSeek reasoning_effort，可留空",
    )
    ap.add_argument(
        "--deepseek-ablation",
        action="store_true",
        help="自动跑四组：flash/pro × thinking disabled/enabled；不需要改环境变量",
    )
    args = ap.parse_args()
    if args.deepseek_ablation:
        run_deepseek_ablation(args.run, threshold=args.threshold)
    else:
        set_benchmark_llm_provider(args.llm_provider)
        set_deepseek_options(
            model=args.deepseek_model,
            thinking=args.deepseek_thinking,
            reasoning_effort=args.deepseek_reasoning_effort,
        )
        print_llm_preview(args.run)
        run_selected(args.run, threshold=args.threshold)
