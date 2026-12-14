"""Shared ATLAS styling and dated deployment-pair counts for the second-round figures."""
from collections import Counter
from datetime import date

import matplotlib as mpl
mpl.use("Agg")
from matplotlib import pyplot as plt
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
    ax.set_xticks(xs, [q + ("*" if i == 0 else "†" if i == len(quarters)-1 else "") for i, q in enumerate(quarters)], rotation=30, ha="right", rotation_mode="anchor")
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
    xs = quarterly_axes(ax, list(latest), "Cumulative repository–mode pairs", 43)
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
    xs = quarterly_axes(ax, list(latest), "First-observed pairs per quarter", 43)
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
    ax.legend([*lines, older, younger], [*MODE_NAMES, "Pairs from older repositories", "Pairs from new repositories"],
              ncol=3, loc="lower center", bbox_to_anchor=(.49, -.375), fontsize=points(42),
              handlelength=2.2, columnspacing=1.9, borderpad=.32, labelspacing=.28)
    save(fig, "RQ4_loadmode_quarterly_repository_additions")


