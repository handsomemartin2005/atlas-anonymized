"""Apply the December measurements to the additional projects at their pinned commits."""
from common import *
rq5=ROOT/"round12_security_compliance/analysis/rq5"
sys.path.insert(0,str(rq5))
import replay
from atlas.security import detect_plaintext_credentials

def main():
    attrs=read(DATA/"cohort_attributes.csv"); idx=read(DATA/"attribute_file_index.csv")
    meta={r["repo_id"]:r for r in read(OUT/"additional_metadata.csv")}
    baseline={r["repo_id"] for r in attrs}
    assert len(baseline)==1258 and not baseline & meta.keys()
    rd=connect(FROZEN/"readme_snapshot.sqlite3");impl=connect(FROZEN/"implementation_snapshot.sqlite3")
    original=Counter({r["measure"]:int(r["count"]) for r in read(rq5/"counts.csv")})
    delta=Counter(); pins=[]; files_used=[]
    missing_licenses=[]
    for r in added:
        rid,sha=r["repo_id"],r["sha"]; w=represent[rid]
        st,rm=rd.execute("select status,content from readmes where repo_id=? and commit_sha=?",(rid,sha)).fetchone()
        assert st in {"absent","fetched"}
        docs={p:(k,b) for p,k,b in measure.sample_files(impl,rid,sha)}
        p=w["path"]
        docs[p]=("manifest" if Path(p).name in history.collect.DEPENDENCIES else "code",raw_file(r["repo"],sha,p,w["blob"]))
        if rm:docs["README.md"]=("readme",rm)
        files=[(p,k,b) for p,(k,b) in docs.items()]
        a,trace=measure.analyze(rid,sha,files)
        attrs.append(dict(repo_id=rid,language=r["language"],**a));idx.extend(trace)
        m=meta[rid]; lic=m["github_license"]; root=bool(m["root_license_paths"])
        recognized=lic not in {"","NOASSERTION"};missing=not (root or recognized)
        delta.update(dict(repositories=1,root_file=root,recognized=recognized,neither=missing,
                          permissive=lic in replay.PERMISSIVE,environment_lookup=a["env_access_syntax"],
                          permissive_and_header=lic in replay.PERMISSIVE and a["copyleft_spdx_header"]))
        found=set(); declared=False
        for path,kind,b in files:
            delta[kind+"_files"]+=1
            files_used.append(dict(repo_id=rid,sha=sha,path=path,kind=kind,retained_sha256=hashlib.sha256(b).hexdigest()))
            txt=b.decode("utf8","replace")
            if detect_plaintext_credentials([evidence.Evidence("",kind,"",[],1,1,txt)])["count"]:
                found.add(kind)
            if kind!="manifest" or "/" in path:continue
            fields,reqs=replay.manifest(path,txt)
            declared |= any(replay.named_license(f) for f in fields)
            if lic in replay.PERMISSIVE:
                for req in reqs:
                    pin=replay.pinned_package(req)
                    if pin:pins.append((rid,path,*pin))
        if missing:missing_licenses.append(dict(repo_id=rid,manifest_declaration=int(declared)))
        delta["plaintext_candidates"]+=bool(found)
        for k in found:delta["candidate_in_"+k]+=1
    save("expanded_attributes.csv",attrs);save("additional_attribute_index.csv",[r for r in idx if r["repo_id"] not in baseline])
    save("additional_file_index.csv",files_used)
    if missing_licenses:save("missing_license_review.csv",missing_licenses)
    print("counts",delta,"pins",pins,"missing",missing_licenses)
    (OUT/"additional_rq5_counts.json").write_text(json.dumps(delta,indent=2))
    (OUT/"additional_pins.json").write_text(json.dumps(pins))
    union={r["repo_id"] for r in members}
    hist={r["repo_id"] for r in read(ROOT/"audit_97_language/id_overlap_1036.csv")}
    print("overlap",len(hist & baseline),len(hist & union))
if __name__=="__main__":main()

