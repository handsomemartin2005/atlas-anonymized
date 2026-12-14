"""Partition observed supplier pairs by repository creation and comparable file evidence."""
from collections import Counter, defaultdict
from fractions import Fraction
import json

from refresh_results import VENDORS, labs, read, table, write
from round6_history import END, YEAR_END


def join(labels):
    return "|".join(sorted(labels))


def load_history():
    meta = {r["repo_id"]: r for r in read("repository_screening.csv")}
    snapshots = defaultdict(dict)
    paths = defaultdict(dict)
    for r in read("historical_repo_observations.csv"):
        rid, date = r["repo_id"], r["date"]
        assert rid not in snapshots[date]
        assert (r["state"] == "observed") == bool(r["sha"])
        assert (r["state"] == "not_yet_created") == (date < meta[rid]["created_at"][:10])
        snapshots[date][rid] = r
    for r in read("historical_path_evidence.csv"):
        rid, date = r["repo_id"], r["date"]
        files = paths[date, rid]
        assert r["path"] not in files and r["sha"] == snapshots[date][rid]["sha"]
        files[r["path"]] = r
    for date, records in snapshots.items():
        assert records.keys() == snapshots[END].keys()
        for rid, r in records.items():
            files = paths[date, rid]
            assert bool(files) == (r["state"] == "observed")
            assert labs(r["supplier"]) == {v for f in files.values() for v in labs(f["supplier"])}
    return meta, snapshots, paths


def witnesses(labels, before, after):
    """For each endpoint witness, retain the state at the other endpoint as well."""
    result = []
    for name in sorted(before.keys() | after.keys()):
        a, b = before.get(name, {}), after.get(name, {})
        if not labels.intersection(labs(a.get("supplier", "")) | labs(b.get("supplier", ""))):
            continue
        result.append(dict(path=name, before_status=a.get("status", "no_snapshot"),
                           before_blob=a.get("blob_oid", ""), before_labels=a.get("supplier", ""),
                           after_status=b.get("status", "no_snapshot"),
                           after_blob=b.get("blob_oid", ""), after_labels=b.get("supplier", "")))
    assert result
    return result


def first_observations(meta, snapshots, paths):
    dates = sorted(snapshots)
    rows, cohorts = [], defaultdict(list)
    for rid in sorted(snapshots[END], key=int):
        created = meta[rid]["created_at"]
        group = "through_2023" if created[:4] <= "2023" else created[:4]
        date = next((d for d in dates if snapshots[d][rid]["supplier"]), "")
        observed = snapshots[date][rid] if date else {}
        labels = labs(observed.get("supplier", ""))
        files = witnesses(labels, {}, paths[date, rid]) if date else []
        row = dict(repo_id=rid, repository=meta[rid]["resolved_name"], created_at=created,
                   creation_group=group, first_supplier_date=date, first_sha=observed.get("sha", ""),
                   first_labels=join(labels), at_initial_cutoff=int(date == dates[0]),
                   witnesses=json.dumps([dict(path=f["path"], blob=f["after_blob"], labels=f["after_labels"])
                                         for f in files], ensure_ascii=False))
        rows.append(row)
        cohorts[group].append(row)
    write("round8_first_observations.csv", rows)
    summary = []
    for group in sorted(cohorts, key=lambda g: "2023" if g == "through_2023" else g):
        rr = cohorts[group]
        counts = Counter(v for r in rr for v in labs(r["first_labels"]))
        assert counts.keys() <= set(VENDORS)
        summary.append(dict(creation_group=group, repositories=len(rr),
                            ever_identified=sum(bool(r["first_supplier_date"]) for r in rr),
                            first_pairs=counts.total(), distinct_suppliers=len(counts),
                            **{v: counts[v] for v in VENDORS}))
    write("round8_creation_cohorts.csv", summary)
    table("round8_creation", "Supplier labels at each repository's first positive observation across all 21 cutoffs. "
          "Pairs count all labels tied at that observation. OpenAI share uses pairs in the same row.",
          ["Created", "Cohort", "Identified", "Pairs", "Labels", "OpenAI share"],
          [[r["creation_group"].replace("through_2023", r"Through 2023"), r["repositories"],
            r["ever_identified"], r["first_pairs"], r["distinct_suppliers"],
            f'{r["openai"]}/{r["first_pairs"]} ({100*r["openai"]/r["first_pairs"]:.1f}\\%)'] for r in summary])


def set_change(old, new):
    if old == new:
        return "same_nonempty" if old else "both_empty"
    if not old:
        return "empty_to_positive"
    if not new:
        return "positive_to_empty"
    if old < new:
        return "expanded_nonempty"
    if new < old:
        return "contracted_nonempty"
    return "gains_and_losses"


def classify(old, new, before, after, supplier, trace):
    if supplier in old:
        return "retained" if supplier in new else "lost"
    if before["state"] == "not_yet_created":
        return "created_after_start"
    if before["state"] != "observed":
        return "baseline_unreachable"
    assert after["state"] == "observed"
    for w in trace:
        if w["before_status"] == w["after_status"] == "screened":
            assert w["before_blob"] != w["after_blob"]
            return "continuing_screened_path"
    if all(w["before_status"] == "absent_or_nonfile" for w in trace):
        return "newly_present_path"
    return "other_path_states"


def compare(start, end, meta, snapshots, paths):
    rows = []
    for rid in sorted(snapshots[end], key=int):
        a, b = snapshots[start][rid], snapshots[end][rid]
        old, new = labs(a["supplier"]), labs(b["supplier"])
        for supplier in sorted(old | new):
            trace = witnesses({supplier}, paths[start, rid], paths[end, rid])
            event = classify(old, new, a, b, supplier, trace)
            rows.append(dict(before=start, after=end, repo_id=rid, repository=meta[rid]["resolved_name"],
                             created_at=meta[rid]["created_at"], supplier=supplier, event=event,
                             before_positive=int(supplier in old), after_positive=int(supplier in new),
                             before_state=a["state"], after_state=b["state"],
                             before_sha=a["sha"], after_sha=b["sha"],
                             path_evidence=json.dumps(trace, ensure_ascii=False, separators=(",", ":"))))
    return rows


def endpoint_sets(meta, snapshots):
    rows = []
    for rid, r in sorted(snapshots[END].items(), key=lambda item: int(item[0])):
        base = snapshots[YEAR_END][rid]
        old, new = labs(base["supplier"]), labs(r["supplier"])
        change = set_change(old, new) if base["state"] == r["state"] == "observed" else "not_comparable"
        rows.append(dict(repo_id=rid, repository=meta[rid]["resolved_name"], created_at=meta[rid]["created_at"],
                         before_state=base["state"], after_state=r["state"], before_sha=base["sha"], after_sha=r["sha"],
                         before_labels=join(old), after_labels=join(new), transition=change))
    write("round8_endpoint_repositories.csv", rows)


EVENTS = {
    "retained": "Retained at both dates",
    "created_after_start": "Gain in a later-created repository",
    "continuing_screened_path": "Gain in a continuing screened path",
    "newly_present_path": "Gain only in newly present paths",
    "other_path_states": "Gain with other path states",
    "baseline_unreachable": "Gain with baseline commit unavailable",
    "lost": "Baseline pair absent at endpoint",
}


def summarize(rows, start, end, reference):
    """Use the exact midpoint product identity for n_j = N p_j and H = sum(p_j^2)."""
    initial = Counter(r["supplier"] for r in rows if r["before_positive"])
    final = Counter(r["supplier"] for r in rows if r["after_positive"])
    assert initial == reference[start] and final == reference[end]
    n0, n1 = initial.total(), final.total()
    shares = {v: Fraction(initial[v], n0) + Fraction(final[v], n1) for v in initial.keys() | final.keys()}
    total_change = sum(Fraction(v, n1)**2 for v in final.values()) - sum(Fraction(v, n0)**2 for v in initial.values())
    groups, exact = [], Fraction(0)
    for name in EVENTS:
        selected = [r for r in rows if r["event"] == name]
        suppliers = Counter(r["supplier"] for r in selected)
        before = sum(r["before_positive"] for r in selected)
        after = sum(r["after_positive"] for r in selected)
        sign = {"retained": 0, "lost": -1}.get(name, 1)
        dn = after - before
        contribution = sum(p * (sign * suppliers[v] - p * dn / 2) for v, p in shares.items()) / Fraction(n0+n1, 2)
        exact += contribution
        groups.append(dict(before=start, after=end, event=name, repositories=len({r["repo_id"] for r in selected}),
                           pairs_at_start=before, pairs_at_end=after, net_pairs=dn,
                           delta_hhi=float(contribution), **{v: suppliers[v] for v in VENDORS}))
    assert exact == total_change
    assert sum(r["pairs_at_start"] for r in groups) == n0
    assert sum(r["pairs_at_end"] for r in groups) == n1
    return groups


def evolution():
    meta, snapshots, paths = load_history()
    dates = sorted(snapshots)
    first_observations(meta, snapshots, paths)
    endpoint_sets(meta, snapshots)
    reference = defaultdict(Counter)
    for r in read("round6_hhi_suppliers.csv"):
        if r["population"] == "all December cohort":
            reference[r["date"]][r["supplier"]] = int(r["pairs"])
    assert reference.keys() == snapshots.keys()
    adjacent = set(zip(dates, dates[1:]))
    from_baseline = {(YEAR_END, d) for d in dates if d > YEAR_END}
    timeline = []
    for start, end in sorted(adjacent | from_baseline):
        records = compare(start, end, meta, snapshots, paths)
        summary = summarize(records, start, end, reference)
        for r in summary:
            r.update(adjacent=int((start, end) in adjacent), from_dec_2023=int((start, end) in from_baseline))
        timeline.extend(summary)
        if (start, end) == (YEAR_END, END):
            write("round8_endpoint_events.csv", records)
            table("round8_turnover", "Repository--supplier pairs at 31 December 2023 and 1 December 2026. "
                  "Each pair appears in one row. The last column allocates the observed change in HHI using endpoint-average shares.",
                  ["Source of observed pairs", "2023", "2026", r"$\Delta$HHI"],
                  [[EVENTS[r["event"]], r["pairs_at_start"], r["pairs_at_end"], f'{r["delta_hhi"]:.3f}']
                   for r in summary if r["repositories"]] +
                  [["All observed pairs", sum(r["pairs_at_start"] for r in summary),
                    sum(r["pairs_at_end"] for r in summary), f'{sum(r["delta_hhi"] for r in summary):.3f}']])
    write("round8_turnover_by_date.csv", timeline)
    # A package-level rename can explain a supplier loss only if the source had that supplier.
    moves = [r for r in read("fixed_path_audit.csv") if r["status"] == "rename_recorded"]
    write("round8_rename_sources.csv",
          [dict(repo_id=r["repo_id"], repository=r["repo"], before=r["before"], after=r["after"],
                before_sha=r["before_sha"], after_sha=r["after_sha"], path=r["path"], old_blob=r["old_blob"],
                destination=r["new_path"], new_blob=r["new_blob"],
                supplier_at_old_path=paths[r["before"], r["repo_id"]][r["path"]]["supplier"])
           for r in moves])


if __name__ == "__main__":
    evolution()
