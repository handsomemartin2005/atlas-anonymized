# ATLAS revision 11 evidence

The evidence ZIP contains the revision 10 replication archive, the new analysis records, the five confirmed destination blobs, and a minimal projection of the two historical language crosswalks. Extract the enclosed baseline ZIP into a directory named `baseline` at the evidence-package root. All commands below start from that root.

```text
python -m zipfile -e ATLAS_Round10_replication.zip baseline
python analysis/recheck.py baseline --historical-workspace historical_crosswalk
python analysis/rename_replay.py baseline
python analysis/quarter_figures.py baseline output_figures
```

Python 3.11 was used. The marker parser uses tree-sitter 0.20.4, tree-sitter-languages 1.10.2 and PyYAML. The collection modules also import requests and pycountry. Figure generation uses Matplotlib and NumPy. The basic recheck uses only the Python standard library.

## Source and units

- `language_flow.csv` counts December search strata and replays the source-file cap, retaining all selected manifests. `previous_release_overlap.csv` follows repositories in the old release forward, grouped by their old language. The historical crosswalk input contains only fields required for this calculation.
- `depth_extension_repositories.csv` and `depth_extension_files.csv` are the 45 added repositories and their additional paths. The baseline archive contains the first 48. `depth_yield.csv` combines both rounds by language and original screening status. For fresh retrieval run `python analysis/expand_depth.py baseline` in a copy with the two extension CSVs removed. The script reuses completed rows when present. Network access to GitHub is needed for new retrieval. GitHub CLI authentication is used as a fallback for the public API rate limit.
- `hhi_influence.csv` removes one supplier-positive repository and all its pairs at a time at each endpoint. `rename_observations.csv` records the five missing-path snapshots, destination IDs and scoped labels. `rename_series.csv` gives fixed-path and rename-aware counts for all 21 cutoffs. The supplied destination blobs support offline re-scoring.
- `evidence_scope_predictions.csv` has three input conditions for each of 46 matched repositories. `evidence_scope_scores.csv` pools their final historical labels and predictions. Re-extraction from the original local benchmark cache uses `python analysis/benchmark_evidence.py baseline PATH_TO_BENCHMARK_SQLITE3`. These outcomes measure agreement with historical references at later commits.
- `ast_coverage.csv` counts files and repositories. `factory_calls.csv` has a header and no additional call rows. The one eligible direct-return factory yielded no new generation chain. Re-reading the original implementation cache uses `python analysis/wrapper_check.py baseline PATH_TO_IMPLEMENTATION_SNAPSHOT_SQLITE3`. This check covers the explicit factory form described in the paper.
- The raw benchmark and implementation SQLite caches are needed only for the optional re-extractions. The released records are sufficient to inspect the measured outcomes. No LLM call was used in these new checks.
