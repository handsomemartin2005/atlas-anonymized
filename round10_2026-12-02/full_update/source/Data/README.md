# Frozen inputs and derived tables

All December repository tables use GitHub repository ID and commit SHA. Repo-language denotes the GitHub search stratum. The population, parallel boundary sensitivity analysis and shallow file sampling are documented in Study Design. Empty observations retain their missingness status.

| Scope | Data and units |
|---|---|
| Screening | repository_screening, readme_boundary_by_repo and screening_by_language identify eligibility, README and metadata decisions. implementation_by_repo, implementation_files and implementation_markers record access and exact package locations. |
| Benchmark | benchmark_reference, benchmark_snapshots and benchmark_december_predictions join on repository name. benchmark_predictions_normalized is the archived run-level input. rq1_metrics, rq1_december_per_label and benchmark_macro provide metrics and support. archived_vs_submission_counts distinguishes historical aggregate counts from saved fixtures. |
| Same-snapshot checks | benchmark_same_snapshot_checks records current artifact markers and calls at all 197 accessible benchmark commits. benchmark_disagreement_ledger joins this mechanical cross-check to the two prior binary signals. Human review is outstanding. |
| Evidence scope | cohort_attributes and attribute_file_index retain repository assignments, source type, path and context range. rq2_rq3_attributes gives both all-artifact and implementation counts by language. implementation_files can have partial parses. |
| Joint analyses | function_mode_joint counts repository-level intersections among implementation-file roles, modes and supplier breadth. integration_strategy has one row per cohort repository. named_install_options maps separately named project extras to backend families. Missing rule labels and call sites are unresolved observations. |
| Calls | context_files gives all sampled Python files in the cohort and parsing status. context_calls gives constructors and actual method calls with line locations. Explicit constructor options can redirect requests. A method call in a file can be optional, an example or a test. |
| Depth | depth_audit_repositories and depth_audit_files record a deterministic 48-repository check outside the original sampled paths. New files may be at the root or nested. Counts describe the audit sample. One tree was truncated. |
| Time | historical_commits, historical_path_evidence and historical_repo_observations identify cutoffs, ancestors and path observations. rq4_timepoints and rq4_modes give point counts. rq4_quarterly_first_observations counts each repo--mode pair once. manifest_changes counts changes across adjacent scored observations of a continuing manifest. path_move_checks records bounded diff coverage and verified destination markers. |
| Cases | case_evidence connects the examples to versioned path and blob IDs. For a rename, the compare endpoints and both paths appear in path_move_checks. |
| Supplement | cohort_metadata and rq2_geography record owner-location and license observables. rq5_governance counts credential-read syntax and top-level licensing indicators. |

The parent directory contains reproduce.py. All counts in the paper derive from the frozen observations. constructor_fields.csv records keyword names and argument shapes at the pinned constructors. round5_constructor_options.csv gives each predicate and its eligible scopes. round5_hhi_members.csv and round5_hhi.csv document the two-cutoff sensitivity analysis.
