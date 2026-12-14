# -*- coding: utf-8 -*-
from __future__ import annotations
"""
loadmode.py (updated)

把评估指标扩展为两种“吻合度 match_score”口径并输出：
- match_acc_macro  : per-repo 平均 (macro) = mean_i |GT∩Pred|/|GT|
- match_acc_pooled : 汇总后计算 (pooled)   = sum_i |GT∩Pred| / sum_i |GT|  (等价 micro_recall)

保留 exact_match_acc 作为参考。
"""

import os
import re
import json
import argparse
from pathlib import Path
from typing import Any, Dict, List, Tuple, Set

import pandas as pd
from tqdm import tqdm


# -------------------- 路径（按你的约定） --------------------
BENCHMARK_CSV = r"E:\pycharm\atlas\benchmark\benchmark.csv"
OUT_DIR       = Path(r"E:\pycharm\atlas\benchmark\output")

LEGACY_ROOT = Path(r"E:\pycharm\atlas\legacy")
README_DIR  = LEGACY_ROOT / "readme_cache"
FILE_DIR    = LEGACY_ROOT / "file_cache"
CODE_DIR    = LEGACY_ROOT / "code_cache"

# 分隔符：统一使用 |
SEP = "|"

LLM_PROVIDER = "openrouter"
DEEPSEEK_MODEL = ""
DEEPSEEK_THINKING = ""
OUT_SUFFIX = ""


def set_llm_options(provider: str, deepseek_model: str = "", deepseek_thinking: str = "", out_suffix: str = "") -> None:
    global LLM_PROVIDER, DEEPSEEK_MODEL, DEEPSEEK_THINKING, OUT_SUFFIX
    LLM_PROVIDER = (provider or "openrouter").strip().lower()
    DEEPSEEK_MODEL = (deepseek_model or "").strip()
    DEEPSEEK_THINKING = (deepseek_thinking or "").strip().lower()
    OUT_SUFFIX = (out_suffix or "").strip()


def provider_suffix() -> str:
    if OUT_SUFFIX:
        return OUT_SUFFIX if OUT_SUFFIX.startswith("_") else f"_{OUT_SUFFIX}"
    if LLM_PROVIDER == "deepseek":
        model = (DEEPSEEK_MODEL or os.getenv("DEEPSEEK_MODEL") or "deepseek-v4-pro").replace("-", "_")
        thinking = (DEEPSEEK_THINKING or os.getenv("DEEPSEEK_THINKING") or "enabled").replace("-", "_")
        return f"_{model}_thinking_{thinking}"
    return ""


def output_path(path: Path) -> Path:
    suffix = provider_suffix()
    if not suffix:
        return path
    return path.with_name(f"{path.stem}{suffix}{path.suffix}")


# -------------------- 标签定义 --------------------
LM_ID_MAP = {
    1: "bundled",
    2: "local_runtime",
    3: "cloud_api",
    4: "user_configurable",
}
LM_TAGS = list(LM_ID_MAP.values())
TAG_TO_ID = {v: k for k, v in LM_ID_MAP.items()}


# -------------------- 通用：从 URL 解析 full_name --------------------
def parse_full_name_from_url(url: str) -> str:
    m = re.search(r"github\.com/([^/\s]+)/([^/\s#?]+)", str(url))
    if not m:
        return ""
    owner, repo = m.group(1).strip(), m.group(2).strip().replace(".git", "")
    return f"{owner}/{repo}"

def repo_key(full_name: str) -> str:
    return str(full_name).strip().replace("/", "___")


# -------------------- 读取 benchmark.csv（对齐格式） --------------------
def parse_ids(cell: Any, lo: int, hi: int) -> List[int]:
    """兼容 '1|2|3' / '1/2/3' / '1,2,3' / '1 2 3' / 混合分隔符"""
    s = str(cell or "").strip()
    s = re.sub(r"[\/\|\s,;]+", " ", s)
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

def load_benchmark_csv(path: str) -> pd.DataFrame:
    df = pd.read_csv(path, encoding="utf-8-sig", dtype=str, keep_default_na=False)
    load_col = "加载方式" if "加载方式" in df.columns else (df.columns[3] if len(df.columns) >= 4 else "")
    if "URL" not in df.columns or not load_col:
        raise ValueError(f"benchmark.csv 必须包含列 URL, 加载方式；现有列：{list(df.columns)}")
    df = df[df[load_col].astype(str).str.strip().ne("")].copy()
    df["_URL"] = df["URL"].astype(str)
    df["_full_name"] = df["_URL"].apply(parse_full_name_from_url)
    df["_gt_lm_ids"] = df[load_col].apply(lambda x: parse_ids(x, 1, 4))
    if load_col != "加载方式":
        df["加载方式"] = df[load_col]
    return df


# -------------------- 本地文件读取（readme/file/code） --------------------
TEXT_EXTS = {
    ".py", ".js", ".ts", ".jsx", ".tsx", ".go", ".java", ".cs", ".cpp", ".c", ".h",
    ".toml", ".yaml", ".yml", ".json", ".ini", ".cfg", ".md", ".rst", ".txt", ".sh", ".ps1",
}

DEP_FILENAMES = [
    "requirements.txt", "environment.yml", "pyproject.toml", "poetry.lock",
    "package.json", "pnpm-lock.yaml", "yarn.lock", "Dockerfile", "docker-compose.yml",
    "compose.yml", "setup.py", "setup.cfg", "Pipfile", "Pipfile.lock",
]

API_KEY_PLACEHOLDER_PATTERNS = [
    r"sk-[xX]{4,}",
    r"<API_KEY>",
    r"\{API_KEY\}",
    r"YOUR[_-]?API[_-]?KEY",
    r"DUMMY[_-]?KEY",
    r"AKIA[0-9A-Z]{16}",
    r"AIza[0-9A-Za-z\-_]{20,}",
    r"AZURE_OPENAI_ENDPOINT",
]

def _strip_py(src: str) -> str:
    src = re.sub(r"(?m)^[ \t]*#.*?$", "", src)
    src = re.sub(r"(?s)('''.*?'''|\"\"\".*?\"\"\")", "", src)
    return src

def _strip_c_like(src: str) -> str:
    src = re.sub(r"(?s)/\*.*?\*/", "", src)
    src = re.sub(r"(?m)//.*?$", "", src)
    return src

def _strip_md(src: str) -> str:
    return re.sub(r"```.*?```", "", src, flags=re.S)

def strip_comments_guess(path: Path, text: str) -> str:
    p = path.as_posix().lower()
    s = text
    if p.endswith(".py"):
        s = _strip_py(s)
    elif p.endswith((".js", ".ts", ".jsx", ".tsx", ".c", ".cpp", ".h", ".java", ".cs", ".go")):
        s = _strip_c_like(s)
    elif p.endswith((".md", ".rst")):
        s = _strip_md(s)
    for pat in API_KEY_PLACEHOLDER_PATTERNS:
        s = re.sub(pat, "[PLACEHOLDER]", s, flags=re.I)
    return s

def safe_read_text(p: Path, max_bytes: int = 400_000) -> str:
    try:
        return p.read_bytes()[:max_bytes].decode("utf-8", "ignore")
    except Exception:
        try:
            return p.read_text(encoding="utf-8", errors="ignore")[:max_bytes]
        except Exception:
            return ""

def read_readme_local(full_name: str) -> str:
    p = README_DIR / f"{repo_key(full_name)}.md"
    return safe_read_text(p) if p.exists() else ""

def list_dep_files(full_name: str) -> List[Path]:
    d = FILE_DIR / repo_key(full_name)
    if not d.exists() or not d.is_dir():
        return []
    found: List[Path] = []
    for nm in DEP_FILENAMES:
        p = d / nm
        if p.exists() and p.is_file():
            found.append(p)
    if not found:
        lower_set = {x.lower() for x in DEP_FILENAMES}
        for p in d.rglob("*"):
            if p.is_file() and p.name.lower() in lower_set:
                found.append(p)
    uniq, seen = [], set()
    for p in found:
        k = p.as_posix()
        if k not in seen:
            seen.add(k)
            uniq.append(p)
    return uniq[:6]

def pick_code_files_by_keywords(full_name: str, keywords: List[str], max_files: int = 6) -> List[Path]:
    base = CODE_DIR / repo_key(full_name)
    if not base.exists() or not base.is_dir():
        return []
    hits: List[tuple[int, Path]] = []
    candidates: List[Path] = []
    for p in base.rglob("*"):
        if not p.is_file():
            continue
        if p.suffix.lower() not in TEXT_EXTS:
            continue
        sp = p.as_posix().lower()
        if "/node_modules/" in sp or "/.git/" in sp or "/dist/" in sp or "/build/" in sp:
            continue
        candidates.append(p)
        if len(candidates) >= 800:
            break

    kw_re = re.compile("|".join([re.escape(k) for k in keywords if k]), flags=re.I) if keywords else None
    for p in candidates:
        txt = safe_read_text(p, max_bytes=120_000)
        if not txt:
            continue
        if kw_re and kw_re.search(txt):
            cnt = len(kw_re.findall(txt))
            hits.append((min(cnt, 9999), p))
    hits.sort(key=lambda x: (-x[0], len(x[1].as_posix())))
    return [p for _, p in hits[:max_files]]


# -------------------- 方法1：本地规则判定 --------------------
KW_CLOUD = [
    "openai", "anthropic", "claude", "gemini", "google.generativeai", "bedrock",
    "azure openai", "api.openai.com", "openrouter.ai", "together.ai", "replicate.com",
    "groq", "mistral", "cohere", "perplexity", "deepseek",
    "api", "api key", "token", "endpoint", "client",
]
KW_LOCAL = [
    "llama.cpp", "gguf", "ggml", "vllm", "tgi", "text-generation-inference",
    "onnxruntime", "tensorrt", "tensorRT-LLM", "ctransformers", "torch.load",
    "safetensors", "from_pretrained(", "local_files_only", "quantization",
    "model", "models", "inference", "checkpoint", "weights", "transformers",
    "torch", "cuda", "cpu", "gpu",
]
KW_BUNDLED = [
    "weights included", "ships with weights", "included weights", "bundled model", "included model",
    "bundled", "included", "packaged", "checkpoint", "weights", "model file",
]
KW_UCFG = [
    "provider", "providers", "backend", "backends", "router", "registry",
    "LLM_PROVIDER", "MODEL_PROVIDER", "--provider", "--backend", "--model-provider",
    "OPENAI_BASE", "OPENAI_API_BASE", "AZURE_OPENAI_ENDPOINT",
    "config", "configure", "configuration", "settings", "options", "env", ".env",
    "yaml", "yml", "toml",
]
BUNDLED_EXTS = {".pt", ".pth", ".onnx", ".bin", ".safetensors", ".gguf", ".tflite", ".engine"}

def has_keyword(text: str, keywords: List[str]) -> bool:
    return any(re.search(re.escape(k), text, flags=re.I) for k in keywords if k)

def detect_loadmodes_local(full_name: str) -> Tuple[List[str], str]:
    readme = read_readme_local(full_name)
    deps = list_dep_files(full_name)

    parts: List[str] = []
    if readme:
        parts.append(readme[:20000])
    for p in deps:
        parts.append(safe_read_text(p, max_bytes=120_000))
    text = "\n\n".join(parts)
    text_clean = text

    labels: Set[str] = set()
    reasons: List[str] = []

    if has_keyword(text_clean, KW_CLOUD):
        labels.add("cloud_api"); reasons.append("cloud:keyword")

    if has_keyword(text_clean, KW_LOCAL):
        labels.add("local_runtime"); reasons.append("local:keyword")

    if has_keyword(text_clean, KW_UCFG):
        labels.add("user_configurable"); reasons.append("ucfg:keyword")

    bundled = False
    d = FILE_DIR / repo_key(full_name)
    if d.exists() and d.is_dir():
        for p in d.rglob("*"):
            if p.is_file() and p.suffix.lower() in BUNDLED_EXTS:
                bundled = True
                break
    if bundled or has_keyword(text_clean, KW_BUNDLED):
        labels.add("bundled"); reasons.append("bundled:keyword/file")

    return sorted(list(labels)), (";".join(reasons) if reasons else "no_strong_evidence")


# -------------------- OpenRouter LLM（M2/M3用） --------------------
def _get_openrouter_env() -> Dict[str, str]:
    api_key = (os.getenv("OPENROUTER_API_KEY") or "").strip()
    model = (os.getenv("OPENROUTER_MODEL") or "").strip()
    if not api_key:
        raise RuntimeError("缺少环境变量 OPENROUTER_API_KEY（sk-or-v1-xxxxxx）")
    if not model:
        raise RuntimeError("缺少环境变量 OPENROUTER_MODEL（例如 openai/gpt-5.2）")
    return {
        "api_key": api_key,
        "model": model,
        "base_url": "https://openrouter.ai/api/v1",
        "http_referer": (os.getenv("OPENROUTER_HTTP_REFERER") or "http://localhost").strip(),
        "x_title": (os.getenv("OPENROUTER_X_TITLE") or "atlas-benchmark").strip(),
    }

def llm_chat_json(prompt: str, system: str = "严格按要求，仅输出 JSON。", temperature: float = 0.1, timeout: int = 180) -> Dict[str, Any]:
    from openai import OpenAI
    env = _get_openrouter_env()
    client = OpenAI(base_url=env["base_url"], api_key=env["api_key"])
    resp = client.chat.completions.create(
        model=env["model"],
        messages=[{"role": "system", "content": system}, {"role": "user", "content": prompt}],
        temperature=float(temperature),
        timeout=timeout,
        extra_headers={"HTTP-Referer": env["http_referer"], "X-Title": env["x_title"]},
    )
    content = resp.choices[0].message.content or ""
    try:
        return json.loads(content)
    except Exception:
        l = content.find("{"); r = content.rfind("}")
        if l != -1 and r != -1 and r > l:
            return json.loads(content[l:r+1])
        raise


# -------------------- 方法2：LLM 只看 URL --------------------
# DeepSeek/OpenRouter-aware overrides. Kept here so they replace the legacy OpenRouter-only helpers above.
def _get_openrouter_env() -> Dict[str, str]:
    if LLM_PROVIDER == "deepseek":
        api_key = (os.getenv("DEEPSEEK_API_KEY") or "").strip()
        if not api_key:
            raise RuntimeError("缺少环境变量 DEEPSEEK_API_KEY")
        return {
            "provider": "deepseek",
            "api_key": api_key,
            "model": (DEEPSEEK_MODEL or os.getenv("DEEPSEEK_MODEL") or "deepseek-v4-pro").strip(),
            "base_url": (os.getenv("DEEPSEEK_BASE") or "https://api.deepseek.com").strip().rstrip("/"),
            "thinking": (DEEPSEEK_THINKING or os.getenv("DEEPSEEK_THINKING") or "enabled").strip().lower(),
            "http_referer": "",
            "x_title": "",
        }
    api_key = (os.getenv("OPENROUTER_API_KEY") or "").strip()
    model = (os.getenv("OPENROUTER_MODEL") or "").strip()
    if not api_key:
        raise RuntimeError("缺少环境变量 OPENROUTER_API_KEY（sk-or-v1-xxxxxx）")
    if not model:
        raise RuntimeError("缺少环境变量 OPENROUTER_MODEL（例如 openai/gpt-5.2）")
    return {
        "provider": "openrouter",
        "api_key": api_key,
        "model": model,
        "base_url": "https://openrouter.ai/api/v1",
        "http_referer": (os.getenv("OPENROUTER_HTTP_REFERER") or "http://localhost").strip(),
        "x_title": (os.getenv("OPENROUTER_X_TITLE") or "atlas-benchmark").strip(),
    }


def llm_chat_json(prompt: str, system: str = "严格按要求，仅输出 JSON。", temperature: float = 0.1, timeout: int = 180) -> Dict[str, Any]:
    from openai import OpenAI
    env = _get_openrouter_env()
    client = OpenAI(base_url=env["base_url"], api_key=env["api_key"])
    kwargs: Dict[str, Any] = {}
    if env["provider"] == "openrouter":
        kwargs["extra_headers"] = {"HTTP-Referer": env["http_referer"], "X-Title": env["x_title"]}
    elif env["provider"] == "deepseek" and env.get("thinking") in ("enabled", "disabled"):
        kwargs["extra_body"] = {"thinking": {"type": env["thinking"]}}
    resp = client.chat.completions.create(
        model=env["model"],
        messages=[{"role": "system", "content": system}, {"role": "user", "content": prompt}],
        temperature=float(temperature),
        timeout=timeout,
        **kwargs,
    )
    content = resp.choices[0].message.content or ""
    try:
        return json.loads(content)
    except Exception:
        l = content.find("{"); r = content.rfind("}")
        if l != -1 and r != -1 and r > l:
            return json.loads(content[l:r+1])
        raise


PROMPT_URL = """你是严格的软件仓库分析助手。请仅根据仓库 URL 判断该仓库使用的“模型加载方式”（可多选）。
我们定义四类加载方式：
1) cloud_api：调用云端模型 API（OpenAI/Anthropic/Gemini/Bedrock/Azure AI/Replicate/Together/OpenRouter/...）
2) local_runtime：本地推理（vLLM、llama.cpp、TensorRT-LLM、onnxruntime、torch.load 本地权重等）
3) bundled：模型/权重随包内置（仓库内置权重或资源，不需要外部下载/配置）
4) user_configurable：提供可配置后端/供应商/加载方式选择接口（与“默认云 API”区分）
   - 若仅提供接口但默认未接入具体云 API，请设置 user_configurable_not_default=true

注意：
- 不确定时可以返回空 labels，并解释原因。
- 输出必须是严格 JSON，不要任何额外文字。

请输出 JSON（注意：下面示例是格式说明，不要照抄固定数值）：
{
  "labels": ["cloud_api","local_runtime"],
  "confidences": {"cloud_api": 0.8, "local_runtime": 0.2, "bundled": 0.0, "user_configurable": 0.6},
  "user_configurable_not_default": false,
  "evidence": [{"where":"url", "file":"", "snippet":"", "why":"理由简述"}],
  "notes":"不确定性说明"
}

URL：__URL__
"""

def llm_from_url(url: str) -> Tuple[List[str], str]:
    js = llm_chat_json(PROMPT_URL.replace("__URL__", url), temperature=0.1, timeout=180)
    labels = js.get("labels", [])
    if isinstance(labels, str):
        labels = [labels]
    labels = [x for x in labels if x in LM_TAGS]
    notes = (js.get("notes") or "").strip()[:160]
    return labels, (notes or "ok")


# -------------------- 方法3：LLM + 本地证据融合 --------------------
def build_evidence_bundle(full_name: str, max_dep_files: int = 4, max_code_files: int = 4, max_chars_per_file: int = 1200) -> Tuple[List[Tuple[str, str]], List[str]]:
    snippets: List[Tuple[str, str]] = []
    resolved: List[str] = []

    rp = README_DIR / f"{repo_key(full_name)}.md"
    if rp.exists():
        txt = safe_read_text(rp)
        cleaned = strip_comments_guess(rp, txt)
        snippets.append((str(rp), cleaned[:max_chars_per_file]))
        resolved.append(str(rp))

    deps = list_dep_files(full_name)[:max_dep_files]
    for p in deps:
        txt = safe_read_text(p, max_bytes=120_000)
        cleaned = strip_comments_guess(p, txt)
        snippets.append((str(p), cleaned[:max_chars_per_file]))
        resolved.append(str(p))

    code_kws = KW_CLOUD + KW_LOCAL + KW_UCFG + KW_BUNDLED
    code_files = pick_code_files_by_keywords(full_name, code_kws, max_files=max_code_files)
    for p in code_files:
        txt = safe_read_text(p, max_bytes=120_000)
        cleaned = strip_comments_guess(p, txt)
        snippets.append((str(p), cleaned[:max_chars_per_file]))
        resolved.append(str(p))

    return snippets, resolved

PROMPT_EVIDENCE = """你是一名严格的代码审查员，任务是在以下本地证据（README/依赖/代码片段）基础上，判断该仓库“模型加载方式”（可多选）。
四类定义：
1) cloud_api：调用云端模型 API（OpenAI/Anthropic/Gemini/Bedrock/Azure AI/Replicate/Together/OpenRouter/...）
2) local_runtime：本地推理（vLLM、llama.cpp、TensorRT-LLM、onnxruntime、torch.load 本地权重、离线 onnx/tflite 等）
3) bundled：模型/权重随包内置（仓库内置权重或资源，不需要外部下载/配置）
4) user_configurable：提供可配置后端/供应商/加载方式选择接口（与“默认云 API”区分）
   - 如果仅提供接口但默认未接入具体云 API，请设置 user_configurable_not_default=true

重要：
- 示例/占位符 key（如 sk-xxxx / YOUR_API_KEY）不视为有效证据。
- 不确定可以返回空 labels，并说明原因。
- 输出必须是严格 JSON（不要额外文字）。

仓库：__REPO__

请输出 JSON：
{
  "labels": ["cloud_api","local_runtime"],
  "confidences": {"cloud_api": 0.82, "local_runtime": 0.35, "bundled": 0.0, "user_configurable": 0.6},
  "user_configurable_not_default": true,
  "evidence": [
    {"where": "code|config|readme", "file": "路径", "snippet": "简短片段", "why": "你的理由"}
  ],
  "notes": "边界情况或不确定性"
}

以下是证据片段（已做注释剔除与占位符清洗；每段最多 __MAXCHARS__ 字符）：
__BLOCKS__
"""

def llm_from_local_evidence(full_name: str) -> Tuple[List[str], str, str]:
    snippets, resolved = build_evidence_bundle(full_name)
    if not snippets:
        return [], "no_local_evidence", ""

    blocks = []
    for p, txt in snippets:
        blocks.append(f"### {p}\n```\n{txt}\n```")

    prompt = (
        PROMPT_EVIDENCE
        .replace("__REPO__", str(full_name))
        .replace("__MAXCHARS__", str(1200))
        .replace("__BLOCKS__", "\n\n".join(blocks))
    )

    js = llm_chat_json(prompt, temperature=0.1, timeout=240)
    if not isinstance(js, dict):
        return [], "llm_return_not_dict", f"resolved={';'.join(resolved[:10])}"

    labels = js.get("labels", [])
    if isinstance(labels, str):
        labels = [labels]
    if not isinstance(labels, list):
        labels = []
    labels = [x for x in labels if isinstance(x, str) and x in LM_TAGS]

    notes = (js.get("notes") or "").strip()[:200] or "ok"
    ucfg_nd = js.get("user_configurable_not_default", "")
    meta = f"ucfg_not_default={ucfg_nd}; resolved={';'.join(resolved[:10])}"
    return labels, notes, meta


# -------------------- 评估指标（多标签） --------------------
def ids_to_tags(ids: List[int]) -> List[str]:
    return [LM_ID_MAP[i] for i in ids if i in LM_ID_MAP]

def tags_to_ids(tags: List[str]) -> List[int]:
    return sorted({TAG_TO_ID[t] for t in tags if t in TAG_TO_ID})

def match_score(gt: Set[int], pred: Set[int]) -> float:
    """|GT∩Pred|/|GT|；GT空则：Pred空=1，否则0"""
    if not gt:
        return 1.0 if not pred else 0.0
    return len(gt & pred) / max(1, len(gt))

def pooled_match_acc(sum_inter: int, sum_gt: int, sum_pred: int) -> float:
    """sum |GT∩Pred| / sum |GT|；若全体GT空：Pred全空=1，否则0"""
    if sum_gt == 0:
        return 1.0 if sum_pred == 0 else 0.0
    return sum_inter / max(1, sum_gt)

def evaluate_multilabel(df: pd.DataFrame, pred_col: str, gt_col: str = "_gt_lm_ids") -> Dict[str, Any]:
    n = len(df)
    exact = 0
    micro_tp = micro_fp = micro_fn = 0
    per = {t: {"tp": 0, "fp": 0, "fn": 0} for t in LM_TAGS}

    match_sum = 0.0
    sum_gt = sum_pred = sum_inter = 0

    for _, row in df.iterrows():
        gt = set(row.get(gt_col) or [])
        pred = set(parse_ids(row.get(pred_col, ""), 1, 4))

        if gt == pred:
            exact += 1

        tp = gt & pred
        fp = pred - gt
        fn = gt - pred

        micro_tp += len(tp)
        micro_fp += len(fp)
        micro_fn += len(fn)

        inter = len(tp)
        sum_gt += len(gt)
        sum_pred += len(pred)
        sum_inter += inter
        match_sum += match_score(gt, pred)

        gt_tags = set(ids_to_tags(list(gt)))
        pred_tags = set(ids_to_tags(list(pred)))
        for t in LM_TAGS:
            if t in gt_tags and t in pred_tags:
                per[t]["tp"] += 1
            elif t in pred_tags and t not in gt_tags:
                per[t]["fp"] += 1
            elif t in gt_tags and t not in pred_tags:
                per[t]["fn"] += 1

    micro_p = micro_tp / max(1, micro_tp + micro_fp)
    micro_r = micro_tp / max(1, micro_tp + micro_fn)
    micro_f1 = 0.0 if (micro_p + micro_r) == 0 else 2 * micro_p * micro_r / (micro_p + micro_r)

    f1s, per_metrics = [], {}
    for t in LM_TAGS:
        tp, fp, fn = per[t]["tp"], per[t]["fp"], per[t]["fn"]
        p = tp / max(1, tp + fp)
        r = tp / max(1, tp + fn)
        f1 = 0.0 if (p + r) == 0 else 2 * p * r / (p + r)
        per_metrics[t] = {"precision": p, "recall": r, "f1": f1, "tp": tp, "fp": fp, "fn": fn}
        f1s.append(f1)
    macro_f1 = sum(f1s) / max(1, len(f1s))

    match_macro = match_sum / max(1, n)
    match_pooled = pooled_match_acc(sum_inter=sum_inter, sum_gt=sum_gt, sum_pred=sum_pred)

    return {
        "n": int(n),
        # 两种“吻合度”口径（新增）
        "match_acc_macro": match_macro,
        "match_acc_pooled": match_pooled,
        # 参考项
        "exact_match_acc": exact / max(1, n),
        "micro_precision": micro_p,
        "micro_recall": micro_r,   # pooled 口径的 recall
        "micro_f1": micro_f1,
        "macro_f1": macro_f1,
        "sum_gt": int(sum_gt),
        "sum_pred": int(sum_pred),
        "sum_inter": int(sum_inter),
        "per_label": per_metrics,
    }


# -------------------- 主流程 --------------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--method", type=int, default=0, help="0=全跑；1=本地规则；2=LLM URL；3=LLM 本地证据")
    ap.add_argument("--llm-provider", default=os.getenv("BENCHMARK_LLM_PROVIDER", "openrouter"), choices=["openrouter", "deepseek"])
    ap.add_argument("--deepseek-model", default=os.getenv("DEEPSEEK_MODEL", "deepseek-v4-pro"), choices=["deepseek-v4-flash", "deepseek-v4-pro"])
    ap.add_argument("--deepseek-thinking", default=os.getenv("DEEPSEEK_THINKING", "enabled"), choices=["enabled", "disabled"])
    ap.add_argument("--out-suffix", default="", help="输出文件后缀，避免不同模型/参数互相覆盖")
    args = ap.parse_args()
    set_llm_options(args.llm_provider, args.deepseek_model, args.deepseek_thinking, args.out_suffix)
    print("[INFO] benchmark LLM:", {k: v for k, v in _get_openrouter_env().items() if k != "api_key"})

    df = load_benchmark_csv(BENCHMARK_CSV)
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    if args.method in (0, 1):
        preds, reasons = [], []
        for _, row in tqdm(df.iterrows(), total=len(df), ncols=90, desc="M1 local-rules"):
            repo = row["_full_name"]
            labels, reason = detect_loadmodes_local(repo)
            preds.append(SEP.join(map(str, tags_to_ids(labels))))
            reasons.append(reason)
        df1 = df.copy()
        df1["m1_pred_loadmode_ids"] = preds
        df1["m1_reason"] = reasons
        m1 = evaluate_multilabel(df1, "m1_pred_loadmode_ids")
        print("[M1] metrics:", {k: v for k, v in m1.items() if k != "per_label"})
        out1 = OUT_DIR / "loadmode_eval_method1_local_rules.csv"
        df1_out = df1[["URL", "_full_name", "加载方式", "m1_pred_loadmode_ids", "m1_reason"]].copy()
        df1_out.rename(columns={"_full_name": "full_name"}, inplace=True)
        df1_out.to_csv(out1, index=False, encoding="utf-8-sig")
        print("[DONE] wrote:", str(out1))

    if args.method in (0, 2):
        _ = _get_openrouter_env()
        preds, notes = [], []
        for _, row in tqdm(df.iterrows(), total=len(df), ncols=90, desc="M2 llm-url"):
            url = row["_URL"]
            try:
                labels, note = llm_from_url(url)
            except Exception as e:
                labels = []
                note = f"ERROR: {type(e).__name__}: {str(e)[:200]}"
            preds.append(SEP.join(map(str, tags_to_ids(labels))))
            notes.append(note)
        df2 = df.copy()
        df2["m2_pred_loadmode_ids"] = preds
        df2["m2_reason"] = notes
        m2 = evaluate_multilabel(df2, "m2_pred_loadmode_ids")
        print("[M2] metrics:", {k: v for k, v in m2.items() if k != "per_label"})
        out2 = output_path(OUT_DIR / "loadmode_eval_method2_llm_url.csv")
        df2_out = df2[["URL", "_full_name", "加载方式", "m2_pred_loadmode_ids", "m2_reason"]].copy()
        df2_out.rename(columns={"_full_name": "full_name"}, inplace=True)
        df2_out.to_csv(out2, index=False, encoding="utf-8-sig")
        print("[DONE] wrote:", str(out2))

    if args.method in (0, 3):
        _ = _get_openrouter_env()
        preds, notes, metas = [], [], []
        for _, row in tqdm(df.iterrows(), total=len(df), ncols=90, desc="M3 llm-evidence"):
            repo = row["_full_name"]
            try:
                labels, note, meta = llm_from_local_evidence(repo)
            except Exception as e:
                labels = []
                note = f"ERROR: {type(e).__name__}: {str(e)[:200]}"
                meta = "error"
            preds.append(SEP.join(map(str, tags_to_ids(labels))))
            notes.append(note)
            metas.append(meta)
        df3 = df.copy()
        df3["m3_pred_loadmode_ids"] = preds
        df3["m3_reason"] = notes
        df3["m3_meta"] = metas
        m3 = evaluate_multilabel(df3, "m3_pred_loadmode_ids")
        print("[M3] metrics:", {k: v for k, v in m3.items() if k != "per_label"})
        out3 = output_path(OUT_DIR / "loadmode_eval_method3_llm_local_evidence.csv")
        df3_out = df3[["URL", "_full_name", "加载方式", "m3_pred_loadmode_ids", "m3_reason", "m3_meta"]].copy()
        df3_out.rename(columns={"_full_name": "full_name"}, inplace=True)
        df3_out.to_csv(out3, index=False, encoding="utf-8-sig")
        print("[DONE] wrote:", str(out3))

if __name__ == "__main__":
    main()
