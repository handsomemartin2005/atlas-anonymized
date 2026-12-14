"""Summarize named constructor arguments and common-support HHI from frozen observations."""
from collections import Counter
from refresh_results import ROOT, read, write, labs


def call_options():
    calls = read("constructor_fields.csv")
    audit = read("call_argument_audit.csv")
    locator = ("repo_id", "snapshot_sha", "path", "constructor_line", "call_line", "method")
    def key(row):
        return tuple(row[k] for k in locator)
    evidence = {key(r): r for r in audit}
    assert len(evidence) == len(calls) == len({key(r) for r in calls})
    output = []
    for name, scope in [("All call-chain projects", calls),
                        ("Service SDK", [r for r in calls if r["interface"] in {"OpenAI","Gemini","Anthropic"}]),
                        ("OpenAI interface", [r for r in calls if r["interface"] == "OpenAI"])]:
        groups = {
            "explicit base_url": lambda r, kw: "base_url" in kw,
            "explicit endpoint or azure_endpoint keyword": lambda r, kw: bool({"endpoint","azure_endpoint"} & kw),
            "custom transport (http_client or http_options)": lambda r, kw: bool({"http_client","http_options"} & kw),
            "timeout keyword": lambda r, kw: "timeout" in kw,
            "*args or **kwargs unpacking": lambda r, kw: "1" in {r["star_args"], r["star_kwargs"]},
            "any positional argument": lambda r, kw: int(r["positional_count"]) > 0,
            "archived broad nonlocal constructor flag": lambda r, kw: evidence[key(r)]["endpoint"] == "override_or_forwarded_options",
        }
        subsets = {}
        for label, predicate in groups.items():
            sites = [r for r in scope if predicate(r, labs(r["keyword_names"]))]
            ids = sorted({r["repo_id"] for r in sites})
            subsets[label] = set(ids)
            output.append(dict(scope=name, measure=label, repos=len(ids), eligible_repos=len({r["repo_id"] for r in scope}),
                               sites=len(sites), eligible_sites=len(scope), repo_ids="|".join(ids)))
        assert subsets["explicit base_url"] == subsets["archived broad nonlocal constructor flag"]
    write("round5_constructor_options.csv", output)
    return output


def common_support():
    obs = read("historical_repo_observations.csv")
    dates = ("2026-05-31", "2026-12-01")
    at_date = [{r["repo_id"]: labs(r["supplier"]) for r in obs if r["date"] == d and r["supplier"]} for d in dates]
    common = at_date[0].keys() & at_date[1].keys()
    write("round5_hhi_members.csv", [dict(repo_id=rid, may="|".join(sorted(at_date[0][rid])),
                                          december="|".join(sorted(at_date[1][rid]))) for rid in sorted(common)])
    output = []
    for date, labels in zip(dates, at_date):
        for population, repos in [("all identifiable",labels.keys()),("identifiable at both dates",common)]:
            counts = Counter(supplier for rid in repos for supplier in labels[rid])
            pairs = counts.total()
            output.append(dict(date=date, population=population, repos=len(repos), pairs=pairs,
                               hhi=sum(n*n for n in counts.values()) / pairs**2))
    write("round5_hhi.csv", output)
    return [r for r in output if r["population"] == "identifiable at both dates"]


if __name__ == "__main__":
    call_options()
    may, december = common_support()
    fields = {"FixedRepos": may["repos"], "MayPairsFixed": may["pairs"], "DecPairsFixed": december["pairs"],
              "MayFixedHHI": format(may["hhi"], ".3f"), "DecFixedHHI": format(december["hhi"], ".3f")}
    (ROOT/"Tex/round5_numbers.tex").write_text("".join(r"\newcommand{" + chr(92) + k + "}{" + str(v) + "}\n"
                                                       for k,v in fields.items()), encoding="utf-8")

