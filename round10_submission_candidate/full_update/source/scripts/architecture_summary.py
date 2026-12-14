"""Aggregate supported paths by feature, then count distinct repositories for each independent tag."""
from collections import Counter,defaultdict
from architecture_witnesses import AGENT,AUTO,AMAI,DUAL,HIDREAM,MOA
from refresh_results import read,write,ROOT

PATTERNS=("P1","P2","P3","Hybrid","P4")
# Additional connected paths outside the 54 seed calls are supported by the
# exact source locators in feature_source_witnesses.csv; they add no seed row.
CONNECTED={
 (AGENT,"query_model"):[("OpenAI","OpenAI"),("Gemini","Gemini"),("Anthropic","Anthropic")],
 (AUTO,"text generation"):[("Gemini","Gemini")],
 (AUTO,"multimodal generation"):[("Gemini","Gemini")],
 (DUAL,"provider-selected text request"):[("Gemini","Gemini")],
 (HIDREAM,"prompt rewriting"):[("Transformers","Transformers local runtime")],
}

def relations(edges):
    targets=defaultdict(set)
    for sdk,backend in edges:targets[sdk].add(backend)
    p2=any(len(names)>=2 for names in targets.values())
    p3=any(i!=j and a!=b for i,a in edges for j,b in edges)
    labels=set()
    if len(edges)==1:labels.add("P1")
    if p2:labels.add("P2")
    if p3:labels.add("P3")
    if p2 and p3:labels.add("Hybrid")
    return labels


def tally():
    sites=read("call_chain_evidence.csv")
    loc=lambda r:(r["repo_id"],r["path"],r["call_line"],r["method"])
    seed=read("context_calls.csv")
    assert len(sites)==len({loc(r) for r in sites})==54 and {loc(r) for r in sites}=={loc(r) for r in seed}
    grades={"E1","E2","E3"}
    assert all(r["provider_evidence_grade"] in grades and r["source_lines"] for r in sites)
    linked=defaultdict(list)
    for r in read("feature_source_witnesses.csv"):
        if r["type"]=="linked feature code":linked[r["repo"],r["feature"]].append(r)
    groups=defaultdict(list)
    for r in sites:groups[r["repo"],r["feature"]].append(r)
    feature_rows=[];repos=defaultdict(list)
    for key,rr in sorted(groups.items()):
        repo,feature=key
        e1={(r["sdk"],r["code_supported_target"]) for r in rr if r["code_supported_target"]}
        added=CONNECTED.get(key,[])
        if repo==DUAL and feature.startswith("provider-selected") and linked[key]:added=[("Gemini","Gemini")]
        if added:assert key in linked
        e1.update(added)
        docs={(r["sdk"],t) for r in rr for t in r["configured_or_documented_targets"].split("|") if t}
        labels=relations(e1)
        if {"P2","P3"}&labels:assert key in linked
        declared=relations(e1|docs)-labels if docs else set()
        # Only a code-supported classification resolves the actual code target.
        unresolved=any(not r["code_supported_target"] or r["unresolved_alternative"] for r in rr)
        if unresolved:labels.add("P4")
        pub=lambda vals:"|".join(sorted(vals))
        anchor=" || ".join(f"{r['path']}@{r['blob']}:L{r['source_lines']}" for r in rr)
        context=" || ".join(f"{w['path']}@{w['blob']}:L{w['lines']}" for w in linked[key])
        doc_locs=" || ".join(sorted({r["configuration_locators"] for r in rr if r["configuration_locators"]}))
        wrapped=any(r["unified_abstraction_present"]=="1" for r in rr)
        direct=any(r["direct_feature_entry"]=="1" for r in rr)
        entry=dict(repo_id=rr[0]["repo_id"],repo=repo,commit=rr[0]["commit"],feature=feature,seed_calls=len(rr),
                   e1_pairs=pub(f"{i} -> {t}" for i,t in e1),e2_pairs=pub(f"{i} -> {t}" for i,t in docs),
                   anchored_additional_pairs=pub(f"{i} -> {t}" for i,t in added),e1_patterns=pub(labels-{"P4"}),
                   additional_declared_patterns=pub(declared),P4=int(unresolved),
                   codes=pub(labels),hybrid=int("Hybrid" in labels),unified_abstraction_present=int(wrapped),
                   direct_sdk_present=int(direct),shared_client_interface=int("P2" in labels),
                   shared_callback=int(repo==MOA),framework_mediated=int(any(r["framework_call_lines"] for r in rr)),
                   mediation=pub(r["mediation"] for r in rr),grades=pub(r["provider_evidence_grade"] for r in rr),
                   purpose=pub(r["purpose"] for r in rr),sdk=pub(r["sdk"] for r in rr),client=pub(r["client_constructor"] for r in rr),
                   provider_branch=pub(r["provider_branch"] for r in rr if r["provider_branch"]),
                   endpoint_source=pub(r["endpoint_source"] for r in rr),
                   rationale=" | ".join(sorted({r["rationale"] for r in rr})),seed_locators=anchor,feature_locators=context,config_locators=doc_locs)
        feature_rows.append(entry);repos[repo].append(entry)
    write("repository_feature_evidence.csv",feature_rows)
    out=[]
    for repo,ff in sorted(repos.items()):
        def union(k):
            return {v for f in ff for v in f[k].split("|") if v}
        supported=union("e1_patterns")
        declared=union("additional_declared_patterns")
        fields=dict(repo_id=ff[0]["repo_id"],repo=repo,commit=ff[0]["commit"],feature_count=len(ff),seed_calls=sum(f["seed_calls"] for f in ff))
        fields.update({p:int(any(p in f["codes"].split("|") for f in ff)) for p in PATTERNS})
        for flag in ("unified_abstraction_present","direct_sdk_present","shared_client_interface","shared_callback","framework_mediated"):
            fields[flag]=max(f[flag] for f in ff)
        # Preserve feature association in every expanded field.
        for key in ("sdk","client","provider_branch","endpoint_source","mediation","rationale","grades","seed_locators","feature_locators","config_locators"):
            fields[key]=" || ".join(f"{f['feature']}: {f[key]}" for f in ff if f[key])
        fields["e1_patterns"]="|".join(sorted(supported))
        fields["additional_declared_patterns"]="|".join(sorted(declared))
        fields["unresolved_only"]=int(fields["P4"] and not supported)
        out.append(fields)
    assert len(out)==28 and sum(r["seed_calls"] for r in out)==54
    write("repository_backend_architecture.csv",out)
    summary=[]
    def record(tag,grade,matches):
        ids=sorted({r["repo_id"] for r in matches})
        summary.append(dict(pattern=tag,evidence_grade=grade,repositories=len(ids),denominator=len(out),
                            percent=round(100*len(ids)/len(out),1),repo_ids="|".join(ids)))
    for tag in PATTERNS:
        if tag=="P4":
            record(tag,"code target unresolved (E2 or E3)",[r for r in out if r[tag]])
        else:
            record(tag,"E1",[r for r in out if r[tag]])
            record(tag,"additional feature-level support using E2",[r for r in out if tag in r["additional_declared_patterns"].split("|")])
    for tag in ("direct_sdk_present","shared_client_interface","unified_abstraction_present","shared_callback","framework_mediated"):
        record(tag,"observed in traced features",[r for r in out if r[tag]])
    record("unresolved_only","E2 or E3",[r for r in out if r["unresolved_only"]])
    for grade in ("E1","E2","E3"):
        ids={r["repo_id"] for r in sites if r["provider_evidence_grade"]==grade}
        record("at least one seed call",grade,[r for r in out if r["repo_id"] in ids])
    write("architecture_summary.csv",summary)
    counts={p:sum(r[p] for r in out) for p in PATTERNS}
    print("Repositories by pattern",counts,"; calls by grade",Counter(r["provider_evidence_grade"] for r in sites))
    return summary

if __name__=="__main__":tally()

