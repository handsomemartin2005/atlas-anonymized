# RQ1_language_functions.py
# 语言 × function_tags 热图（英文功能名 + 右下角颜色条 + 加粗数字）

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap, BoundaryNorm
from pathlib import Path

# ================== 字体设置 ==================
plt.rcParams["font.sans-serif"] = ["SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False

# ================== 路径 ==================
input_file = Path(r"E:/pycharm/atlas/legacy/final_repos_functions.csv")
output_file = Path(r"E:/pycharm/atlas/draw_out/RQ1_language×functions.png")

# ================== 中文 → 英文 功能标签映射 ==================
cn2en = {
    "对话/文本生成": "Dialogue / Text Generation",
    "翻译/摘要/信息抽取": "Translation / Summarization / Information Extraction",
    "训练/微调/蒸馏": "Training / Fine-Tuning / Distillation",
    "推理服务/加速": "Inference Service / Acceleration",
    "Agent/自动化/工具调用": "Agents / Automation / Tool Use",
    "检索/向量嵌入": "Retrieval / Embedding",
    "图像识别/检测": "Image Recognition / Detection",
    "图像生成/编辑": "Image Generation / Editing",
    "网络流量分析/日志": "Network Traffic Analysis / Logging",
    "推荐/搜索/排序": "Recommendation / Search / Ranking",
    "文档解析/OCR/表格抽取": "Document Parsing / OCR / Table Extraction",
    "语音识别(ASR)/说话人": "Speech Recognition (ASR) / Speaker",
    "语音合成/语音生成(TTS)": "Speech Synthesis / TTS",
    "网页抓取/清洗": "Web Scraping / Cleaning",
    "安全/审核/过滤": "Safety / Moderation / Filtering",
    "视频分析/增强": "Video Analysis / Enhancement",
    "语音降噪/音频处理": "Audio Processing / Voice Control",
}

# ================== 读取与处理 ==================
df = pd.read_csv(input_file)

df = df[["language", "function_tags"]].copy()
df = df[~df["language"].isna()]

df["function_tags"] = df["function_tags"].fillna("").astype(str)
df["function_tags"] = df["function_tags"].str.split(";")
df = df.explode("function_tags")
df["function_tags"] = df["function_tags"].str.strip()
df = df[df["function_tags"] != ""]

# 映射到英文标签（CSV 里已经是英文的保持不变）
df["function_tags_en"] = df["function_tags"].map(cn2en).fillna(df["function_tags"])

# ================== 交叉表 ==================
crosstab = pd.crosstab(df["language"], df["function_tags_en"]).astype(int)

lang_order = crosstab.sum(axis=1).sort_values(ascending=False).index
func_order = crosstab.sum(axis=0).sort_values(ascending=False).index
crosstab = crosstab.loc[lang_order, func_order]

# ================== 色板 + 分段 ==================
cmap = ListedColormap([
    "#F6E27F",
    "#C7E9A9",
    "#74C7B8",
    "#58A9D1",
    "#4A7BB7",
    "#6C5FA0",
    "#9B82C5",
])

bounds = [0, 1, 2, 5, 10, 20, 40, 80]
norm = BoundaryNorm(bounds, cmap.N, clip=True)

# ================== 图像尺寸 ==================
# 功能多 → 宽一点，但设个上限防止过长
fig_w = min(0.75 * len(func_order) + 6, 36)
fig_h = 8

fig, ax = plt.subplots(figsize=(fig_w, fig_h), dpi=500)

# 预留右侧和底部空间：右侧给 colorbar，底部给 x 轴标签
plt.subplots_adjust(left=0.08, right=0.88, top=0.95, bottom=0.32)

# ================== 热力图 ==================
im = ax.imshow(crosstab.values, aspect="auto", cmap=cmap, norm=norm)

# X 轴：标签略微倾斜 30°，比 45° 好读不少
ax.set_xticks(range(len(func_order)))
ax.set_xticklabels(func_order, rotation=30, ha="right", fontsize=11)

# Y 轴：语言标签
ax.set_yticks(range(len(lang_order)))
ax.set_yticklabels(lang_order, fontsize=14)

# （可选）标题：需要就取消注释
# ax.set_title("Language × Functional Categories (repo counts)", fontsize=18, pad=16)

# ================== 单元格数字：加粗加大 ==================
vals = crosstab.values
for i in range(vals.shape[0]):
    for j in range(vals.shape[1]):
        ax.text(
            j, i, str(vals[i, j]),
            ha="center", va="center",
            fontsize=12,
            fontweight="bold",
            color="black"
        )

# ================== 右下角颜色条 ==================
# 在图像坐标系中手动开一个小轴：x, y, 宽, 高（0~1 相对值）
# 稍微靠右下：x=0.90 起，宽度 0.02，高度 0.45
cax = fig.add_axes([0.9, 0.18, 0.02, 0.45])

cbar = fig.colorbar(
    im,
    cax=cax,
    orientation="vertical",
    ticks=bounds
)
cbar.set_label("Count (repos × tags)", fontsize=12)
cbar.ax.tick_params(labelsize=10)

# ================== 保存 ==================
output_file.parent.mkdir(parents=True, exist_ok=True)
plt.savefig(output_file, dpi=500, bbox_inches="tight")
plt.close()

print(f"[DONE] High-resolution heatmap saved to: {output_file}")
