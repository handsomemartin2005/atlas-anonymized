# December 2026 screening data

The input table contains one row per public GitHub repository. Group by query_language, the language search that returned each repository. For one Python query result the primary-language field was empty and Python was the largest language by bytes. The three-year push window spans 2023-12-01 through 2026-12-01 inclusive. Repositories had at least 1,000 stars.

The readme_screen column uses README text and release_screen also includes the repository name and topics. Keyword lists use a vertical bar as the delimiter. Short-only candidates matched at least one of yi, rag, or phi and no other keyword. The fields have repository-level units. Details such as deployment modes and verified supplier integrations require separate data.

The boundary sensitivity analysis replays the full matcher on the frozen READMEs. Only yi, rag, and phi require non-alphanumeric boundaries (ASCII letters and digits). The revised keyword list includes longer terms newly visible when overlapping short matches disappear. Use readme_boundary_by_repo.csv for individual decisions.

implementation_by_repo.csv covers every combined-screen candidate. The file table joins by repo_id and snapshot_sha. Join individual markers on repo_id, snapshot_sha, path and blob_oid. Manifest markers include optional and development dependencies. Source markers identify imports, require calls and header inclusions in the bounded file sample. The markers measure static package evidence. The prefix hash covers up to 400,000 bytes of each file. For a full-size file the Git blob identifier also verifies its bytes. Cells for files with no successful fetch represent missing observations.

Run `python scripts/update_screening.py` with Python 3 and matplotlib to regenerate Figure 2, Table 5 and the README macros. Run `python scripts/update_implementation.py` to reconstruct the implementation table and manuscript counts. Both commands work from the manuscript project without network access. Build the paper with `latexmk -pdf main.tex`.
