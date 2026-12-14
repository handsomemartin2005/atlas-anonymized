"""Render the submitted ATLAS chart designs from the December observation tables."""
from collections import Counter
from datetime import date
from pathlib import Path

import matplotlib as mpl
mpl.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.colors import ListedColormap
from matplotlib.font_manager import FontProperties, findfont
from matplotlib.patches import Wedge
import numpy as np

from refresh_results import ROOT, labs, read, write

DPI = 300
LANGUAGES = ("Python", "Java", "C++")
LANG_COLORS = ("#68A8C0", "#DEB956", "#7C9559")
MODES = ("bundled_model_runtime", "cloud_api", "separate_model_runtime", "configurable_backend")
MODE_NAMES = ("Bundled Model Runtime", "Cloud-based API", "Separate Model Runtime", "Configurable Backend")
MODE_COLORS = ("#5878B0", "#7C9559", "#68A8C0", "#DEB956")
ROLE_NAMES = ("Text", "Trans.", "Train", "Infer", "Agent", "Retr.", "ImgRec", "ImgGen")
ROLES = ("text_generation", "translation_summarization_extraction", "training_finetuning_distillation",
         "inference_serving_acceleration", "agent_automation_tool_use", "retrieval_and_embedding",
         "image_recognition_detection", "image_generation_editing")
VENDOR_NAMES = dict(openai="OpenAI", anthropic="Anthropic", google_gemini="Gemini", amazon_bedrock="Bedrock",
                    deepseek="DeepSeek", cohere="Cohere", mistral="Mistral", perplexity="Perplexity")
VENDOR_COLORS = dict(openai="#5878B0", anthropic="#6FAAC0", google_gemini="#86BED0", amazon_bedrock="#7C9559",
                     deepseek="#9CAF83", cohere="#B9C98A", mistral="#DEB956", perplexity="#E8D184")


def points(pixels):
    return pixels * 72 / DPI


def canvas(width, height, bounds):
    # Reference image pixels, measured from the upper left of the submitted panels.
    left, top, right, bottom = bounds
    # Agg truncates fractional pixel sizes. Round the dimensions upward by one floating-point step.
    inches = np.nextafter(np.array([width, height]) / DPI, np.inf)
    fig = plt.figure(figsize=inches, dpi=DPI)
    ax = fig.add_axes([left / width, 1 - bottom / height, (right-left)/width, (bottom-top)/height])
    return fig, ax


def save(fig, stem):
    fig.savefig(ROOT / "Figures" / (stem + ".pdf"), metadata={"CreationDate": None, "ModDate": None})
    fig.savefig(ROOT / "Figures" / (stem + ".png"), dpi=DPI)
    plt.close(fig)


def pies():
    eligible = {r["language"]: int(r["eligible"]) for r in read("screening_by_language.csv")}
    cohort = Counter(r["language"] for r in read("cohort_attributes.csv"))
    for counts, cohort_panel, stem in ((eligible, False, "RQ2_all_repo_pies"), (cohort, True, "RQ2_llm_repo_pies")):
        fig, ax = canvas(1833, 1020, (0, 0, 1833, 1020))
        ax.set(xlim=(0, 1833), ylim=(0, 1020), aspect="equal")
        ax.axis("off")
        cx, cy, radius = (948 if cohort_panel else 853), 501, 415
        total = sum(counts[name] for name in LANGUAGES)
        # Left pie ends the Python segment at six o'clock. The right starts at eleven o'clock.
        angle = 118 if cohort_panel else 270 + 360 * counts["Python"] / total
        for i, (language, color) in enumerate(zip(LANGUAGES, LANG_COLORS)):
            count = counts[language]
            fraction = count / total
            end = angle - 360 * fraction
            mid = np.deg2rad((angle + end) / 2)
            dx, dy = np.cos(mid), np.sin(mid)
            ax.add_patch(Wedge((cx, cy), radius, end, angle, facecolor=color, edgecolor="white",
                               linewidth=points(6), joinstyle="round"))
            name = "C/C++" if language == "C++" else language
            label = f"{name} ({count:,})"
            distance = .57 * radius
            if cohort_panel:
                # Stagger the two small-slice labels along their own radii, as in the submission.
                distance = radius * (.57, .46, .86)[i]
            ax.text(cx+distance*dx, cy+distance*dy, f"{fraction:.1%}\n({count:,})",
                    ha="center", va="center", fontsize=points(59), linespacing=1.2)
            x, y = cx + 1.18*radius*dx, cy + 1.18*radius*dy
            if cohort_panel:
                x, y = ((1250, 174), (660, 793), (730, 912))[i]
            elif language == "C++":
                x += 37
            ax.text(x, y, label, ha="left" if i == 0 else "right", va="center", fontsize=points(64))
            angle = end
        save(fig, stem)


def functions_heatmap(attributes):
    counts = {(r["group"], r["label"]): int(r["all_files"]) for r in attributes if r["attribute"] == "function"}
    cells = np.array([[counts[lang, role] for role in ROLES] for lang in LANGUAGES])
    colors = Path(__file__).with_name("heatmap_palette.txt").read_text().splitlines()
    fig, ax = canvas(3874, 842, (332, 39, 3600, 708))
    im = ax.imshow(cells, cmap=ListedColormap(colors), vmin=0, vmax=cells.max(), aspect="auto",
                   interpolation="nearest")
    ax.set_xticks(range(8), ROLE_NAMES, fontsize=points(79))
    ax.set_yticks(range(3), LANGUAGES, fontsize=points(101))
    ax.tick_params(length=points(27), width=points(6), pad=points(15))
    for (row, col), value in np.ndenumerate(cells):
        color = "white" if value >= .56*cells.max() else "black"
        ax.text(col, row, str(value), ha="center", va="center", color=color, fontsize=points(99))
    cax = fig.add_axes([3640/3874, 1-708/842, 33/3874, 669/842])
    # Keep four-digit ticks inside the same narrow right margin.
    fig.colorbar(im, cax=cax, ticks=[250, 500, 750, 1000], format=lambda v, _: "1k" if v == 1000 else f"{v:.0f}")
    cax.tick_params(labelsize=points(84), length=points(26), pad=points(14), width=points(6))
    for axes in [ax, cax]:
        for spine in axes.spines.values():
            spine.set_linewidth(points(6))
    save(fig, "RQ2_language_functions")


def suppliers(attributes):
    data = sorted((r for r in attributes if r["attribute"] == "supplier" and r["group"] == "All"),
                  key=lambda r: -int(r["all_files"]))
    fig, ax = canvas(3622, 1743, (478, 29, 3590, 1453))
    values = [int(r["all_files"]) for r in data]
    ax.barh(range(len(data)), values, color=[VENDOR_COLORS[r["label"]] for r in data],
            height=.60, edgecolor="white", linewidth=points(5))
    ax.set_yticks(range(len(data)), [VENDOR_NAMES[r["label"]] for r in data])
    ax.set(ylim=(7.69, -.69), xlim=(0, max(values)*1.12))
    ax.set_xticks(np.arange(0, max(values)*1.12, 50))
    ax.set_xlabel("Number of Repositories", fontsize=points(107), labelpad=points(29))
    ax.tick_params(labelsize=points(99), length=points(30), width=points(8), pad=points(16))
    for i, value in enumerate(values):
        ax.text(value+max(values)*.012, i, str(value), va="center", fontsize=points(99),
                bbox=dict(facecolor="white", edgecolor="none", pad=0))
    ax.grid(axis="x", color="#ebebeb", linewidth=points(6))
    ax.set_axisbelow(True)
    for spine in ax.spines.values():
        spine.set_linewidth(points(8))
    save(fig, "RQ3_vendors_top")


def quarter(value):
    stamp = date.fromisoformat(value[:10])
    return f"{stamp.year}-Q{(stamp.month-1)//3+1}"


def quarter_counts():
    latest = {}
    for row in sorted(read("rq4_timepoints.csv"), key=lambda r: r["date"]):
        latest[quarter(row["date"])] = row
    created = {r["repo_id"]: quarter(r["created_at"]) for r in read("repository_screening.csv")}
    first = {}
    for row in read("historical_repo_observations.csv"):
        if row["state"] == "observed":
            for mode in labs(row["load"]):
                pair = (row["repo_id"], mode)
                first[pair] = min(first.get(pair, row["date"]), row["date"])
    additions, new = Counter(), Counter()
    for (repo, mode), first_date in first.items():
        q = quarter(first_date)
        additions[q, mode] += 1
        new[q, mode] += created[repo] == q
    cumulative = Counter()
    records = []
    for q in latest:
        for mode in MODES:
            n = additions[q, mode]
            cumulative[mode] += n
            records.append(dict(quarter=q, cutoff=latest[q]["date"], mode=mode, added=n, cumulative=cumulative[mode],
                                new_repo=new[q, mode], existing_repo=n-new[q, mode]))
    assert sum(cumulative.values()) == len(first)
    write("rq4_quarterly_first_observations.csv", records)
    totals = {"ModePairTotal": sum(cumulative.values()), "ModePairNew": sum(new.values()),
              "ModePairExisting": len(first)-sum(new.values())}
    macros = [rf"\newcommand{{\{name}}}{{{n:,}}}" for name, n in totals.items()]
    (ROOT / "Tex/mode_pair_numbers.tex").write_text("\n".join(macros)+"\n", encoding="utf-8")
    return latest, records


def quarterly_axes(ax, quarters, ylabel, label_size):
    xs = np.arange(len(quarters))
    ax.set_xticks(xs, quarters, rotation=30, ha="right", rotation_mode="anchor")
    ax.tick_params(axis="both", labelsize=points(label_size), length=points(15), width=points(4),
                   pad=points(10))
    ax.set_ylabel(ylabel, fontweight="bold", fontsize=points(label_size*1.20), labelpad=points(16))
    ax.set_axisbelow(True)
    ax.grid(axis="y", color="#e9e9e9", linewidth=points(3))
    for spine in ax.spines.values():
        spine.set_linewidth(points(5))
    return xs


def deployment(latest, records):
    rows = {mode: [r for r in records if r["mode"] == mode] for mode in MODES}
    fig, ax = canvas(2796, 981, (214, 25, 2756, 739))
    xs = quarterly_axes(ax, list(latest), "Cumulative Repositories", 46)
    bottom = np.zeros(len(xs))
    for mode, label, color in zip(MODES, MODE_NAMES, MODE_COLORS):
        heights = [r["cumulative"] for r in rows[mode]]
        ax.bar(xs, heights, width=.69, bottom=bottom, color=color, alpha=.78, label=label,
               edgecolor="white", linewidth=points(1.5))
        bottom += heights
    ax.legend(ncol=4, loc="lower center", bbox_to_anchor=(.49,-.345), fontsize=points(48),
              columnspacing=2, handlelength=2, borderpad=.35)
    save(fig, "RQ4_loadmode_cumulative_repositories")

    fig, ax = canvas(2617, 1191, (215, 52, 2570, 888))
    xs = quarterly_axes(ax, list(latest), "Quarterly Repository Additions", 46)
    prior = np.array([sum(r["existing_repo"] for r in records if r["quarter"] == q) for q in latest])
    new = [sum(r["new_repo"] for r in records if r["quarter"] == q) for q in latest]
    older = ax.bar(xs, prior, .72, facecolor="#efefef", edgecolor="#bcbcbc", hatch="//", linewidth=points(2.2))
    younger = ax.bar(xs, new, .72, bottom=prior, facecolor="#f9f9f9", edgecolor="#777777", linewidth=points(2.2))
    lines = []
    for mode, label, color in zip(MODES, MODE_NAMES, MODE_COLORS):
        line, = ax.plot(xs, [r["added"] for r in rows[mode]], "o-", color=color, label=label,
                        lw=points(9), ms=points(20))
        lines.append(line)
    ax.set_ylim(bottom=0)
    ax.legend([*lines, older, younger], [*MODE_NAMES, "Existing Repositories", "New Repositories"],
              ncol=3, loc="lower center", bbox_to_anchor=(.49, -.375), fontsize=points(47),
              handlelength=2.2, columnspacing=1.9, borderpad=.32, labelspacing=.28)
    save(fig, "RQ4_loadmode_quarterly_repository_additions")


def concentration(latest):
    fig, ax = canvas(1626, 561, (124, 24, 1597, 459))
    quarters = list(latest)
    xs = np.arange(len(quarters))
    ys = [float(r["hhi"]) if r["hhi"] else np.nan for r in latest.values()]
    ax.plot(xs, ys, "o-", color="#1f77b4", lw=points(6), ms=points(19), label="Herfindahl-Hirschman Index")
    ax.set_xticks(xs, [q.replace("-", "") for q in quarters], rotation=30, ha="right", rotation_mode="anchor")
    ax.set_yticks([.4,.6,.8,1.0])
    ax.set_ylabel("Index value", fontsize=points(34), fontweight="bold", labelpad=points(12))
    ax.tick_params(labelsize=points(32), length=points(10), width=points(3.3), pad=points(7))
    for label in ax.get_xticklabels() + ax.get_yticklabels():
        label.set_fontweight("bold")
    ax.legend(loc="upper right", prop={"weight":"bold","size":points(32)}, framealpha=1, borderpad=.32,
              handlelength=2.0, handletextpad=.7)
    ax.grid(axis="y", color="#e3e3e3", linewidth=points(2.2))
    for spine in ax.spines.values():
        spine.set_linewidth(points(3.3))
    save(fig, "RQ4_qtr_metrics_trend_cumulative")


if __name__ == "__main__":
    findfont(FontProperties(family="Times New Roman"), fallback_to_default=False)
    mpl.rcParams.update({"font.family":"Times New Roman", "pdf.fonttype":42, "hatch.linewidth":points(3)})
    pies()
    attributes = read("rq2_rq3_attributes.csv")
    functions_heatmap(attributes)
    suppliers(attributes)
    latest, records = quarter_counts()
    deployment(latest, records)
    concentration(latest)
