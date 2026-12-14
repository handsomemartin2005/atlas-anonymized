"""Build the RQ3 case table and optionally verify each excerpt against a Git blob."""
import argparse
from hashlib import sha1
from pathlib import Path
from urllib.request import urlopen

from refresh_results import TABLES, read


def verify_sources(witnesses, cache, online):
    files = {}
    for w in witnesses:
        oid = w["blob"]
        if oid not in files:
            if cache:
                raw = (cache / oid).read_bytes()
            elif online:
                url = f'https://raw.githubusercontent.com/{w["repository"]}/{w["commit"]}/{w["path"]}'
                with urlopen(url, timeout=30) as response:
                    raw = response.read()
            assert sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest() == oid
            files[oid] = raw.decode("utf8").splitlines()
        assert "\n".join(files[oid][int(w["first"])-1:int(w["last"])]) == w["excerpt"]


def case_table(routes, witnesses):
    by_id = {w["witness"]: w for w in witnesses}
    assert len(by_id) == len(witnesses)
    members = {r["repo_id"] for r in read("repository_backend_architecture.csv")}
    assert len(members) == 28
    header = r"""\begin{table}[tb]\centering\footnotesize
\caption{Interfaces and code-level targets in three features. The heading above each group gives its repository, feature and abstraction. A target names a branch or its configured default. An unresolved target depends on a caller-supplied address or framework configuration.}\label{tab:round9_cases}
\begin{tabular}{@{}lll@{}}\toprule
Interface or library & API method & Code-level target \\\midrule"""
    lines = [header]
    previous = None
    for r in routes:
        ids = r["witnesses"].split("|")
        assert all(by_id[k]["repo_id"] == r["repo_id"] and by_id[k]["commit"] == r["commit"] for k in ids)
        assert (r["repo_id"] in members) == bool(int(r["in_28"]))
        assert any(r["api_method"] in by_id[k]["excerpt"] for k in ids)
        if r["repository"] != previous:
            if previous:
                lines.append(r"\addlinespace[3pt]")
            wrapper = r["abstraction"].replace("_", r"\_")
            lines.append(r"\multicolumn{3}{@{}l}{\textbf{"+r["repository"]+"} --- "+r["feature"]+
                         r" (\texttt{"+wrapper+r"})} \\")
            previous = r["repository"]
        sdk = r["sdk"]
        if sdk == "Google":
            sdk = "Google Generative AI" if r["repository"] == "AgentLaboratory" else "Google Gen AI"
        if sdk == "Requests":
            sdk = "Requests (HTTP)"
        method = r["api_method"].replace("_", r"\_")
        target = r["identified_target"]
        if target == "Unresolved":
            target += " (custom URL)" if r["selector"] == "custom" else " (model/config.)"
        link = next(by_id[k]["source_url"] for k in ids if r["api_method"] in by_id[k]["excerpt"])
        lines.append(sdk+r" & \texttt{"+method+r"} & \href{"+link+"}{"+target+r"} \\")
    lines.extend([r"\bottomrule\end{tabular}\end{table}", ""])
    (TABLES/"round9_cases.tex").write_text("\n".join(lines), encoding="utf8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--blob-dir", type=Path)
    group.add_argument("--verify-online", action="store_true")
    args = parser.parse_args()
    witnesses = read("round9_source_evidence.csv")
    if args.blob_dir or args.verify_online:
        verify_sources(witnesses, args.blob_dir, args.verify_online)
    case_table(read("round9_case_routes.csv"), witnesses)
