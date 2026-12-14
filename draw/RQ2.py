# -*- coding: utf-8 -*-
"""
RQ2 加载方式（LLM 优先版）统计与画图脚本（带 created_at 自动补全）

输入：
- legacy\final_repos_llm_updated.csv
- artifacts\reports\loadmode_compare_summary.csv

输出：
- draw_out\RQ2_loadmode_counts_llm_priority.txt
- draw_out\RQ2_overall_cumulative_llm_priority.png
- draw_out\RQ2_overall_quarterly_add_llm_priority.png
- （如有 created_at）draw_out\RQ2_new_repo_contrib_llm_priority.png
- （如有 created_at）draw_out\RQ2_old_repo_newmode_contrib_llm_priority.png

新增功能：
- 可选：通过 GitHub REST API 为 final_repos_llm_updated.csv 补全 created_at：
  - 依据 full_name 调用 https://api.github.com/repos/{owner}/{repo}
  - 只对 created_at 为空/缺失的仓库发请求
  - 写回原 CSV，然后再做后续统计与画图

命令行用法示例：
- 仅画图（不调用 GitHub）：python RQ2.py
- 先补 created_at 再画图：python RQ2.py --fetch-created

注意：
- 若设置环境变量 GITHUB_TOKEN，则使用认证请求（速率配额更高）。
- 未设置 TOKEN 也能跑，但大批仓库时可能被 rate limit，建议配置令牌。
"""

import os
import argparse
import tempfile
import shutil
from typing import Optional

import requests
import pandas as pd
import matplotlib.pyplot as plt


# ====================== 路径配置 ======================

INPUT_LLM_UPDATED = r"E:\pycharm\atlas\legacy\final_repos_llm_updated.csv"
INPUT_LOADMODE_COMPARE = r"E:\pycharm\atlas\artifacts\reports\loadmode_compare_summary.csv"
OUTPUT_DIR = r"E:\pycharm\atlas\draw_out"

ALLOWED_MODES = ["local_runtime", "cloud_api", "bundled", "user_configurable"]
GITHUB_API = "https://api.github.com"


def ensure_dir(path: str):
    if not os.path.exists(path):
        os.makedirs(path, exist_ok=True)


# ====================== 模式解析逻辑 ======================

def parse_modes(mode_str):
    """
    把 'cloud_api;local_runtime' 这种字符串拆成列表，
    并过滤到四种允许的模式。
    """
    if pd.isna(mode_str):
        return []
    s = str(mode_str).strip()
    if not s:
        return []
    parts = [p.strip() for p in s.split(";")]
    return [m for m in parts if m in ALLOWED_MODES]


def choose_final_modes(row):
    """
    对单个仓库按“LLM 优先”规则选择最终加载方式集合：
    1) 若 mode_llm 非空，则直接使用 mode_llm；
    2) 否则使用 mode_rule。
    """
    modes_llm = parse_modes(row.get("mode_llm"))
    if modes_llm:
        return sorted(set(modes_llm))
    modes_rule = parse_modes(row.get("mode_rule"))
    return sorted(set(modes_rule))


# ====================== GitHub API: 补 created_at ======================

def get_github_token() -> Optional[str]:
    """
    从环境变量 GITHUB_TOKEN 读取令牌；如果不存在就返回 None。
    """
    tok = os.getenv("GITHUB_TOKEN") or os.getenv("GH_TOKEN")
    return tok or None


def atomic_write_csv(df: pd.DataFrame, path: str):
    """
    原子写 CSV，避免中途写坏文件。
    """
    ensure_dir(os.path.dirname(path))
    fd, tmp_path = tempfile.mkstemp(prefix="tmp_created_", suffix=".csv", dir=os.path.dirname(path))
    os.close(fd)
    try:
        df.to_csv(tmp_path, index=False, encoding="utf-8-sig")
        shutil.move(tmp_path, path)
    finally:
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except Exception:
                pass


def fetch_created_at_for_repo(full_name: str,
                              session: requests.Session,
                              headers: dict) -> Optional[str]:
    """
    调用 GitHub REST API 获取单个仓库的 created_at。
    full_name 形如 'owner/repo'。
    """
    if "/" not in full_name:
        print(f"[WARN] full_name 无法解析 owner/repo：{full_name!r}")
        return None

    owner, repo = full_name.split("/", 1)
    url = f"{GITHUB_API}/repos/{owner}/{repo}"
    try:
        r = session.get(url, headers=headers)
    except Exception as e:
        print(f"[WARN] 请求出错 {full_name}: {e}")
        return None

    if r.status_code != 200:
        print(f"[WARN] {full_name} -> HTTP {r.status_code}: {r.text[:200]}")
        return None

    data = r.json()
    created = data.get("created_at")
    return created


def maybe_fetch_and_update_created_at(df_llm: pd.DataFrame,
                                      fetch_created: bool) -> pd.DataFrame:
    """
    若 fetch_created=True，则：
    - 对 df_llm 中缺失 created_at 的仓库，从 GitHub API 补全；
    - 更新 df_llm 中的 created_at 列；
    - 将结果写回 INPUT_LLM_UPDATED；
    - 返回更新后的 df_llm（内存中也同步）。

    若 fetch_created=False，则直接返回原 df_llm。
    """
    if not fetch_created:
        print("[INFO] 跳过 created_at 收集，直接使用现有 CSV。")
        return df_llm

    if "created_at" not in df_llm.columns:
        df_llm["created_at"] = pd.NA

    # 需要补充 created_at 的行：为空或全是空白字符串
    mask_need = df_llm["created_at"].isna() | (df_llm["created_at"].astype(str).str.strip() == "")
    to_fetch = df_llm.loc[mask_need, "full_name"].dropna().unique()

    if len(to_fetch) == 0:
        print("[INFO] 所有仓库均已有 created_at，无需再调用 GitHub API。")
        return df_llm

    token = get_github_token()
    if token:
        print("[INFO] 检测到 GITHUB_TOKEN，将使用认证请求。")
        headers = {
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
            "User-Agent": "ccf-oss-ai-rq2-created-fetcher"
        }
    else:
        print("[WARN] 未检测到 GITHUB_TOKEN，将使用匿名请求（速率限制较低）。")
        headers = {
            "Accept": "application/vnd.github+json",
            "User-Agent": "ccf-oss-ai-rq2-created-fetcher"
        }

    session = requests.Session()
    updated = 0

    for idx, full_name in enumerate(to_fetch, start=1):
        created = fetch_created_at_for_repo(full_name, session, headers)
        if created:
            df_llm.loc[df_llm["full_name"] == full_name, "created_at"] = created
            updated += 1

        if idx % 20 == 0 or idx == len(to_fetch):
            print(f"[INFO] created_at 收集进度：{idx}/{len(to_fetch)}，成功 {updated} 条")

    # 写回 CSV
    print(f"[INFO] 收集完成，共成功更新 created_at {updated} 条，正在写回 {INPUT_LLM_UPDATED}")
    atomic_write_csv(df_llm, INPUT_LLM_UPDATED)
    print("[INFO] 写回完成。后续统计将使用更新后的 created_at。")

    return df_llm


# ====================== 画图辅助 ======================

def plot_line(df_wide: pd.DataFrame, title: str, ylabel: str, out_path: str):
    """
    简单多折线图：index 是季度字符串，列是各加载模式。
    不显式指定颜色，使用 matplotlib 默认配色。
    """
    if df_wide.empty:
        print(f"[WARN] 空数据，跳过绘制: {out_path}")
        return

    plt.figure(figsize=(10, 4))
    for mode in df_wide.columns:
        plt.plot(df_wide.index, df_wide[mode], marker="o", label=mode)

    plt.xlabel("Quarter")
    plt.ylabel(ylabel)
    plt.title(title)
    plt.xticks(rotation=45, ha="right")
    plt.legend()
    plt.tight_layout()
    plt.savefig(out_path, dpi=300)
    plt.close()
    print(f"[INFO] 已保存图像: {out_path}")


# ====================== 主流程 ======================

def main(fetch_created: bool):
    ensure_dir(OUTPUT_DIR)

    # ---------- 1. 读入数据 ----------
    if not os.path.exists(INPUT_LLM_UPDATED):
        raise FileNotFoundError(f"未找到 {INPUT_LLM_UPDATED}")
    if not os.path.exists(INPUT_LOADMODE_COMPARE):
        raise FileNotFoundError(f"未找到 {INPUT_LOADMODE_COMPARE}")

    df_llm = pd.read_csv(INPUT_LLM_UPDATED)
    df_cmp = pd.read_csv(INPUT_LOADMODE_COMPARE)

    # sanity check
    required_cmp_cols = {"full_name", "mode_rule", "mode_llm"}
    missing = required_cmp_cols - set(df_cmp.columns)
    if missing:
        raise RuntimeError(f"loadmode_compare_summary.csv 缺少必要列: {missing}")

    if "full_name" not in df_llm.columns:
        raise RuntimeError("final_repos_llm_updated.csv 中缺少 full_name 列")

    # ---------- 1.5 可选：通过 GitHub API 补 created_at ----------
    df_llm = maybe_fetch_and_update_created_at(df_llm, fetch_created=fetch_created)

    # ---------- 2. 计算“最终加载方式” ----------
    df_cmp["final_modes"] = df_cmp.apply(choose_final_modes, axis=1)

    # 展开为长表：一行 = 仓库 × 单一模式
    repo_mode = df_cmp[["full_name", "final_modes"]].explode("final_modes")
    repo_mode = repo_mode.dropna(subset=["final_modes"])
    repo_mode = repo_mode.rename(columns={"final_modes": "mode"})

    # ---------- 3. 四种模式出现次数统计 ----------
    mode_counts = (
        repo_mode["mode"]
        .value_counts()
        .reindex(ALLOWED_MODES, fill_value=0)
    )

    counts_txt = os.path.join(
        OUTPUT_DIR, "RQ2_loadmode_counts_llm_priority.txt"
    )
    with open(counts_txt, "w", encoding="utf-8") as f:
        for mode, cnt in mode_counts.items():
            f.write(f"{mode}\t{cnt}\n")
    print(f"[INFO] 加载模式计数已写入: {counts_txt}")

    # ---------- 4. 合并时间列 ----------
    # 用于“模式首次出现季度”的时间列：
    # 优先 first_seen，其次 pushed_at，再其次 updated_at。
    time_col = None
    for cand in ["first_seen", "pushed_at", "updated_at"]:
        if cand in df_llm.columns:
            time_col = cand
            break

    if time_col is None:
        raise RuntimeError(
            "final_repos_llm_updated.csv 中未发现时间列 "
            "(first_seen / pushed_at / updated_at)，无法按季度画趋势图。"
        )

    df_time = df_llm[["full_name", time_col]].copy()
    df_time[time_col] = pd.to_datetime(df_time[time_col], errors="coerce", utc=True)

    # 合并到 repo_mode
    merged = pd.merge(repo_mode, df_time, on="full_name", how="left")
    merged = merged.dropna(subset=[time_col])

    # 计算季度字符串，如 2023Q1
    merged["mode_quarter"] = merged[time_col].dt.to_period("Q").astype(str)

    # 排序
    quarter_order = sorted(merged["mode_quarter"].unique())
    merged["mode_quarter"] = pd.Categorical(
        merged["mode_quarter"], categories=quarter_order, ordered=True
    )

    # ---------- 5. 每季度新增的 仓库-模式 数 ----------
    add_per_q = (
        merged.groupby(["mode_quarter", "mode"])
        .size()
        .unstack("mode")
        .reindex(index=quarter_order)
        .reindex(columns=ALLOWED_MODES, fill_value=0)
        .fillna(0)
    )

    # 5.1 累计趋势
    cumulative = add_per_q.cumsum()

    out_cum = os.path.join(
        OUTPUT_DIR, "RQ3_overall_cumulative_llm_priority.png"
    )
    plot_line(
        cumulative,
        title="RQ3: Cumulative evolution of load modes (LLM-priority)",
        ylabel="Repo–mode count (cumulative)",
        out_path=out_cum,
    )

    # 5.2 季度新增
    out_add = os.path.join(
        OUTPUT_DIR, "RQ3_overall_quarterly_add_llm_priority.png"
    )
    plot_line(
        add_per_q,
        title="RQ3: Quarterly additions of load modes (LLM-priority)",
        ylabel="Repo–mode count (new in quarter)",
        out_path=out_add,
    )

    # ---------- 6. 新仓库 vs 旧仓库贡献（需要 created_at） ----------
    if "created_at" in df_llm.columns:
        df_created = df_llm[["full_name", "created_at"]].copy()
        df_created["created_at"] = pd.to_datetime(
            df_created["created_at"], errors="coerce", utc=True
        )
        df_created = df_created.dropna(subset=["created_at"])
        if df_created.empty:
            print(
                "[WARN] 存在 created_at 列，但全部为空，"
                "无法区分新仓库/旧仓库，只生成前两张图。"
            )
            return

        df_created["repo_quarter"] = (
            df_created["created_at"].dt.to_period("Q").astype(str)
        )

        merged2 = pd.merge(
            merged,
            df_created[["full_name", "repo_quarter"]],
            on="full_name",
            how="left",
        ).dropna(subset=["repo_quarter"])

        if merged2.empty:
            print(
                "[WARN] 依据 created_at 匹配不到任何仓库，"
                "无法划分新仓库/旧仓库，只生成前两张图。"
            )
            return

        merged2["is_new_repo_mode"] = (
            merged2["mode_quarter"] == merged2["repo_quarter"]
        )

        new_df = merged2[merged2["is_new_repo_mode"]]
        old_df = merged2[~merged2["is_new_repo_mode"]]

        new_per_q = (
            new_df.groupby(["mode_quarter", "mode"])
            .size()
            .unstack("mode")
            .reindex(index=quarter_order)
            .reindex(columns=ALLOWED_MODES, fill_value=0)
            .fillna(0)
        )

        old_per_q = (
            old_df.groupby(["mode_quarter", "mode"])
            .size()
            .unstack("mode")
            .reindex(index=quarter_order)
            .reindex(columns=ALLOWED_MODES, fill_value=0)
            .fillna(0)
        )

        out_new = os.path.join(
            OUTPUT_DIR, "RQ3_new_repo_contrib_llm_priority.png"
        )
        plot_line(
            new_per_q,
            title="RQ3: New repositories' contributions (LLM-priority)",
            ylabel="Repo–mode count from new repos",
            out_path=out_new,
        )

        out_old = os.path.join(
            OUTPUT_DIR, "RQ3_old_repo_newmode_contrib_llm_priority.png"
        )
        plot_line(
            old_per_q,
            title="RQ3: Existing repos adding new load modes (LLM-priority)",
            ylabel="Repo–mode count from existing repos",
            out_path=out_old,
        )
    else:
        print(
            "[WARN] final_repos_llm_updated.csv 中不存在 created_at 列，"
            "无法区分“新仓库贡献 / 旧仓库扩展”。\n"
            "      已生成前两张图（累计趋势 + 季度新增），"
            "若需要后两张图，请使用 --fetch-created 或在 CSV 中补充 created_at。"
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--fetch-created",
        action="store_true",
        help="在画图前通过 GitHub API 收集缺失的 created_at，并写回 final_repos_llm_updated.csv",
    )
    args = parser.parse_args()
    main(fetch_created=args.fetch_created)
