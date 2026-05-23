"""Plot paper-style aggregate figures from released and regenerated tables."""

from __future__ import annotations

import argparse
import csv
from collections import Counter
from pathlib import Path


def require_matplotlib():
    try:
        import matplotlib.pyplot as plt
    except ImportError as exc:
        raise RuntimeError("Install matplotlib to create figures: python -m pip install matplotlib") from exc
    return plt


def read_rows(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def plot_bar(counter: Counter[str], title: str, out: Path) -> None:
    plt = require_matplotlib()
    labels = list(counter.keys())
    values = list(counter.values())
    fig, ax = plt.subplots(figsize=(10, 5))
    ax.bar(labels, values, color="#4C78A8")
    ax.set_title(title)
    ax.set_ylabel("Count")
    ax.tick_params(axis="x", labelrotation=30)
    fig.tight_layout()
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=200)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description="Plot RQ figures")
    parser.add_argument("--repos", default="data/final_repos_1036.csv")
    parser.add_argument("--rq-counts", default="artifacts/reports/rq_counts.csv")
    parser.add_argument("--out-dir", default="artifacts/figures")
    args = parser.parse_args()

    out_dir = Path(args.out_dir)
    repos = read_rows(Path(args.repos))
    language_counts = Counter(row.get("language", "unknown") or "unknown" for row in repos)
    plot_bar(language_counts, "Language Distribution of LLM-Integrated Repositories", out_dir / "language_distribution.png")

    rq_path = Path(args.rq_counts)
    if rq_path.exists():
        rows = read_rows(rq_path)
        for kind in ("load_mode", "supplier", "function", "risk"):
            counter = Counter({row["name"]: int(row["count"]) for row in rows if row.get("kind") == kind})
            if counter:
                plot_bar(counter, kind.replace("_", " ").title(), out_dir / f"{kind}_distribution.png")
    print({"out_dir": out_dir.as_posix()})


if __name__ == "__main__":
    main()
