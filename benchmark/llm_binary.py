# -*- coding: utf-8 -*-
r"""
Binary benchmark: judge whether a GitHub repo contains an LLM component.

Dataset convention:
- benchmark.csv keeps the original four columns: URL, 功能, API, 加载方式
- by default, the first 50 rows are treated as positive examples
- rows after the first 50 are treated as negative examples added from raw repos

Examples:
  python .\benchmark\llm_binary.py --method 1
  python .\benchmark\llm_binary.py --method 2 --limit 20
  python .\benchmark\llm_binary.py --method 3 --limit 20
  python .\benchmark\llm_binary.py --method all
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
import time
from pathlib import Path
from typing import Any, Dict, Iterable, List, Tuple

ROOT = Path(__file__).resolve().parents[1]
BENCHMARK_CSV = ROOT / "benchmark" / "benchmark.csv"
OUT_DIR = ROOT / "benchmark" / "output"
README_DIR = ROOT / "legacy" / "readme_cache"
OUT_DIR.mkdir(parents=True, exist_ok=True)
OUT_SUFFIX = ""

try:
    from tqdm import tqdm
except ImportError:
    def tqdm(iterable: Iterable, **_kwargs):
        return iterable


LLM_PATTERNS = [
    r"\bllm(s)?\b",
    r"\bgpt[-_ ]?\d*",
    r"\bchatgpt\b",
    r"\bopenai\b",
    r"\banthropic\b",
    r"\bclaude\b",
    r"\bgemini\b",
    r"\bdeepseek\b",
    r"\bqwen\b",
    r"\bllama\b",
    r"\bmistral\b",
    r"\blangchain\b",
    r"\bllama[-_ ]?index\b",
    r"\brag\b",
    r"\bprompt engineering\b",
    r"\bchatbot\b",
    r"\bagent(s)?\b",
    r"\btool[-_ ]?use\b",
    r"\bfunction calling\b",
    r"\btext generation\b",
    r"\btransformers?\.AutoModelForCausalLM\b",
    r"\bAutoModelForCausalLM\b",
]
LLM_RE = re.compile("|".join(f"(?:{p})" for p in LLM_PATTERNS), re.I)


def url_to_full_name(url: str) -> str:
    m = re.search(r"github\.com/([^/]+)/([^/#?]+)", (url or "").strip())
    if not m:
        return ""
    return f"{m.group(1)}/{m.group(2)}"


def repo_key(full_name: str) -> str:
    return full_name.replace("/", "___")


def read_readme(full_name: str, max_chars: int = 5000) -> str:
    p = README_DIR / f"{repo_key(full_name)}.md"
    if p.exists():
        return p.read_text(encoding="utf-8", errors="ignore")[:max_chars]
    return ""


def load_benchmark(path: Path, positive_count: int, limit: int = 0) -> List[Dict[str, Any]]:
    rows = list(csv.DictReader(path.open(encoding="utf-8-sig")))
    if limit > 0:
        rows = rows[:limit]
    out = []
    for idx, row in enumerate(rows):
        url = row.get("URL", "").strip()
        full_name = url_to_full_name(url)
        out.append({
            "idx": idx + 1,
            "URL": url,
            "full_name": full_name,
            "gt_is_llm": 1 if idx < positive_count else 0,
            **row,
        })
    return out


def predict_regex(row: Dict[str, Any], readme_chars: int) -> Tuple[int, str]:
    full_name = row["full_name"]
    text = "\n".join([
        row.get("URL", ""),
        full_name,
        read_readme(full_name, max_chars=readme_chars),
    ])
    hits = sorted(set(m.group(0) for m in LLM_RE.finditer(text)))
    return (1 if hits else 0), ";".join(hits[:8])


PROMPT_URL_TMPL = """你是仓库分类审核助手。
请仅根据仓库名称和 URL，判断该 GitHub 仓库是否“包含 LLM 组件”。

判为 true 的条件：
- 仓库实现、集成、调用、评测、服务化或编排大语言模型；
- 包含 GPT/Claude/Gemini/DeepSeek/Qwen/Llama/Mistral 等 LLM；
- 包含 RAG、LLM Agent、tool/function calling、LLM 推理服务、LLM 微调/训练、LLM 安全评测等。

判为 false 的条件：
- 只是普通软件工程/后端/前端/数据库/运维/安全工具；
- 只是传统 CV/ASR/TTS/OCR/推荐/时间序列等 AI/ML，但没有明确 LLM 组件；
- 只是名字或文档中偶然出现 AI/LLM 字样，缺少实际组件证据。

只输出 JSON：
{{
  "is_llm": true,
  "reason": "20-100字中文理由，引用1-3个证据词"
}}

仓库: {full_name}
URL: {url}"""


PROMPT_README_TMPL = """你是仓库分类审核助手。
请仅基于下面提供的 README 证据，判断 GitHub 仓库是否“包含 LLM 组件”。

判为 true 的条件：
- 仓库实现、集成、调用、评测、服务化或编排大语言模型；
- README 明确出现 GPT/Claude/Gemini/DeepSeek/Qwen/Llama/Mistral 等 LLM 组件；
- README 明确出现 RAG、LLM Agent、tool/function calling、LLM 推理服务、LLM 微调/训练、LLM 安全评测等。

判为 false 的条件：
- 只是普通软件工程/后端/前端/数据库/运维/安全工具；
- 只是传统 CV/ASR/TTS/OCR/推荐/时间序列等 AI/ML，但没有明确 LLM 组件；
- 只是名字或文档中偶然出现 AI/LLM 字样，缺少实际组件证据；
- 没有 README 证据时，不要凭空猜测，除非仓库名本身极明确。

只输出 JSON：
{{
  "is_llm": true,
  "reason": "20-100字中文理由，引用1-3个 README 证据词"
}}

仓库: {full_name}
URL: {url}
README 证据状态: {readme_status}
README 截断内容:
```
{readme}
```"""


def call_llm(prompt: str, retries: int = 2) -> Dict[str, Any]:
    sys.path.insert(0, str(ROOT))
    from tools._llm_client import chat_json
    last_err = None
    for attempt in range(retries + 1):
        try:
            return chat_json(prompt=prompt, temperature=0.1, timeout=180)
        except Exception as e:
            last_err = e
            if attempt < retries:
                time.sleep(3 * (attempt + 1))
    raise last_err


def predict_llm_url(row: Dict[str, Any]) -> Tuple[int, str]:
    prompt = PROMPT_URL_TMPL.format(full_name=row["full_name"], url=row.get("URL", ""))
    js = call_llm(prompt)
    pred = 1 if bool(js.get("is_llm", False)) else 0
    reason = str(js.get("reason", "")).strip()[:200]
    return pred, reason


def predict_llm_readme(row: Dict[str, Any], readme_chars: int) -> Tuple[int, str]:
    full_name = row["full_name"]
    readme = read_readme(full_name, max_chars=readme_chars)
    status = "present" if readme.strip() else "missing"
    prompt = PROMPT_README_TMPL.format(
        full_name=full_name,
        url=row.get("URL", ""),
        readme_status=status,
        readme=readme,
    )
    js = call_llm(prompt)
    pred = 1 if bool(js.get("is_llm", False)) else 0
    reason = str(js.get("reason", "")).strip()[:200]
    if status == "missing":
        reason = f"no_readme; {reason}"
    return pred, reason


def metrics(rows: List[Dict[str, Any]]) -> Dict[str, float]:
    valid = [r for r in rows if str(r.get("pred_is_llm", "")).strip() in ("0", "1", "0.0", "1.0")]
    for r in valid:
        r["gt_is_llm"] = int(float(r["gt_is_llm"]))
        r["pred_is_llm"] = int(float(r["pred_is_llm"]))
    tp = sum(1 for r in valid if r["gt_is_llm"] == 1 and r["pred_is_llm"] == 1)
    tn = sum(1 for r in valid if r["gt_is_llm"] == 0 and r["pred_is_llm"] == 0)
    fp = sum(1 for r in valid if r["gt_is_llm"] == 0 and r["pred_is_llm"] == 1)
    fn = sum(1 for r in valid if r["gt_is_llm"] == 1 and r["pred_is_llm"] == 0)
    total = max(1, len(valid))
    precision = tp / max(1, tp + fp)
    recall = tp / max(1, tp + fn)
    f1 = 2 * precision * recall / max(1e-12, precision + recall)
    return {
        "n": len(valid),
        "errors": len(rows) - len(valid),
        "accuracy": (tp + tn) / total,
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "tp": tp,
        "tn": tn,
        "fp": fp,
        "fn": fn,
    }


def write_output(rows: List[Dict[str, Any]], out_path: Path) -> None:
    fields = ["idx", "URL", "full_name", "gt_is_llm", "pred_is_llm", "reason", "llm_error"]
    with out_path.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for row in rows:
            w.writerow({k: row.get(k, "") for k in fields})


def safe_suffix(s: str) -> str:
    s = (s or "").strip()
    if not s:
        return ""
    s = re.sub(r"[^A-Za-z0-9._-]+", "_", s)
    return s.strip("_")


def auto_llm_suffix() -> str:
    provider = safe_suffix(os.getenv("LLM_PROVIDER", ""))
    model = safe_suffix(os.getenv("DEEPSEEK_MODEL", ""))
    thinking = safe_suffix(os.getenv("DEEPSEEK_THINKING", ""))
    parts = [p for p in (provider, model, f"thinking_{thinking}" if thinking else "") if p]
    return "_".join(parts)


def output_path_for_method(method: int) -> Path:
    names = {
        1: "method1_regex",
        2: "method2_llm_url",
        3: "method3_llm_readme",
    }
    name = names[method]
    suffix = safe_suffix(OUT_SUFFIX)
    if suffix:
        name = f"{name}_{suffix}"
    return OUT_DIR / f"llm_binary_{name}.csv"


def load_existing(out_path: Path) -> List[Dict[str, Any]]:
    if not out_path.exists():
        return []
    return list(csv.DictReader(out_path.open(encoding="utf-8-sig")))


def run_method(method: int, positive_count: int, limit: int, readme_chars: int, resume: bool, retry_errors: bool, checkpoint_every: int) -> None:
    rows = load_benchmark(BENCHMARK_CSV, positive_count=positive_count, limit=limit)
    out_path = output_path_for_method(method)
    out_rows = []
    completed = set()
    if resume:
        out_rows = load_existing(out_path)
        if retry_errors:
            out_rows = [r for r in out_rows if not str(r.get("llm_error", "")).strip()]
        completed = {int(float(r["idx"])) for r in out_rows if str(r.get("idx", "")).strip()}
    pending = [r for r in rows if int(r["idx"]) not in completed]
    desc = {1: "M1 regex", 2: "M2 llm-url", 3: "M3 llm-readme"}[method]
    since_flush = 0
    for row in tqdm(pending, total=len(pending), ncols=90, desc=desc):
        if method == 1:
            pred, reason = predict_regex(row, readme_chars=readme_chars)
            err = ""
        elif method == 2:
            try:
                pred, reason = predict_llm_url(row)
                err = ""
            except Exception as e:
                pred, reason = "", f"LLM调用失败: {type(e).__name__}"
                err = str(e)[:500]
        elif method == 3:
            try:
                pred, reason = predict_llm_readme(row, readme_chars=readme_chars)
                err = ""
            except Exception as e:
                pred, reason = "", f"LLM调用失败: {type(e).__name__}"
                err = str(e)[:500]
        else:
            raise ValueError(f"unknown method: {method}")
        out = dict(row)
        out["pred_is_llm"] = pred
        out["reason"] = reason
        out["llm_error"] = err
        out_rows.append(out)
        since_flush += 1
        if method in (2, 3) and since_flush >= max(1, checkpoint_every):
            write_output(out_rows, out_path)
            since_flush = 0

    m = metrics(out_rows)
    write_output(out_rows, out_path)
    print(f"[M{method}] metrics:", json.dumps(m, ensure_ascii=False))
    print("[DONE] wrote:", out_path)


def main() -> None:
    global OUT_SUFFIX
    ap = argparse.ArgumentParser()
    ap.add_argument("--method", type=str, default="all", choices=["all", "1", "2", "3"], help="1=本地正则；2=LLM URL 判断；3=LLM README 判断；all=都跑")
    ap.add_argument("--positive-count", type=int, default=50, help="前 N 行作为正样本，默认 50")
    ap.add_argument("--limit", type=int, default=0, help="仅评测前 N 行，调试用")
    ap.add_argument("--readme-chars", type=int, default=5000, help="每个 README 最大读取字符数")
    ap.add_argument("--no-resume", action="store_true", help="忽略已有输出，从头重跑")
    ap.add_argument("--retry-errors", action="store_true", help="断点续跑时重跑已有 llm_error 行")
    ap.add_argument("--checkpoint-every", type=int, default=5, help="M2 每处理 N 条写一次 checkpoint")
    ap.add_argument("--out-suffix", default="", help="输出文件后缀，避免不同模型/参数互相覆盖")
    ap.add_argument("--auto-llm-suffix", action="store_true", help="用 LLM_PROVIDER/DEEPSEEK_MODEL/DEEPSEEK_THINKING 自动生成输出后缀")
    args = ap.parse_args()
    OUT_SUFFIX = auto_llm_suffix() if args.auto_llm_suffix else args.out_suffix

    methods = [1, 2, 3] if args.method == "all" else [int(args.method)]
    for method in methods:
        run_method(
            method,
            positive_count=args.positive_count,
            limit=args.limit,
            readme_chars=args.readme_chars,
            resume=not args.no_resume,
            retry_errors=args.retry_errors,
            checkpoint_every=args.checkpoint_every,
        )


if __name__ == "__main__":
    main()
