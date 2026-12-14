# -*- coding: utf-8 -*-
"""
api.py (updated)

把“acc=完全一致才1否则0”的单一口径，扩展为两种“吻合度 match_score”口径并输出：
- match_acc_macro  : per-repo 平均 (macro) = mean_i |GT∩Pred|/|GT|
- match_acc_pooled : 汇总后计算 (pooled)   = sum_i |GT∩Pred| / sum_i |GT|  (等价 micro_recall)

保留 exact_match_acc 作为参考。
"""

from __future__ import annotations
import os
import re
import json
import argparse
from pathlib import Path
from typing import Dict, List, Tuple, Set, Any, Optional

import pandas as pd
from tqdm import tqdm


# ===================== Paths =====================
BENCHMARK_CSV = r"E:\pycharm\atlas\benchmark\benchmark.csv"
OUT_DIR       = Path(r"E:\pycharm\atlas\benchmark\output")
OUT_DIR.mkdir(parents=True, exist_ok=True)

README_DIR    = Path(r"E:\pycharm\atlas\legacy\readme_cache")
FILE_CACHE    = Path(r"E:\pycharm\atlas\legacy\file_cache")
CODE_CACHE    = Path(r"E:\pycharm\atlas\legacy\code_cache")

OUT_M1 = OUT_DIR / "api_eval_method1_local_regex.csv"
OUT_M2 = OUT_DIR / "api_eval_method2_llm_url.csv"
OUT_M3 = OUT_DIR / "api_eval_method3_llm_local_evidence.csv"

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


def get_llm_env() -> Dict[str, str]:
    if LLM_PROVIDER == "deepseek":
        api_key = os.getenv("DEEPSEEK_API_KEY", "").strip()
        if not api_key:
            raise RuntimeError("请设置环境变量 DEEPSEEK_API_KEY")
        return {
            "provider": "deepseek",
            "api_key": api_key,
            "base_url": os.getenv("DEEPSEEK_BASE", "https://api.deepseek.com").strip().rstrip("/"),
            "model": (DEEPSEEK_MODEL or os.getenv("DEEPSEEK_MODEL") or "deepseek-v4-pro").strip(),
            "thinking": (DEEPSEEK_THINKING or os.getenv("DEEPSEEK_THINKING") or "enabled").strip().lower(),
        }
    return {
        "provider": "openrouter",
        "api_key": os.getenv("OPENROUTER_API_KEY", "").strip(),
        "base_url": os.getenv("OPENROUTER_BASE", "https://openrouter.ai/api/v1").strip().rstrip("/"),
        "model": os.getenv("OPENROUTER_MODEL", "openai/gpt-5.2:online").strip(),
    }


# ===================== Label Space =====================
API_ID_MAP = {
    1: "openai",
    2: "anthropic",
    3: "google_gemini",
    4: "amazon_bedrock",
    5: "mistral",
    6: "cohere",
    7: "deepseek",
    8: "perplexity",
}
API_NAME_TO_ID = {v: k for k, v in API_ID_MAP.items()}
ALL_API_NAMES = list(API_NAME_TO_ID.keys())


# ===================== Local Regex Rules =====================
SUPPLIER_PATTERNS = {
  "openai": [
    r"(?i)OPENAI_API_KEY",
    r"(?i)AZURE_OPENAI_(KEY|ENDPOINT)",
    r"(?i)https?://api\.openai\.com\b",
    r"(?i)https?://[^/]*\.openai\.azure\.com\b",
    r"(?i)\bfrom\s+openai\s+import\b",
    r"(?i)\bimport\s+openai\b"
  ],
  "anthropic": [
    r"(?i)ANTHROPIC_API_KEY",
    r"(?i)https?://api\.anthropic\.com\b",
    r"(?i)\bimport\s+anthropic\b"
  ],
  "google_gemini": [
    r"(?i)(GOOGLE_API_KEY|GEMINI_API_KEY)",
    r"(?i)https?://generativelanguage\.googleapis\.com\b",
    r"(?i)\bimport\s+google\.generativeai\b"
  ],
  "amazon_bedrock": [
    r"(?i)BEDROCK(_API_KEY)?",
    r"(?i)https?://bedrock-runtime\.[^/]+\.amazonaws\.com\b",
    r"(?i)boto3\.client\(['\"]bedrock['\"]\)"
  ],
  "mistral": [
    r"(?i)MISTRAL_API_KEY",
    r"(?i)https?://api\.mistral\.ai\b"
  ],
  "cohere": [
    r"(?i)COHERE_API_KEY",
    r"(?i)\bimport\s+cohere\b",
    r"(?i)cohere\.Client\("
  ],
  "deepseek": [
    r"(?i)DEEPSEEK_API_KEY",
    r"(?i)https?://api\.deepseek\.com\b"
  ],
  "perplexity": [
    r"(?i)PPLX_API_KEY",
    r"(?i)https?://api\.perplexity\.ai\b"
  ]
}

COMPILED_SUPPLIER = {k: [re.compile(p) for p in v] for k, v in SUPPLIER_PATTERNS.items()}


# ===================== OpenRouter LLM (OpenAI SDK) =====================
def build_client():
    try:
        from openai import OpenAI
    except Exception as e:
        raise RuntimeError("缺少依赖 openai，请先 pip install openai") from e

    api_key = os.getenv("OPENROUTER_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("请设置环境变量 OPENROUTER_API_KEY=sk-or-v1-xxxxxx")

    base_url = os.getenv("OPENROUTER_BASE", "https://openrouter.ai/api/v1").strip()
    client = OpenAI(base_url=base_url, api_key=api_key)
    return client

def llm_chat_json(prompt: str,
                  model: Optional[str] = None,
                  temperature: float = 0.1,
                  timeout: int = 180) -> Dict[str, Any]:
    client = build_client()
    model = model or os.getenv("OPENROUTER_MODEL", "openai/gpt-5.2:online").strip()

    extra_headers = {}
    site_url = os.getenv("OPENROUTER_SITE_URL", "").strip()
    app_name = os.getenv("OPENROUTER_APP_NAME", "").strip()
    if site_url:
        extra_headers["HTTP-Referer"] = site_url
    if app_name:
        extra_headers["X-Title"] = app_name

    resp = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": "严格按要求，仅输出 JSON，不要额外文字。"},
            {"role": "user", "content": prompt},
        ],
        temperature=temperature,
        extra_headers=extra_headers or None,
        timeout=timeout,
    )
    content = resp.choices[0].message.content or ""
    content = content.strip()
    try:
        return json.loads(content)
    except Exception:
        i = content.find("{")
        j = content.rfind("}")
        if i >= 0 and j > i:
            return json.loads(content[i:j+1])
        raise


# DeepSeek/OpenRouter-aware overrides. Kept here so they replace the legacy OpenRouter-only helpers above.
def build_client():
    try:
        from openai import OpenAI
    except Exception as e:
        raise RuntimeError("缺少依赖 openai，请先运行 pip install openai") from e

    env = get_llm_env()
    if not env["api_key"]:
        raise RuntimeError("请设置 LLM API key：OpenRouter 用 OPENROUTER_API_KEY，DeepSeek 用 DEEPSEEK_API_KEY")
    return OpenAI(base_url=env["base_url"], api_key=env["api_key"])


def llm_chat_json(prompt: str,
                  model: Optional[str] = None,
                  temperature: float = 0.1,
                  timeout: int = 180) -> Dict[str, Any]:
    client = build_client()
    env = get_llm_env()
    model = model or env["model"]

    kwargs: Dict[str, Any] = {}
    if env["provider"] == "openrouter":
        extra_headers = {}
        site_url = os.getenv("OPENROUTER_SITE_URL", "").strip()
        app_name = os.getenv("OPENROUTER_APP_NAME", "").strip()
        if site_url:
            extra_headers["HTTP-Referer"] = site_url
        if app_name:
            extra_headers["X-Title"] = app_name
        if extra_headers:
            kwargs["extra_headers"] = extra_headers
    elif env["provider"] == "deepseek":
        thinking = env.get("thinking")
        if thinking in ("enabled", "disabled"):
            kwargs["extra_body"] = {"thinking": {"type": thinking}}

    resp = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": "严格按要求，仅输出 JSON，不要额外文字。"},
            {"role": "user", "content": prompt},
        ],
        temperature=temperature,
        timeout=timeout,
        **kwargs,
    )
    content = (resp.choices[0].message.content or "").strip()
    try:
        return json.loads(content)
    except Exception:
        i = content.find("{")
        j = content.rfind("}")
        if i >= 0 and j > i:
            return json.loads(content[i:j+1])
        raise


# ===================== Benchmark IO =====================
def load_benchmark_csv(path: str) -> pd.DataFrame:
    df = pd.read_csv(path, encoding="utf-8-sig", dtype=str, keep_default_na=False)
    url_col = None
    api_col = None
    for c in df.columns:
        if c.lower() == "url":
            url_col = c
        if c.lower() == "api":
            api_col = c
    if not url_col or not api_col:
        raise ValueError(f"benchmark.csv 需要列 URL, API；现有列：{list(df.columns)}")

    df["_URL"] = df[url_col].astype(str).str.strip()
    df["_gt_api_ids"] = df[api_col].astype(str).str.strip()
    df = df[df["_gt_api_ids"].astype(str).str.strip().ne("")].copy()
    df["_full_name"] = df["_URL"].apply(url_to_full_name)
    return df

def url_to_full_name(url: str) -> str:
    u = (url or "").strip()
    m = re.search(r"github\.com/([^/]+)/([^/#?]+)", u)
    if not m:
        return ""
    return f"{m.group(1)}/{m.group(2)}"

def split_ids(s: str) -> Set[int]:
    s = (s or "").strip()
    if not s:
        return set()
    parts = s.split("|")
    out = set()
    for p in parts:
        p = p.strip()
        if not p:
            continue
        try:
            out.add(int(p))
        except Exception:
            pass
    return out

def ids_to_str(ids: Set[int]) -> str:
    if not ids:
        return ""
    return "|".join(str(x) for x in sorted(ids))

def names_to_ids(names: List[str]) -> Set[int]:
    out = set()
    for n in names:
        if n in API_NAME_TO_ID:
            out.add(API_NAME_TO_ID[n])
    return out


# ===================== Metrics =====================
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

def evaluate(df: pd.DataFrame, pred_col: str) -> Dict[str, float]:
    y_true = [split_ids(x) for x in df["_gt_api_ids"].tolist()]
    y_pred = [split_ids(x) for x in df[pred_col].tolist()]

    n = len(y_true)
    exact = sum(1 for a, b in zip(y_true, y_pred) if a == b) / n if n else 0.0

    tp = fp = fn = 0
    match_sum = 0.0
    sum_gt = sum_pred = sum_inter = 0

    for a, b in zip(y_true, y_pred):
        inter = len(a & b)
        tp += inter
        fp += len(b - a)
        fn += len(a - b)

        sum_gt += len(a)
        sum_pred += len(b)
        sum_inter += inter
        match_sum += match_score(a, b)

    micro_p = tp / (tp + fp) if (tp + fp) else 0.0
    micro_r = tp / (tp + fn) if (tp + fn) else 0.0
    micro_f1 = (2 * micro_p * micro_r / (micro_p + micro_r)) if (micro_p + micro_r) else 0.0

    f1s = []
    for lab in API_ID_MAP.keys():
        tp_l = fp_l = fn_l = 0
        for a, b in zip(y_true, y_pred):
            a_has = lab in a
            b_has = lab in b
            if a_has and b_has:
                tp_l += 1
            elif (not a_has) and b_has:
                fp_l += 1
            elif a_has and (not b_has):
                fn_l += 1
        p_l = tp_l / (tp_l + fp_l) if (tp_l + fp_l) else 0.0
        r_l = tp_l / (tp_l + fn_l) if (tp_l + fn_l) else 0.0
        f1_l = (2 * p_l * r_l / (p_l + r_l)) if (p_l + r_l) else 0.0
        f1s.append(f1_l)
    macro_f1 = sum(f1s) / len(f1s) if f1s else 0.0

    match_macro = match_sum / n if n else 0.0
    match_pooled = pooled_match_acc(sum_inter=sum_inter, sum_gt=sum_gt, sum_pred=sum_pred)

    return {
        "n": n,
        # 两种“吻合度”口径（你要对齐 function 的）
        "match_acc_macro": match_macro,
        "match_acc_pooled": match_pooled,
        # 参考项
        "exact_match_acc": exact,
        "micro_precision": micro_p,
        "micro_recall": micro_r,   # 等价 pooled 口径的 recall
        "micro_f1": micro_f1,
        "macro_f1": macro_f1,
        # 额外辅助
        "sum_gt": float(sum_gt),
        "sum_pred": float(sum_pred),
        "sum_inter": float(sum_inter),
    }


# ===================== Local Evidence Reading =====================
def repo_key(full_name: str) -> str:
    return str(full_name).strip().replace("/", "___")

def read_readme_flat(full_name: str, max_bytes: int = 350_000) -> str:
    p = README_DIR / f"{repo_key(full_name)}.md"
    if p.exists():
        return p.read_bytes()[:max_bytes].decode("utf-8", "ignore")
    return ""

def list_file_cache_texts(full_name: str,
                          max_files: int = 12,
                          max_bytes_each: int = 120_000) -> List[Tuple[str, str]]:
    prefix = repo_key(full_name) + "__"
    prefix2 = repo_key(full_name) + "____"
    out: List[Tuple[str, str]] = []
    if not FILE_CACHE.exists():
        return out
    files = [p for p in FILE_CACHE.iterdir() if p.is_file() and (p.name.startswith(prefix) or p.name.startswith(prefix2))]
    files.sort(key=lambda x: x.name)

    prefer_names = (
        "requirements.txt", "pyproject.toml", "poetry.lock", "pipfile", "pipfile.lock",
        "package.json", "pnpm-lock.yaml", "yarn.lock",
        "dockerfile", "docker-compose.yml",
        ".env.example", ".env.sample", "config", "settings", "provider"
    )

    def score(p: Path) -> int:
        n = p.name.lower()
        s = 0
        for key in prefer_names:
            if key in n:
                s += 10
        s += max(0, 30 - len(n) // 5)
        return -s

    files.sort(key=score)
    for p in files[:max_files]:
        try:
            b = p.read_bytes()[:max_bytes_each]
            txt = b.decode("utf-8", "ignore")
        except Exception:
            continue
        out.append((p.name, txt))
    return out

TEXT_EXT = {".py", ".js", ".ts", ".jsx", ".tsx", ".java", ".go", ".rs", ".rb", ".php", ".cs", ".c", ".cpp", ".h"}
def list_code_snippets(full_name: str,
                       max_files: int = 6,
                       max_bytes_each: int = 80_000) -> List[Tuple[str, str]]:
    base = CODE_CACHE / repo_key(full_name)
    out: List[Tuple[str, str]] = []
    if not base.exists():
        return out

    candidates: List[Path] = []
    for p in base.rglob("*"):
        if not p.is_file():
            continue
        n = p.name.lower()
        if n in {"__pycache__"}:
            continue
        if p.suffix.lower() in TEXT_EXT or n == "dockerfile":
            candidates.append(p)

    vendor_hints = ("openai", "anthropic", "cohere", "mistral", "bedrock", "gemini", "deepseek", "perplex")
    def score(p: Path) -> int:
        n = p.name.lower()
        s = 0
        for h in vendor_hints:
            if h in n:
                s += 20
        for k in ("client", "provider", "llm", "vendor", "openrouter", "chat"):
            if k in n:
                s += 10
        s += max(0, 40 - len(p.as_posix()) // 10)
        return -s

    candidates.sort(key=score)
    for p in candidates[:max_files]:
        try:
            b = p.read_bytes()[:max_bytes_each]
            txt = b.decode("utf-8", "ignore")
        except Exception:
            continue
        rel = p.relative_to(base).as_posix()
        out.append((f"code:{rel}", txt))
    return out

def strip_noise(text: str) -> str:
    if not text:
        return ""
    text = re.sub(r"sk-or-v1-[A-Za-z0-9_-]{8,}", "sk-or-v1-xxxxxx", text)
    text = re.sub(r"sk-[A-Za-z0-9]{8,}", "sk-xxxxxx", text)
    text = re.sub(r"YOUR[_-]?API[_-]?KEY", "YOUR_API_KEY", text, flags=re.I)
    return text


# ===================== Method 1: local regex =====================
def scan_text_with_rules(text: str) -> List[str]:
    hits = []
    for vendor, pats in COMPILED_SUPPLIER.items():
        for pat in pats:
            if pat.search(text or ""):
                hits.append(vendor)
                break
    return hits

def method1_local_regex(df: pd.DataFrame) -> pd.DataFrame:
    preds = []
    reasons = []
    for _, row in tqdm(df.iterrows(), total=len(df), ncols=90, desc="M1 local-regex"):
        repo = row["_full_name"]
        texts = []
        rd = read_readme_flat(repo)
        if rd:
            texts.append(rd)
        for _, t in list_file_cache_texts(repo, max_files=12):
            texts.append(t)
        for _, t in list_code_snippets(repo, max_files=6):
            texts.append(t)
        blob = "\n\n".join(texts)
        vendors = sorted(set(scan_text_with_rules(blob)))
        preds.append(ids_to_str(names_to_ids(vendors)))
        reasons.append(";".join(vendors) if vendors else "no_hit")
    out = df.copy()
    out["m1_pred_api_ids"] = preds
    out["m1_reason"] = reasons
    return out


# ===================== Method 2: LLM from URL =====================
PROMPT_URL = """你是AI组件识别助手。请访问并阅读下面 GitHub 仓库页面（README/介绍/文档线索），判断该仓库是否集成/支持哪些“云端大模型 API 厂商”。
厂商候选集（只能从中选，多选）：openai; anthropic; google_gemini; amazon_bedrock; mistral; cohere; deepseek; perplexity

要求：
- 只选择你能在页面上找到明确证据的厂商（如：provider 列表、环境变量名、示例代码、文档说明）。
- 如果只是“OpenAI-compatible”但没明确其它厂商，不要随意扩展。
- 输出必须是严格 JSON：
{
  "vendors": ["openai","anthropic"],
  "reason": "20-80字中文理由，引用1-3个证据词"
}

URL：__URL__
"""

def llm_from_url(url: str) -> Tuple[List[str], str]:
    prompt = PROMPT_URL.replace("__URL__", url)
    js = llm_chat_json(prompt, temperature=0.1, timeout=180)
    vendors = js.get("vendors", [])
    if isinstance(vendors, str):
        vendors = [vendors]
    vendors = [v for v in vendors if v in ALL_API_NAMES]
    reason = (js.get("reason") or "").strip()[:200] or "ok"
    return vendors, reason

def method2_llm_url(df: pd.DataFrame) -> pd.DataFrame:
    preds, reasons = [], []
    for _, row in tqdm(df.iterrows(), total=len(df), ncols=90, desc="M2 llm-url"):
        url = row["_URL"]
        try:
            vendors, reason = llm_from_url(url)
        except Exception as e:
            vendors = []
            reason = f"ERROR: {type(e).__name__}: {str(e)[:200]}"
        preds.append(ids_to_str(names_to_ids(vendors)))
        reasons.append(reason)
    out = df.copy()
    out["m2_pred_api_ids"] = preds
    out["m2_reason"] = reasons
    return out


# ===================== Method 3: LLM + Local Evidence =====================
PROMPT_EVIDENCE = """你是AI组件识别助手。请仅基于下面提供的“本地证据片段”（README、依赖文件、源码片段），判断该仓库集成/支持哪些“云端大模型 API 厂商”。
厂商候选集（只能从中选，多选）：openai; anthropic; google_gemini; amazon_bedrock; mistral; cohere; deepseek; perplexity

规则：
- 只选择你能从证据中找到明确依据的厂商（环境变量/域名/SDK导入/文档明确列出 provider）。
- 代码注释或示例里的 "YOUR_API_KEY"/"sk-xxxx" 不算真实接入，但如果能指向某厂商的 SDK/端点，可作为弱证据。
- 输出必须是严格 JSON：
{
  "vendors": ["openai","anthropic"],
  "reason": "20-120字中文理由，引用1-3个证据词（例如 OPENAI_API_KEY / api.anthropic.com / boto3 bedrock）",
  "evidence": [
    {"where":"readme|deps|code","file":"<name>","why":"一句话"}
  ]
}

仓库：__REPO__

以下是证据片段（每段已截断，数量有限）：
__BLOCKS__
"""

def build_local_evidence(repo: str,
                         max_readme_chars: int = 2200,
                         max_file_blocks: int = 10,
                         max_code_blocks: int = 6,
                         max_chars_each: int = 1200) -> Tuple[List[Tuple[str, str]], List[str]]:
    blocks: List[Tuple[str, str]] = []
    resolved: List[str] = []

    rd = read_readme_flat(repo)
    if rd:
        blocks.append(("readme", strip_noise(rd)[:max_readme_chars]))
        resolved.append(str(README_DIR / f"{repo_key(repo)}.md"))

    for name, txt in list_file_cache_texts(repo, max_files=max_file_blocks):
        blocks.append((f"deps:{name}", strip_noise(txt)[:max_chars_each]))
        resolved.append(str(FILE_CACHE / name))

    for name, txt in list_code_snippets(repo, max_files=max_code_blocks):
        blocks.append((name, strip_noise(txt)[:max_chars_each]))
        resolved.append(f"{CODE_CACHE / repo_key(repo)}/{name}")

    return blocks, resolved

def llm_from_local_evidence(repo: str) -> Tuple[List[str], str, str]:
    blocks, resolved = build_local_evidence(repo)
    if not blocks:
        return [], "no_local_evidence", ""

    md_blocks = []
    for fname, txt in blocks:
        md_blocks.append(f"### {fname}\n```text\n{txt}\n```")
    joined = "\n\n".join(md_blocks)

    prompt = (PROMPT_EVIDENCE
              .replace("__REPO__", repo)
              .replace("__BLOCKS__", joined))

    js = llm_chat_json(prompt, temperature=0.1, timeout=240)
    vendors = js.get("vendors", [])
    if isinstance(vendors, str):
        vendors = [vendors]
    vendors = [v for v in vendors if v in ALL_API_NAMES]
    reason = (js.get("reason") or "").strip()[:220] or "ok"
    meta = f"resolved={';'.join(resolved[:12])}"
    return vendors, reason, meta

def method3_llm_local_evidence(df: pd.DataFrame) -> pd.DataFrame:
    preds, reasons, metas = [], [], []
    for _, row in tqdm(df.iterrows(), total=len(df), ncols=90, desc="M3 llm-local-evidence"):
        repo = row["_full_name"]
        try:
            vendors, reason, meta = llm_from_local_evidence(repo)
        except Exception as e:
            vendors = []
            reason = f"ERROR: {type(e).__name__}: {str(e)[:200]}"
            meta = "error"
        preds.append(ids_to_str(names_to_ids(vendors)))
        reasons.append(reason)
        metas.append(meta)
    out = df.copy()
    out["m3_pred_api_ids"] = preds
    out["m3_reason"] = reasons
    out["m3_meta"] = metas
    return out


# ===================== Run =====================
def main():
    df0 = load_benchmark_csv(BENCHMARK_CSV)

    # M1
    df1 = method1_local_regex(df0)
    m1 = evaluate(df1, "m1_pred_api_ids")
    print("[M1] metrics:", m1)
    df1_out = df1[["_URL","_full_name","_gt_api_ids","m1_pred_api_ids","m1_reason"]].copy()
    df1_out.columns = ["URL","full_name","gt_api_ids","pred_api_ids","reason"]
    df1_out.to_csv(OUT_M1, index=False, encoding="utf-8-sig")
    print("✅ wrote:", OUT_M1)

    # M2
    df2 = method2_llm_url(df0)
    m2 = evaluate(df2, "m2_pred_api_ids")
    print("[M2] metrics:", m2)
    df2_out = df2[["_URL","_full_name","_gt_api_ids","m2_pred_api_ids","m2_reason"]].copy()
    df2_out.columns = ["URL","full_name","gt_api_ids","pred_api_ids","reason"]
    df2_out.to_csv(OUT_M2, index=False, encoding="utf-8-sig")
    print("✅ wrote:", OUT_M2)

    # M3
    df3 = method3_llm_local_evidence(df0)
    m3 = evaluate(df3, "m3_pred_api_ids")
    print("[M3] metrics:", m3)
    df3_out = df3[["_URL","_full_name","_gt_api_ids","m3_pred_api_ids","m3_reason","m3_meta"]].copy()
    df3_out.columns = ["URL","full_name","gt_api_ids","pred_api_ids","reason","meta"]
    df3_out.to_csv(OUT_M3, index=False, encoding="utf-8-sig")
    print("✅ wrote:", OUT_M3)

def print_metrics(name: str, m: Dict[str, Any]) -> None:
    compact = {k: v for k, v in m.items() if k != "per_label"}
    print(f"[{name}] metrics:", json.dumps(compact, ensure_ascii=False))


def run_selected(method: str) -> None:
    df0 = load_benchmark_csv(BENCHMARK_CSV)

    if method in ("all", "m1"):
        df1 = method1_local_regex(df0)
        m1 = evaluate(df1, "m1_pred_api_ids")
        print_metrics("M1", m1)
        df1_out = df1[["_URL","_full_name","_gt_api_ids","m1_pred_api_ids","m1_reason"]].copy()
        df1_out.columns = ["URL","full_name","gt_api_ids","pred_api_ids","reason"]
        df1_out.to_csv(OUT_M1, index=False, encoding="utf-8-sig")
        print("[DONE] wrote:", OUT_M1)

    if method in ("all", "m2"):
        df2 = method2_llm_url(df0)
        m2 = evaluate(df2, "m2_pred_api_ids")
        print_metrics("M2", m2)
        df2_out = df2[["_URL","_full_name","_gt_api_ids","m2_pred_api_ids","m2_reason"]].copy()
        df2_out.columns = ["URL","full_name","gt_api_ids","pred_api_ids","reason"]
        out2 = output_path(OUT_M2)
        df2_out.to_csv(out2, index=False, encoding="utf-8-sig")
        print("[DONE] wrote:", out2)

    if method in ("all", "m3"):
        df3 = method3_llm_local_evidence(df0)
        m3 = evaluate(df3, "m3_pred_api_ids")
        print_metrics("M3", m3)
        df3_out = df3[["_URL","_full_name","_gt_api_ids","m3_pred_api_ids","m3_reason","m3_meta"]].copy()
        df3_out.columns = ["URL","full_name","gt_api_ids","pred_api_ids","reason","meta"]
        out3 = output_path(OUT_M3)
        df3_out.to_csv(out3, index=False, encoding="utf-8-sig")
        print("[DONE] wrote:", out3)


def run_deepseek_ablation(method: str) -> None:
    combos = [
        ("deepseek-v4-flash", "disabled"),
        ("deepseek-v4-flash", "enabled"),
        ("deepseek-v4-pro", "disabled"),
        ("deepseek-v4-pro", "enabled"),
    ]
    if method in ("all", "m1"):
        set_llm_options("deepseek", "deepseek-v4-pro", "disabled", "")
        run_selected("m1")
    llm_method = "m2m3" if method == "all" else method
    if llm_method == "m1":
        return
    for model, thinking in combos:
        set_llm_options("deepseek", model, thinking, "")
        print(f"\n[ABLATION] model={model} thinking={thinking}")
        print("[INFO] benchmark LLM:", {k: v for k, v in get_llm_env().items() if k != "api_key"})
        if llm_method in ("m2", "m2m3"):
            try:
                run_selected("m2")
            except Exception as e:
                print(f"[ERROR] M2 failed for model={model} thinking={thinking}: {type(e).__name__}: {e}")
        if llm_method in ("m3", "m2m3"):
            try:
                run_selected("m3")
            except Exception as e:
                print(f"[ERROR] M3 failed for model={model} thinking={thinking}: {type(e).__name__}: {e}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--method", default="all", choices=["all", "m1", "m2", "m3"], help="选择运行方法")
    ap.add_argument("--llm-provider", default=os.getenv("BENCHMARK_LLM_PROVIDER", "openrouter"), choices=["openrouter", "deepseek"])
    ap.add_argument("--deepseek-model", default=os.getenv("DEEPSEEK_MODEL", "deepseek-v4-pro"), choices=["deepseek-v4-flash", "deepseek-v4-pro"])
    ap.add_argument("--deepseek-thinking", default=os.getenv("DEEPSEEK_THINKING", "enabled"), choices=["enabled", "disabled"])
    ap.add_argument("--out-suffix", default="", help="输出文件后缀，避免不同模型/参数互相覆盖")
    ap.add_argument("--deepseek-ablation", action="store_true", help="顺序跑 flash/pro x thinking disabled/enabled")
    args = ap.parse_args()

    set_llm_options(args.llm_provider, args.deepseek_model, args.deepseek_thinking, args.out_suffix)
    if args.deepseek_ablation:
        run_deepseek_ablation(args.method)
    else:
        print("[INFO] benchmark LLM:", {k: v for k, v in get_llm_env().items() if k != "api_key"})
        run_selected(args.method)


if __name__ == "__main__":
    main()
