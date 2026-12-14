# December 2026 measurements

The input table contains one row per public GitHub repository. Group by query_language, the language search that returned each repository. For one Python query result the primary-language field was empty and Python was the largest language by bytes. The three-year push window spans 2023-12-01 through 2026-12-01 inclusive. Repositories had at least 1,000 stars.

The readme_screen column uses README text and release_screen also includes the repository name and topics. Keyword lists use a vertical bar as the delimiter. Short-only candidates matched at least one of yi, rag, or phi and no other keyword. The fields have repository-level units. Details such as deployment modes and verified supplier integrations require separate data.

The boundary sensitivity analysis replays the full matcher on the frozen READMEs. Only yi, rag, and phi require non-alphanumeric boundaries (ASCII letters and digits). The revised keyword list includes longer terms newly visible when overlapping short matches disappear. Use readme_boundary_by_repo.csv for individual decisions.

implementation_by_repo.csv covers every combined-screen candidate. The file table joins by repo_id and snapshot_sha. Join individual markers on repo_id, snapshot_sha, path and blob_oid. Manifest markers include optional and development dependencies. Source markers identify imports, require calls and header inclusions in the bounded file sample. The markers measure static package evidence. The prefix hash covers up to 400,000 bytes of each file. For a full-size file the Git blob identifier also verifies its bytes. Cells for files with no successful fetch represent missing observations.

Run `python scripts/update_screening.py` to regenerate the screening table and the README macros. Run `python scripts/update_implementation.py` to reconstruct the implementation table and manuscript counts. Both commands work from the manuscript project without network access. Build the paper with `latexmk -pdf main.tex`.

Run `python scripts/refresh_results.py` followed by `python scripts/plot_results.py` to regenerate the December RQ tables, Figures 2 through 6, derived data and timing macro before compiling. All figure data are observed counts. Uncertainty intervals are not used for these enumerations of a fixed snapshot.

| Files | Interpretation |
|---|---|
| benchmark_reference, benchmark_snapshots, benchmark_december_predictions, benchmark_predictions_normalized, rq1_metrics | Historical reference, December coverage and fresh rule predictions, archived prediction rows, and separately recomputed scores. File names have the .csv extension. |
| cohort_attributes, attribute_file_index, rq2_rq3_attributes | Repository, first-match context and language-level counts for the released rule groups. Each label is binary within a repository. The per-repository timing excludes collection and file I/O. |
| cohort_metadata, rq2_geography | Current public owner location reduced to a country or territory, root license filenames at the fixed commit, and GitHub's snapshot license field. Blank and unresolved locations have separate codes. |
| historical_commits, historical_path_evidence, historical_repo_observations, rq4_timepoints, rq4_modes | Cutoff, selected ancestor, file blob, parse status and observations for fixed paths. Dates run from 2022-03-31 to 2026-12-01, including the additional May 2026 cutoff. Each transition counts changes since the preceding observation. |
| rq5_governance | Aggregate static configuration and license indicators, stratified by the cloud-API rule. A zero is a finding about the sampled artifacts and the specified rule. |

Figure 1 reproduces the submitted workflow graphic. Figures 2 through 6 use the original panel dimensions and Times New Roman. The plotting script uses Matplotlib and NumPy. Figure 2 compares eligible and marker-positive repository counts. Figure 3 retains the original eight function columns. Figure 4 ranks suppliers by all-artifact matches. The quarterly first-observation table (rq4_quarterly_first_observations.csv) counts each repository--mode pair once, at its earliest observed match in the tracked paths. Existing/new refers to repository creation before/in the quarter of first observation. The first cutoff includes all pairs already observable on that date. May 2026 contributes to Q2 first observations. Figure 6 uses the last observed HHI in each quarter. The full 21-cutoff data remain in rq4_timepoints.csv and rq4_modes.csv.
