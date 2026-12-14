"""Check the Round8 endpoint ledger, cohort memberships, all comparison windows and blob audits."""
from collections import Counter, defaultdict
from fractions import Fraction
import json
from math import isclose
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "full_update/source/scripts"))
from refresh_results import VENDORS, labs, read


def validate():
    base, end = "2023-12-31", "2026-12-01"
    history = defaultdict(dict)
    for r in read("historical_repo_observations.csv"):
        history[r["date"]][r["repo_id"]] = r
    pairs = {d: {(i, v) for i, r in rr.items() for v in labs(r["supplier"])} for d, rr in history.items()}
    initial, final = pairs[base], pairs[end]
    events = read("round8_endpoint_events.csv")
    keyed = {(r["repo_id"], r["supplier"]): r for r in events}
    assert len(keyed) == len(events) and keyed.keys() == initial | final
    assert {k for k, r in keyed.items() if r["before_positive"] == "1"} == initial
    assert {k for k, r in keyed.items() if r["after_positive"] == "1"} == final
    assert (len(initial), len(initial & final), len(final - initial), len(initial - final), len(final)) == (47, 45, 194, 2, 239)
    c = Counter(r["event"] for r in events)
    assert c == dict(retained=45, lost=2, created_after_start=159, baseline_unreachable=2,
                     continuing_screened_path=19, newly_present_path=14)
    for r in events:
        trace = json.loads(r["path_evidence"])
        if r["event"] == "newly_present_path":
            assert all(w["before_status"] == "absent_or_nonfile" and w["after_status"] == "screened" for w in trace)
        if r["event"] == "created_after_start":
            assert r["created_at"][:10] > base and r["before_state"] == "not_yet_created"

    summaries = defaultdict(list)
    for r in read("round8_turnover_by_date.csv"):
        summaries[r["before"], r["after"]].append(r)
    dates = sorted(history)
    assert set(summaries) == set(zip(dates, dates[1:])) | {(base,d) for d in dates if d > base}
    for (a, b), rr in summaries.items():
        ref_a, ref_b = pairs[a], pairs[b]
        assert sum(int(r["pairs_at_start"]) for r in rr) == len(ref_a)
        assert sum(int(r["pairs_at_end"]) for r in rr) == len(ref_b)
        ca, cb = Counter(v for _,v in ref_a), Counter(v for _,v in ref_b)
        for v in VENDORS:
            assert ca[v] == sum(int(r[v]) for r in rr if r["event"] in {"retained", "lost"})
            assert cb[v] == sum(int(r[v]) for r in rr if r["event"] != "lost")
        hhi = lambda counts: sum(Fraction(n,counts.total())**2 for n in counts.values())
        assert isclose(sum(float(r["delta_hhi"]) for r in rr), float(hhi(cb)-hhi(ca)), abs_tol=1e-12)
    repositories = read("round8_endpoint_repositories.csv")
    changes = Counter(r["transition"] for r in repositories)
    assert changes == dict(both_empty=325, same_nonempty=42, empty_to_positive=26, expanded_nonempty=1,
                           positive_to_empty=2, not_comparable=862)
    earliest = read("round8_first_observations.csv")
    assert {r["repo_id"] for r in earliest} == history[end].keys() and len(earliest) == 1258
    for r in earliest:
        rid = r["repo_id"]
        first = min((d for d in dates if history[d][rid]["supplier"]), default="")
        assert first == r["first_supplier_date"]
        assert labs(r["first_labels"]) == (labs(history[first][rid]["supplier"]) if first else set())
    cohorts = read("round8_creation_cohorts.csv")
    assert [(int(r["repositories"]), int(r["ever_identified"]), int(r["first_pairs"]), int(r["openai"]))
            for r in cohorts] == [(404,75,79,58), (272,46,59,28), (345,47,63,28), (237,29,36,11)]

    audited = read("round8_continuing_blob_audit.csv")
    audited_paths = {(r["repo_id"], r["supplier"], r["path"], r["before_blob"], r["after_blob"]) for r in audited}
    expected = {(r["repo_id"], r["supplier"], w["path"], w["before_blob"], w["after_blob"])
                for r in events if r["event"] == "continuing_screened_path"
                for w in json.loads(r["path_evidence"]) if w["before_status"] == w["after_status"] == "screened"}
    assert audited_paths == expected and len(audited_paths) == len(audited) == 19
    for r in audited:
        assert r["before_verification"] == r["after_verification"] == "verified"
        assert max(int(r["before_cached_bytes"]), int(r["after_cached_bytes"])) <= 400000
        assert not r["before_rule_lines"] and r["after_rule_lines"]
        assert r["before_detected"] == "0" and r["after_detected"] == "1"
    moves = read("round8_rename_sources.csv")
    assert len(moves) == 4 and all(not r["supplier_at_old_path"] for r in moves)
    return dict(endpoint_union=len(keyed), endpoint_categories=c, endpoint_repository_transitions=changes,
                dates=len(dates), comparison_windows=len(summaries), verified_continuing_path_witnesses=len(audited))


if __name__ == "__main__":
    print(json.dumps(validate(), indent=2))
