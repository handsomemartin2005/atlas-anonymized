"""
用于看随时间变化，各语言仓库数量变动，按 pushed_at 年份统计
放到RQ1里靠后位置，在仓库数量统计、语言分布之后
"""
import pandas as pd
import matplotlib.pyplot as plt
from pathlib import Path

# ================== 路径配置 ==================
INPUT_CSV = Path(r"E:\pycharm\atlas\legacy\final_repos_llm_updated.csv")
OUTPUT_PNG = Path(r"E:\pycharm\atlas\draw_out\RQ1_language_trend.png")

# ================== 读取数据 ==================
df = pd.read_csv(INPUT_CSV)

# 只保留需要的列
df = df[["language", "pushed_at"]].copy()
df = df.dropna(subset=["language", "pushed_at"])

# 解析 pushed_at 为日期，提取年份
df["pushed_at_dt"] = pd.to_datetime(df["pushed_at"], errors="coerce", utc=True)
df = df.dropna(subset=["pushed_at_dt"])
df["year"] = df["pushed_at_dt"].dt.year

# 可选：只看 2022 之后的（和示例图一致）
df = df[df["year"] >= 2022]

# ================== 统计：按 年份 × 语言 计数 ==================
grouped = (
    df.groupby(["year", "language"])
      .size()
      .reset_index(name="count")
)

trend = grouped.pivot(index="year", columns="language", values="count").fillna(0)

# 只画 Python / Java / C++，按这个顺序，如果某个不存在就自动跳过
target_langs = ["Python", "Java", "C++"]
langs = [lang for lang in target_langs if lang in trend.columns]
trend = trend[langs]

# ================== 画高清图 ==================
plt.rcParams["font.sans-serif"] = ["SimHei", "DejaVu Sans"]  # 中英文都能正常显示
plt.rcParams["axes.unicode_minus"] = False

# 画布放大 + 600 DPI
fig, ax = plt.subplots(figsize=(10, 5), dpi=600)

markers = ["o", "s", "D", "^", "v"]
colors = ["#58A9D1", "#C7E9A9", "#F6E27F"]  # 和前面配色系保持一致一点

for i, lang in enumerate(langs):
    ax.plot(
        trend.index,
        trend[lang],
        marker=markers[i % len(markers)],
        linewidth=2.5,
        markersize=7,
        color=colors[i % len(colors)],
        label=lang,
    )

# 轴 & 标题字体加大
#ax.set_title("RQ1: Language trend over time (by last push year)", fontsize=18, pad=16)
ax.set_xlabel("Year", fontsize=14)
ax.set_ylabel("Repository count", fontsize=14)

# 刻度字体
ax.tick_params(axis="both", labelsize=12)

# 网格
ax.grid(axis="y", linestyle="--", alpha=0.3)

# 图例字体加大
legend = ax.legend(title="language", fontsize=12, title_fontsize=13)
legend.get_frame().set_alpha(0.9)

plt.tight_layout()
OUTPUT_PNG.parent.mkdir(parents=True, exist_ok=True)
plt.savefig(OUTPUT_PNG, dpi=600)  # 再指定一次 600 DPI 避免被覆盖
plt.close()

print(f"[DONE] High-resolution language trend figure saved to: {OUTPUT_PNG}")