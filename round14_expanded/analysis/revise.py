from pathlib import Path
here=Path(__file__).resolve().parents[1]/"overleaf"
orig=here.parents[1]/"round13_merged/overleaf"
def section(name):
    global p,s
    p=next((here/"sections").glob(name+"*.tex"))
    s=(orig/"sections"/p.name).read_text(encoding="utf8")
def sub(a,b):
    global s
    assert a in s,a
    s=s.replace(a,b)
def para(a,b):
    line=next(l for l in s.splitlines() if l.startswith(a))
    sub(line,b)
def save():
    p.write_text(s,encoding="utf8")
def edit(path,a,b):
    f=here/path;t=f.read_text(encoding="utf8")
    if b in t and a not in t:return
    assert a in t,a
    f.write_text(t.replace(a,b),encoding="utf8")

section("00")
para(r"\noindent\textbf{Method",r"\noindent\textbf{Method.} We screened \ScreenTotal{} popular GitHub repositories and searched nested files in the Java and C++ strata. The December 2026 cohort comprises 1,243 Python, 82 Java and 66 C++ repositories. We traced selected Python calls and followed implementation evidence at 21 dates.")
sub("In the December cohort, 42","In the shallow-screen subcohort, 42")
sub("0.840 to 0.346","0.857 to 0.348");sub("0.833 to 0.766 among the 43","0.852 to 0.790 among the 49")
sub("159 of the 194","170 of the 227");sub("left two unresolved candidates","left three unresolved candidates")
save()
section("01")
sub("in 526 repositories, and in 504","in 582 repositories, and in 557")
sub("Third, expansions account", "Third, in the shallow-screen subcohort, expansions account")
sub("159 of 194","170 of 227");save()
section("02")
sub("when a sampled implementation file declares or imports a named LLM-related package.", "through a named LLM package declaration, supported import or header inclusion in a sampled file. The targeted Java and C++ follow-up also admits a reviewed implementation of a generation request, SDK call or local inference operation.")
save()
section("03")
sub("selected projects with package markers in pinned files", "selected projects with implementation evidence in pinned files")
sub("The 1,258 with markers form the fixed cohort", "The 1,258 with markers form the shallow-screen subcohort")
para("The earlier cohort",r"""The earlier release classified 939 repositories as Python, 55 as Java and 42 as C++ (the published figure grouped the last stratum under C/C++). We matched all 97 earlier Java and C++ repositories by GitHub ID. Nine fell outside the December search. All remaining 88 entered the candidate pool. Of these, 24 yielded no selected file, 60 yielded files without a marker, and four qualified under the shallow screen. Holding the commits and grammar fixed, searching additional paths recovered nine earlier Java and eleven earlier C++ repositories. Among 50 earlier Java candidates, 47 had a \texttt{src/main/java} tree, but the shallow scan retrieved Java source from only one. Among 38 earlier C++ candidates, all had native files, but only nine contributed one to the shallow scan. These observations identify a specific source of missed evidence in both strata.""")
sub("The nine newly identified repositories contribute to this sensitivity analysis separately from the 1,258-repository cohort.", "The audit found eight additional Python repositories and one Java repository. MoneyNote subsequently entered the targeted Java expansion. Python membership follows the original shallow screen.")
sub(r"\input{tables/depth_audit}",r"""\input{tables/depth_audit}

\paragraph*{Expanded Java and C++ retrieval.} Within the frozen frame of 2,299 Java and 2,911 C++ repositories, names, topics, archived READMEs and earlier cohort membership identified 522 follow-up candidates outside the shallow subcohort. We prioritized nested manifests and implementation files, examined pinned source archives for 415 candidates, and merged earlier path-audit evidence by repository ID and commit. Applying the original grammar recovered 57 Java and 54 C++ repositories. At this stage Java and C++ accounted for 126 of 1,369 repositories (9.20\%). We also reviewed implementations outside the grammar. Twelve additional projects sent a generation request, six invoked a generation SDK or chat model, and four performed local inference. For example, QOwnNotes sends a chat-completion request through Qt, and the Gemma C++ server invokes model generation and decodes output tokens.

The final cohort comprises 1,243 Python, 82 Java and 66 C++ repositories (Figure~\ref{fig:screen}). Java and C++ together account for 148/1,391 (10.64\%). Each of the 148 has a hash-verified evidence file at the frozen commit. At least 66 of the 82 Java repositories have JVM source or build evidence, and 28 of the 66 C++ repositories have C/C++ source, header or build evidence. The remaining admissions use another language in the same repository. Across all three languages, 431 earlier repository IDs appear in the shallow subcohort and 460 in the expanded cohort. The deeper search targeted Java and C++, so these shares describe the composition obtained under this protocol.""")
sub("Missing labels include cases with insufficient evidence.", "Missing labels include cases with insufficient evidence. For each of the 133 additions, attribute scoring used the retained shallow files, the README where available, and one verified admission file, deduplicated by path. The Python extras and call-trace analyses use the original shallow-screen subcohort.")
sub("Membership in the empirical cohort instead requires a package marker.", "Empirical cohort membership uses the implementation evidence described above.")
save()
section("04_results")
para("The integration question",r"Figure~\ref{fig:roles} shows implementation-file role indicators for the 1,243 Python, 82 Java and 66 C++ repositories. Counts refer to the search language of the repository. For a multilingual project, the matching file can be in a different language. The dataset retains all 17 roles.")
para("Among 798",r"Among 887 projects with an inference or serving indicator, 582 also had a runtime/loading indicator (65.6\%), 168 had an API-access indicator (18.9\%), and 216 had no mode indicator in the sampled implementation files (Table~\ref{tab:role_mode_joint}). Among 450 with a retrieval or embedding indicator, 276 had a runtime/loading indicator, 94 an API-access indicator and 133 no mode indicator. Of the 582 inference and runtime/loading pairs, 557 appeared together in at least one file. The remaining 25 co-occurred only across files. A call path can establish how a feature uses a runtime when terms such as \texttt{server} or CUDA have several possible meanings.")
para("Figure~\\ref{fig:suppliers}",r"Figure~\ref{fig:suppliers} distinguishes references anywhere in the sampled artifacts from those found in implementation files. OpenAI appeared in 519 repositories across all artifacts and 215 in implementation files. Across eight supplier labels, 1,095 repositories had no implementation-file supplier match, 213 had one and 83 had several. Of those with several supplier labels, 35 also had a backend-configuration indicator, compared with 23 of the 213 with one supplier label (Table~\ref{tab:strategy_modes}). Across all artifacts, 259 projects matched the backend-configuration rule, compared with 103 in implementation files. The corresponding counts were 868 and 654 for runtime/loading, 597 and 244 for API access, and 99 and 48 for bundling.")
sub("Of 1,258 cohort repositories","Of the 1,258 shallow-screen repositories")
sub("730 cohort repositories","730 shallow-screen repositories")
sub(r" (Figure~\ref{fig:suppliers}), 17 of 23",", 17 of 23")
para("For each December",r"For each of the 1,391 December repositories we selected reachable default-branch ancestors at quarter ends from March 2022 through September 2026, at 31 May 2026, and at the 1 December endpoint. For the shallow subcohort we revisited its marker-bearing December paths. For each of the 133 additions we followed its representative admission path at the same 21 dates. These histories capture evidence at the selected paths in projects that qualified in December. Earlier integrations removed before December and relocated files can escape observation. Table~\ref{tab:rq4_history} gives the detailed package-marker series under the original shallow-screen protocol. At 31 May, 1,179 of those 1,258 repositories had reachable commits and 1,096 had a marker.")
sub("We identified 10,773", "Within the shallow-screen subcohort, we identified 10,773")
sub("A separate check identified nine", "Within the same subcohort, a separate check identified nine")
sub("531 runtime/loading, 134 API-access, 41 backend-configuration and 22 bundling", "583 runtime/loading, 158 API-access, 47 backend-configuration and 29 bundling")
para(r"\paragraph*{Supplier concentration",r"\paragraph*{Supplier concentration and repository entry.} At each cutoff, every distinct repository--supplier association observed in the tracked files contributes once. With \(n_j\) repositories carrying supplier label \(j\) and \(N=\sum_j n_j\) pairs, concentration is \(H=\sum_j(n_j/N)^2\)~\cite{rhoades1993hhi}. In March 2022 only two pairs were observable. Between 31 December 2023 and 1 December 2026, the number of contributing repositories grew from 51 to 217 and their distinct supplier pairs from 53 to 278. HHI fell from 0.857 to 0.348 (Figure~\ref{fig:hhi}). OpenAI appeared in 49 repositories at baseline and 148 at the endpoint, while its share of pairs fell from 92.5\% to 53.2\%.")
para("Of 194 pairs",r"Of the 227 associations gained between the two endpoints, 170 (74.9\%) came from repositories created after 2023. Those repositories supplied 72 OpenAI associations and 98 across seven other suppliers. Table~\ref{tab:round8_turnover} allocates the index change using endpoint-average shares (derivation in Appendix~\ref{sec:supplement}). Gains in later-created repositories account for $-0.407$ of the total change of $-0.509$.")
para(r"\paragraph*{Which suppliers",r"\paragraph*{Which suppliers appeared first?} For each repository we retained all labels at its first observed supplier match. OpenAI accounted for 78 of 108 first-observed pairs in repositories created through 2023 and 13 of 39 in repositories created in 2026 (Table~\ref{tab:round8_creation}). Bedrock accounted for 12 of the latter 39. Recent repositories have shorter follow-up, and a first observed label can represent an earlier integration.")
sub("Of 404 repositories created", "In a closer analysis of the shallow-screen subcohort, of 404 repositories created")
para(r"\paragraph*{Sensitivity to persistent",r"\paragraph*{Sensitivity to persistent supplier evidence.} Requiring a supplier match at both December endpoints selects 49 repositories in the expanded cohort. Within these projects, HHI fell from 0.852 to 0.790. A stricter series retains the 19 repositories with supplier evidence in all 16 quarters beginning in March 2023 (Figure~\ref{fig:common_hhi}). These restrictions select for early, persistent evidence. The larger change across the full cohort reflects the supplier mix of projects entering the series.")
save()
section("04_rq5")
sub("On 3 December 2026", "On 3--4 December 2026")
for a,b in [("all 1,258","all 1,391"),("1,258 READMEs, 2,033","1,390 READMEs, 2,175"),("2,267 source","2,500 source"),("Five repositories","Six repositories"),("remaining two candidates occurred in a build or configuration manifest and a source file, respectively","remaining three candidates appeared in a README, a build or configuration manifest and a source file"),("71 projects","74 projects"),("Of the 1,258","Of the 1,391"),("1,186 had","1,312 had"),("1,061 had","1,168 had"),("The 72 with","The 79 with"),("25 READMEs","29 READMEs"),(r"27 of the 72 projects (37.5\%)",r"31 of the 79 projects (39.2\%)"),("remaining 45","remaining 48"),("Among 943","Among 1,041"),("Only 403 earlier repositories","Across all three languages, 460 earlier repositories")]:sub(a,b)
save()
section("05")
sub("504 of the 526","557 of the 582")
sub("159 pairs from later-created repositories, 68 carried the OpenAI label and 91 were distributed across six","170 pairs from later-created repositories, 72 carried the OpenAI label and 98 were distributed across seven")
sub("reflect GitHub search categories and the shallow package detector.", "reflect GitHub search categories and unequal retrieval depth. The Java and C++ follow-up recovered 111 repositories under the original grammar and 22 through reviewed generation or inference code. Python retained its original screen. Estimating differences in language-specific adoption rates would require comparable follow-up across all three strata.")
save()
section("07")
sub("Of 547 repositories with Python extras","Of 547 shallow-screen repositories with Python extras")
para("Version histories",r"In the shallow-screen subcohort, 551 of 1,129 changed manifest intervals added packages while retaining the earlier set. Four recorded file moves preserved package evidence across paths. Across the expanded cohort of 1,391 repositories, OpenAI associations rose from 49 to 148 between the December endpoints, while their share fell from 92.5\% to 53.2\%. Repositories created after 2023 supplied 170 of 227 gained pairs. HHI fell from 0.857 to 0.348 overall and from 0.852 to 0.790 in the 49 repositories with supplier evidence at both endpoints.")
sub("Three of five","Three of six");sub("27 projects","31 projects");save()
section("08")
s=r"""\section*{Data Availability}
The Round~14 evidence package contains the December membership table, verified admission paths for the 148 Java and C++ repositories, the 97-repository cross-version audit, and the expanded attribute and supplier-history tables. File records identify the repository, commit and path. The replication scripts and aggregate credential counts accompany the observations. The packaged Round~13 evidence includes the historical benchmark and scoring logs, original static rules, Python traces, manifest histories, depth and rename audits, license reviews, and release-specific PyPI metadata. Replaying raw file screens requires the frozen caches or retrieval of the corresponding GitHub objects. The earlier disclosure outcomes come from the earlier study report.
"""
save()
section("09")
sub("377 identifiable country or territory values, 670 blank fields and 211 unresolved strings", "426 identifiable country or territory values, 727 blank fields and 238 unresolved strings")
sub("Among the 377 resolved repository observations, 136 listed the United States, 91 China and 22 Singapore","Among the 426 resolved observations, 153 listed the United States, 109 China and 24 Singapore");save()
for path,a,b in [
("figures/fig_screen.tex","The marker-positive stage contains 1,243 Python, ten Java and five C++ repositories.","The shallow screen admitted 15 Java and C++ repositories. Expanded retrieval admitted 126 under the original marker grammar and 148 with the reviewed generation and inference evidence included."),
("figures/fig_roles.tex","all marker-positive repositories","all expanded-cohort repositories"),
("tables/rq2_languages.tex","Java (10) & C++ (5)","Java (82) & C++ (66)"),
("tables/rq2_languages.tex","all marker-positive repositories","all expanded-cohort repositories"),
("tables/rq4_history.tex","in the fixed cohort","in the 1,258-repository shallow-screen subcohort"),
("tables/evidence_summary.tex","at four units of observation","at four units of observation in the shallow-screen subcohort"),
("figures/fig_histmodes.tex","in tracked paths.","in tracked paths of the expanded cohort."),
("tables/AI_KEYWORDS_TABLE.tex","Named dependency or supported import in selected files.","Named package evidence in selected files, supplemented by reviewed generation and inference implementations in the Java and C++ follow-up."),
("tables/december_implementation.tex","Repository-level evidence at the December commits.","Shallow-screen evidence at the December commits."),
("figures/fig_common_hhi.tex","43 with labels","49 with labels"),
("figures/fig_common_hhi.tex","18 with labels","19 with labels"),
("figures/fig_common_hhi.tex","All 18 had only OpenAI labels throughout. The final quarter (*) ends on 1 December.","The final observation is 1 December 2026."),
("figures/fig_hhi.tex","in the tracked cohort at the last observation of each quarter","in tracked files of the expanded cohort at 21 cutoffs")
]:edit(path,a,b)

