# -*- coding: utf-8 -*-

from pathlib import Path
import matplotlib.pyplot as plt

labels = ["Python (7264)", "Java (1969)", "C/C++ (3758)"]
sizes = [7264, 1969, 3758]
colors = ["#4C78A8", "#F58518", "#54A24B"]
FONT_FAMILY = "Times New Roman"
FONT_WEIGHT = "bold"

plt.rcParams["font.family"] = FONT_FAMILY
plt.rcParams["font.weight"] = FONT_WEIGHT

# =========================
# 输出路径
# =========================
OUTPUT_DIR = Path(r"E:\pycharm\atlas\draw_out")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
OUTPUT_FILE = OUTPUT_DIR / "language_pie_all_repos.png"
EXTRA_OUTPUT_FILE = OUTPUT_DIR / "language_pie_python_java_ccpp_only.png"

# =========================
# 统一参数（两张图保持一致）
# =========================
FIGSIZE = (8.5, 6.5)
DPI = 600
RADIUS = 0.88
X_LIM = (-2.25, 2.25)
Y_LIM = (-1.55, 1.55)


def autopct_with_count(values):
    total = sum(values)

    def inner(pct):
        count = int(round(pct * total / 100.0))
        return f"{pct:.1f}%\n({count})"

    return inner


fig, ax = plt.subplots(figsize=FIGSIZE, dpi=DPI)

wedges, _, autotexts = ax.pie(
    sizes,
    labels=None,   # 外部标签不用默认的，改手工放
    colors=colors,
    autopct=autopct_with_count(sizes),
    startangle=90,
    counterclock=False,
    radius=RADIUS,
    wedgeprops=dict(edgecolor="white", linewidth=1.2),
    textprops=dict(fontsize=20, fontfamily=FONT_FAMILY, fontweight=FONT_WEIGHT),
    pctdistance=0.62,
)

# 内部百分比+数量字号
for t in autotexts:
    t.set_fontsize(20)
    t.set_fontfamily(FONT_FAMILY)
    t.set_fontweight(FONT_WEIGHT)

# 手工放外部标签，避免被截断
ax.text(1, -0.18, "Python (7264)", ha="left", va="center", fontsize=23, fontfamily=FONT_FAMILY, fontweight=FONT_WEIGHT)
ax.text(-1.05, -0.85, "Java (1969)", ha="right", va="center", fontsize=23, fontfamily=FONT_FAMILY, fontweight=FONT_WEIGHT)
ax.text(-1.05, 0.68, "C/C++ (3758)", ha="right", va="center", fontsize=23, fontfamily=FONT_FAMILY, fontweight=FONT_WEIGHT)

ax.axis("equal")
ax.set_xlim(X_LIM)
ax.set_ylim(Y_LIM)
ax.set_xticks([])
ax.set_yticks([])

plt.subplots_adjust(left=0.04, right=0.96, top=0.95, bottom=0.08)
plt.savefig(OUTPUT_FILE, facecolor="white")
plt.savefig(EXTRA_OUTPUT_FILE, facecolor="white")
plt.show()

print(f"[OK] 已保存到：{OUTPUT_FILE}")
