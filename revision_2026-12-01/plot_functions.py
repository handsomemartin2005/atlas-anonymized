"""Rebuild the eight-role manuscript heatmap from the repository-level audit."""
import csv
from pathlib import Path

import matplotlib.pyplot as plt


ROOT = Path(__file__).resolve().parent
ROLES = {
    "Text": "Text Generation",
    "Trans.": "Translation, Summarization & Information Extraction",
    "Train": "Training, Fine-tuning & Distillation",
    "Infer.": "Inference Service & Acceleration",
    "Agent": "Agent, Automation & Tool Use",
    "Retr.": "Retrieval & Vector Embedding",
    "ImgRec": "Image Recognition / Detection",
    "ImgGen": "Image Generation / Editing",
}
LANGUAGES = ("Python", "Java", "C++")


def main():
    with (ROOT / "results/language_function_counts.csv").open(encoding="utf-8-sig") as source:
        rows = {(row["language"], row["function"]): row for row in csv.DictReader(source)}
    figure_rows = []
    for language in LANGUAGES:
        for short, role in ROLES.items():
            record = rows[language, role]
            figure_rows.append(dict(language=language, role=role, figure_label=short,
                                    repositories=int(record["repositories"]),
                                    denominator=int(record["language_repository_denominator"])))
    with (ROOT / "results/figure3_source.csv").open("w", encoding="utf-8-sig", newline="") as target:
        writer = csv.DictWriter(target, fieldnames=list(figure_rows[0]))
        writer.writeheader()
        writer.writerows(figure_rows)
    values = [[int(rows[language, role]["repositories"]) for role in ROLES.values()]
              for language in LANGUAGES]
    fig, ax = plt.subplots(figsize=(7.2, 1.7), layout="constrained")
    heatmap = ax.imshow(values, cmap="Blues", vmin=0, aspect="auto")
    ax.set_xticks(range(len(ROLES)), ROLES)
    ax.set_yticks(range(len(LANGUAGES)), [
        f"{language} ({rows[language, ROLES['Text']]['language_repository_denominator']})"
        for language in LANGUAGES
    ])
    for i, values_in_row in enumerate(values):
        for j, value in enumerate(values_in_row):
            ax.text(j, i, str(value), ha="center", va="center",
                    color="white" if value > 450 else "#12283a")
    ax.tick_params(length=0)
    fig.colorbar(heatmap, ax=ax, label="Repositories", shrink=.94, pad=.025)
    fig.savefig(ROOT / "manuscript/Figures/figure3_recomputed.pdf")
    plt.close(fig)


if __name__ == "__main__":
    main()

