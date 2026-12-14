"""Compare supplier associations on the historical sample and on pre-specified fixed sets."""
from collections import Counter, defaultdict
from refresh_results import read, write, labs

START = "2023-03-31"
YEAR_END = "2023-12-31"
END = "2026-12-01"
EXTRA_DATE = "2026-05-31"


def historical_support():
    snapshots = defaultdict(dict)
    for row in read("historical_repo_observations.csv"):
        dated = snapshots[row["date"]]
        assert row["repo_id"] not in dated
        dated[row["repo_id"]] = row
    dates = sorted(snapshots)
    cohort = set(snapshots[END])
    assert all(set(records) == cohort for records in snapshots.values())
    reachable = {d: {k for k, row in records.items() if row["state"] == "observed"}
                 for d, records in snapshots.items()}
    identified = {d: {k for k, row in records.items() if row["supplier"]}
                  for d, records in snapshots.items()}
    assert all(identified[d] <= reachable[d] for d in dates)
    quarters = [d for d in dates if d >= START and d != EXTRA_DATE]
    assert len(dates) == 21 and len(quarters) == 16
    definitions = {"all December cohort": (cohort, dates)}
    for name, support_dates, display_dates in [
            ("year-end endpoints", [YEAR_END, END], [d for d in quarters if d >= YEAR_END]),
            ("every 2023-26 quarter", quarters, quarters),
            ("short May-Dec endpoints", [EXTRA_DATE, END], [EXTRA_DATE, END])]:
        for kind, sets in [("reachable",reachable),("supplier-positive",identified)]:
            members = set.intersection(*(sets[d] for d in support_dates))
            definitions[f"{kind} at {name}"] = (members, display_dates)
    summary, members, frequencies = [], [], []
    for name, (ids, window) in definitions.items():
        members.extend(dict(population=name, repo_id=rid) for rid in sorted(ids))
        for date in window:
            records = snapshots[date]
            c = Counter(s for rid in ids for s in labs(records[rid]["supplier"]))
            n = c.total()
            frequencies.extend(dict(population=name,date=date,supplier=s,pairs=n_s) for s,n_s in sorted(c.items()))
            observed_ids = ids & reachable[date]
            identified_ids = ids & identified[date]
            summary.append(dict(population=name,date=date,quarter_observation=int(date!=EXTRA_DATE),
                                members=len(ids),reachable=len(observed_ids),unreachable=len(ids-observed_ids),
                                positive=len(identified_ids),reachable_without_supplier=len(observed_ids-identified_ids),
                                suppliers=len(c),associations=n,hhi=sum(k*k for k in c.values())/n**2 if n else ""))
    for row, legacy in zip(summary[:len(dates)],read("rq4_timepoints.csv"),strict=True):
        assert (row["date"],row["reachable"],row["positive"],row["associations"]) == (
            legacy["date"],int(legacy["reachable"]),int(legacy["supplier_repos"]),int(legacy["supplier_pairs"]))
        assert abs(row["hhi"]-float(legacy["hhi"])) < 0.00000051
    write("round6_hhi_support.csv", summary)
    write("round6_hhi_members.csv", members)
    write("round6_hhi_suppliers.csv", frequencies)
    return summary


if __name__=="__main__":
    historical_support()

