# -*- coding: utf-8 -*-

from pathlib import Path
import matplotlib.pyplot as plt
import numpy as np

FONT_FAMILY = "Times New Roman"
FONT_WEIGHT = "bold"

plt.rcParams["font.family"] = FONT_FAMILY
plt.rcParams["font.weight"] = FONT_WEIGHT

# =========================
# 输出路径
# =========================
OUTPUT_DIR = Path(r"E:\pycharm\atlas\draw_out")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
OUTPUT_FILE = OUTPUT_DIR / "language_pie_llm_related.png"

# =========================
# 和左图统一的参数
# =========================
FIGSIZE = (8.5, 6.5)
DPI = 600
RADIUS = 0.88
X_LIM = (-2.25, 2.25)
Y_LIM = (-1.55, 1.55)


def autopct_percent_only(pct):
    return f"{pct:.1f}%"


def point_on_wedge_midline(wedge, ratio=1.0, radius=1.0):
    """
    在扇区中线方向上取一点
    ratio: 相对半径比例
    radius: 饼图实际半径
    """
    theta = np.deg2rad((wedge.theta1 + wedge.theta2) / 2.0)
    rr = radius * ratio
    return rr * np.cos(theta), rr * np.sin(theta)


def draw_pie():
    labels = ["Python (939)", "Java (55)", "C/C++ (42)"]
    sizes = [939, 55, 42]
    colors = ["#4C78A8", "#F58518", "#54A24B"]

    fig, ax = plt.subplots(figsize=FIGSIZE, dpi=DPI)

    wedges, _, autotexts = ax.pie(
        sizes,
        labels=None,   # 外部标签手工放
        colors=colors,
        autopct=autopct_percent_only,
        startangle=90,
        counterclock=False,
        radius=RADIUS,
        wedgeprops=dict(edgecolor="white", linewidth=1.2),
        textprops=dict(fontsize=18, fontfamily=FONT_FAMILY, fontweight=FONT_WEIGHT),
        pctdistance=0.75,
    )

    # =========================
    # 内部百分比位置单独调，避免顶部重叠
    # =========================
    # Python：更大一点，靠里一些
    autotexts[0].set_fontsize(24)
    autotexts[0].set_fontfamily(FONT_FAMILY)
    autotexts[0].set_fontweight(FONT_WEIGHT)
    autotexts[0].set_position(point_on_wedge_midline(wedges[0], ratio=0.60, radius=RADIUS))

    # Java：往左下放一点
    autotexts[1].set_fontsize(20)
    autotexts[1].set_fontfamily(FONT_FAMILY)
    autotexts[1].set_fontweight(FONT_WEIGHT)
    autotexts[1].set_position(point_on_wedge_midline(wedges[1], ratio=0.70, radius=RADIUS))

    # C/C++：往右上放一点
    autotexts[2].set_fontsize(18)
    autotexts[2].set_fontfamily(FONT_FAMILY)
    autotexts[2].set_fontweight(FONT_WEIGHT)
    autotexts[2].set_position(point_on_wedge_midline(wedges[2], ratio=0.84, radius=RADIUS))

    # =========================
    # 手工外部标签
    # =========================
    # Python 不用引线
    ax.text(0.50, -1.02, "Python (939)", ha="left", va="center", fontsize=23, fontfamily=FONT_FAMILY, fontweight=FONT_WEIGHT)

    # Java 引线
    java_xy = point_on_wedge_midline(wedges[1], ratio=1.00, radius=RADIUS)
    ax.annotate(
        "Java (55)",
        xy=java_xy,
        xytext=(-0.58, 1.10),
        ha="right",
        va="center",
        fontsize=22,
        fontfamily=FONT_FAMILY,
        fontweight=FONT_WEIGHT,
        arrowprops=dict(
            arrowstyle="-",
            lw=1.4,
            color="black",
            connectionstyle="arc3,rad=0.0",
        ),
    )

    # C/C++ 引线
    cpp_xy = point_on_wedge_midline(wedges[2], ratio=1.00, radius=RADIUS)
    ax.annotate(
        "C/C++ (42)",
        xy=cpp_xy,
        xytext=(0.02, 1.16),
        ha="center",
        va="center",
        fontsize=22,
        fontfamily=FONT_FAMILY,
        fontweight=FONT_WEIGHT,
        arrowprops=dict(
            arrowstyle="-",
            lw=1.4,
            color="black",
            connectionstyle="arc3,rad=0.0",
        ),
    )

    ax.axis("equal")
    ax.set_xlim(X_LIM)
    ax.set_ylim(Y_LIM)
    ax.set_xticks([])
    ax.set_yticks([])

    plt.subplots_adjust(left=0.04, right=0.96, top=0.95, bottom=0.08)
    plt.savefig(OUTPUT_FILE, facecolor="white")
    plt.show()

    print(f"[OK] 已保存到：{OUTPUT_FILE}")


if __name__ == "__main__":
    draw_pie()
