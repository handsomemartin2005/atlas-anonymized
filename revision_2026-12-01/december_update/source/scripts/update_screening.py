"""Regenerate the December figure, results table, and manuscript numbers."""
import argparse
from collections import Counter
import csv
from pathlib import Path
import sys

import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter

ROOT = Path(__file__).resolve().parents[1]
LANGUAGES = ("Python", "Java", "C++")
SHORT_TERMS = {"yi", "rag", "phi"}
FIELDS = ("eligible", "readme_present", "readme_hits", "other_term_hits",
          "short_only", "metadata_extra", "extended_hits", "bounded_hits", "short_retained")


def summarize():
    counters = {language: Counter() for language in LANGUAGES}
    with (ROOT / "Data/readme_boundary_by_repo.csv").open(encoding="utf-8", newline="") as source:
        boundaries = {r["repo_id"]: r for r in csv.DictReader(source)}
    seen = set()
    with (ROOT / "Data/repository_screening.csv").open(encoding="utf-8-sig", newline="") as source:
        for row in csv.DictReader(source):
            key = row["repo_id"]
            if key in seen:
                raise ValueError(f"Repeated GitHub repository ID {key}")
            seen.add(key)
            boundary = boundaries[key]
            assert boundary["snapshot_sha"] == row["snapshot_sha"] and boundary["original_keywords"] == row["readme_keywords"]
            count = counters[row["query_language"]]
            keywords = set(filter(None, row["readme_keywords"].split("|")))
            hit = row["readme_screen"] == "candidate"
            extended = row["release_screen"] == "candidate"
            if (row["readme_status"] not in ("fetched", "absent") or
                    row["readme_screen"] not in ("candidate", "negative") or
                    row["release_screen"] not in ("candidate", "negative") or
                    bool(keywords) != hit or (hit and not extended)):
                raise ValueError(f"Unresolved or inconsistent screen for {key}")
            count.update(eligible=1, readme_present=int(row["readme_status"] == "fetched"),
                         readme_hits=int(hit), other_term_hits=int(bool(keywords - SHORT_TERMS)),
                         short_only=int(hit and keywords <= SHORT_TERMS),
                         bounded_hits=int(boundary["boundary_screen"]),
                         short_retained=int(boundary["short_only"] == "1" and boundary["boundary_screen"] == "1"),
                         metadata_extra=int(extended and not hit), extended_hits=int(extended))
    assert seen == boundaries.keys()
    totals = sum(counters.values(), Counter())
    rows = []
    for language, count in [*counters.items(), ("Total", totals)]:
        assert count["short_only"] + count["other_term_hits"] == count["readme_hits"]
        assert count["readme_hits"] + count["metadata_extra"] == count["extended_hits"]
        assert count["bounded_hits"] == count["other_term_hits"] + count["short_retained"]
        rows.append(dict(language=language, **{key: count[key] for key in FIELDS},
                         readme_pct=100 * count["readme_hits"] / count["eligible"],
                         bounded_pct=100 * count["bounded_hits"] / count["eligible"],
                         short_pct_of_hits=100 * count["short_only"] / count["readme_hits"]))
    return rows


def export_numbers(rows):
    with (ROOT / "Data/screening_by_language.csv").open("w", encoding="utf-8", newline="") as dest:
        writer = csv.DictWriter(dest, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    total = rows[-1]
    macros = {"ScreenTotal": total["eligible"], "ScreenReadmes": total["readme_present"],
              "ScreenMissing": total["eligible"] - total["readme_present"],
              "ScreenReadmeHits": total["readme_hits"], "ScreenShortHits": total["short_only"],
              "ScreenExtra": total["metadata_extra"], "ScreenExtended": total["extended_hits"],
              "BoundTotal": total["bounded_hits"], "BoundShort": total["short_retained"],
              "BoundLost": total["short_only"] - total["short_retained"]}
    tex = [rf"\newcommand{{\{key}}}{{{value:,}}}" for key, value in macros.items()]
    tex += [rf"\newcommand{{\BoundPct}}{{{total['bounded_pct']:.1f}\%}}",
            rf"\newcommand{{\ScreenReadmePct}}{{{total['readme_pct']:.1f}\%}}",
            rf"\newcommand{{\ScreenShortPct}}{{{total['short_pct_of_hits']:.1f}\%}}"]
    (ROOT / "Tex/screening_numbers.tex").write_text("\n".join(tex) + "\n", encoding="utf-8")
    table = [r"\begin{table}[tb]", r"\centering\small",
             r"\caption{Repository counts by GitHub search language on 1 December 2026. Metadata-only hits are additional candidates identified from the repository name or topics.}",
             r"\label{tab:dec-screening}", r"\begin{tabular}{lrrrrr}", r"\toprule",
             r"Language & Eligible & With README & README hits & Metadata-only & Combined \\",
             r"\midrule"]
    for row in rows:
        if row["language"] == "Total":
            table.append(r"\midrule")
        cells = [row["language"]] + [f"{row[f]:,}" for f in
                                     ("eligible", "readme_present", "readme_hits", "metadata_extra", "extended_hits")]
        table.append(" & ".join(cells) + r" \\")
    table += [r"\bottomrule", r"\end{tabular}", r"\end{table}"]
    (ROOT / "Tables/december_screening.tex").write_text("\n".join(table) + "\n", encoding="utf-8")


def plot(rows, qa_tools=None, qa_out=None):
    mpl.rcParams.update({"font.family": "sans-serif", "font.sans-serif": ["Arial", "DejaVu Sans"],
                         "font.size": 8, "pdf.fonttype": 42, "svg.fonttype": "none",
                         "axes.spines.right": False, "axes.spines.top": False,
                         "axes.spines.left": False, "axes.linewidth": .55})
    fig, axes = plt.subplots(1, 2, figsize=(6.0, 1.95))
    fig.subplots_adjust(left=.105, right=.96, bottom=.24, top=.79, wspace=.37)
    for ax, field, title, color in zip(axes,
            ("readme_pct", "bounded_pct"),
            ("a   Original substring screen", "b   Boundaries on yi, rag, and phi"),
            ("#256777", "#A15A29")):
        values = [row[field] for row in rows[:-1]]
        ax.barh(range(3), values, height=.45, color=color)
        ax.set(xlim=(0, 100), ylim=(2.55, -.55), yticks=range(3), yticklabels=LANGUAGES,
               xticks=(0, 25, 50, 75, 100))
        ax.xaxis.set_major_formatter(PercentFormatter(xmax=100, decimals=0))
        ax.tick_params(axis="y", length=0, pad=4)
        ax.tick_params(axis="x", length=2.4, pad=3, labelsize=7.5)
        ax.set_title(title, loc="left", fontsize=8.3, fontweight="bold", pad=6)
        ax.set_xlabel("Share of eligible repositories", labelpad=4)
        for i, value in enumerate(values):
            ax.text(value + 1.8, i, f"{value:.1f}%", ha="left", va="center", fontsize=8)
    fig.canvas.draw()
    if qa_tools:
        sys.path.insert(0, str(qa_tools))
        from audit_panel_alignment import require_matplotlib_panel_alignment
        require_matplotlib_panel_alignment(fig, json_out=qa_out / "figure2_alignment.json",
                                           axes=list(axes), panel_ids=["a", "b"])
    fig.savefig(ROOT / "Figures/december_screening.pdf")
    fig.savefig(ROOT / "Figures/december_screening.svg")
    fig.savefig(ROOT / "Figures/december_screening.png", dpi=400)
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--qa-tools", type=Path)
    parser.add_argument("--qa-out", type=Path, default=Path.cwd())
    args = parser.parse_args()
    results = summarize()
    export_numbers(results)
    plot(results, args.qa_tools, args.qa_out)

