"""Score the frozen paired pilot without an API key or external packages."""
import csv
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def score(rows, field, method):
    tp = fp = fn = 0
    for row in rows:
        predicted = set(row[method][field])
        reference = set(row["ref"][field])
        tp += len(predicted & reference)
        fp += len(predicted - reference)
        fn += len(reference - predicted)
    return {"tp": tp, "fp": fp, "fn": fn, "micro_f1": 2 * tp / (2 * tp + fp + fn)}


def main():
    rows = json.loads((HERE / "predictions.json").read_text(encoding="utf8"))
    design = json.loads((HERE / "design.json").read_text(encoding="utf8"))
    assert [(row["key"], row["sha"]) for row in rows] == [
        (key, sha) for key, sha, _ in design["selection"]
    ]
    assert len({row["key"] for row in rows}) == len(rows) == 23
    assert {row["model"] for row in rows} == {design["model"]}
    attrs = [row for row in rows if row["task"] == "attributes"]
    sites = [row for row in rows if row["task"] == "site"]
    assert (len(attrs), len(sites)) == (16, 7)
    changes = []
    summary = {"attributes": {}, "site_matches": {}, "tokens": {}}
    for field in design["tasks"]:
        metrics = {method: score(attrs, field, method) for method in ("rules", "prediction")}
        metrics["reference_labels"] = len({label for r in attrs for label in r["ref"][field]})
        edits = {"add_correct": 0, "add_incorrect": 0, "remove_correct": 0, "remove_incorrect": 0}
        for row in attrs:
            before, after, ref = (set(row[m][field]) for m in ("rules", "prediction", "ref"))
            for label in sorted(before ^ after, key=int):
                operation = "add" if label in after else "remove"
                correct = (label in after) == (label in ref)
                event = operation + ("_correct" if correct else "_incorrect")
                edits[event] += 1
                changes.append((row["key"], field, label, event))
        metrics.update(edits)
        summary["attributes"][field] = metrics
    for field in ("interface", "method", "base_url_form"):
        summary["site_matches"][field] = sum(r["ref"][field] == r["prediction"][field] for r in sites)
    for group, cases in (("attributes", attrs), ("site", sites), ("all", rows)):
        summary["tokens"][group] = {k: sum(r["usage"][k] for r in cases)
                                    for k in ("prompt_tokens", "completion_tokens", "total_tokens")}
    with (HERE / "label_changes.csv").open("w", encoding="utf8", newline="") as out:
        writer = csv.writer(out)
        writer.writerow(("repository", "attribute", "label_id", "edit_vs_reference"))
        writer.writerows(changes)
    (HERE / "metrics.json").write_text(json.dumps(summary, indent=2), encoding="utf8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
