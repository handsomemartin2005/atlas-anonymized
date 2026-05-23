"""Run model/provider ablations for LLM-based Atlas benchmark methods."""

from __future__ import annotations

import argparse
import csv
import os
import subprocess
import sys
from pathlib import Path


def parse_combo(value: str) -> tuple[str, str, str]:
    parts = [part.strip() for part in value.split(":")]
    provider = parts[0]
    model = parts[1] if len(parts) > 1 else ""
    mode = parts[2] if len(parts) > 2 else ""
    return provider, model, mode


def run_combo(args: argparse.Namespace, provider: str, model: str, mode: str) -> dict[str, str]:
    env = os.environ.copy()
    env["LLM_PROVIDER"] = provider
    if provider == "deepseek":
        if model:
            env["DEEPSEEK_MODEL"] = model
        if mode:
            env["DEEPSEEK_THINKING"] = mode
    elif provider == "openrouter":
        if model:
            env["OPENROUTER_MODEL"] = model
    elif provider == "openai":
        if model:
            env["OPENAI_MODEL"] = model

    suffix = "_".join(part for part in (provider, model.replace("/", "_"), mode) if part)
    out = Path(args.out_dir) / f"predictions_{args.method}_{suffix}.csv"
    script = Path(__file__).resolve().parent / "run_rq1_benchmarks.py"
    cmd = [
        sys.executable,
        script.as_posix(),
        "--benchmark",
        args.benchmark,
        "--cache-root",
        args.cache_root,
        "--method",
        args.method,
        "--out",
        out.as_posix(),
    ]
    if args.limit:
        cmd.extend(["--limit", str(args.limit)])
    code = subprocess.call(cmd, env=env)
    return {"provider": provider, "model": model, "mode": mode, "out": out.as_posix(), "exit_code": str(code)}


def main() -> None:
    parser = argparse.ArgumentParser(description="Run LLM model ablations")
    parser.add_argument("--benchmark", required=True)
    parser.add_argument("--cache-root", default="cache/repositories")
    parser.add_argument("--method", choices=["vanilla-url", "atlas-llm"], default="atlas-llm")
    parser.add_argument("--combo", action="append", required=True, help="provider:model:mode, for example deepseek:deepseek-chat:enabled")
    parser.add_argument("--out-dir", default="artifacts/benchmark")
    parser.add_argument("--summary", default="artifacts/benchmark/model_ablation_summary.csv")
    parser.add_argument("--limit", type=int, default=0)
    args = parser.parse_args()

    rows = [run_combo(args, *parse_combo(combo)) for combo in args.combo]
    summary = Path(args.summary)
    summary.parent.mkdir(parents=True, exist_ok=True)
    with summary.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=["provider", "model", "mode", "out", "exit_code"])
        writer.writeheader()
        writer.writerows(rows)
    print({"summary": summary.as_posix(), "rows": len(rows)})


if __name__ == "__main__":
    main()
