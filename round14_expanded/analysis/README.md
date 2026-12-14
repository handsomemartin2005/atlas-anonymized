# ATLAS Round 14 evidence

Extract the entire evidence ZIP. Run `python analysis/verify_release.py` with Python 3.9 or later from the extracted folder for offline checks of membership, cross-version overlap, attributes, supplier histories, deployment counts and the credential and license aggregates. No service credentials are needed for these checks.

The language-expansion ZIP includes the 1,391-row ID and commit list, reviewed implementation paths, eligibility decisions and their verification script. The 97-project audit ZIP links historical identities to December screening stages. Round 13 supplies the original 1,258 rows, the benchmark and the shallow-screen analyses, inside its Round 11 and Round 12 archives. Use the GitHub-ID overlap in the 97-project audit for the updated 431 and 460 totals.

The CSV files in this directory contain the expanded attribute tables and 21-date supplier series, 133 additional per-repository histories, mode counts, and first-association and turnover tables. The file index for new admissions covers the retained shallow files, the available README and a representative admission file at the December commit. Counts of unresolved credential candidates are aggregate only. The four new README license statements include a line number and scope. The seven repositories with neither a root file nor an identified GitHub license were reviewed.

Raw replay scripts use the ATLAS workspace layout described in common.py, the frozen SQLite snapshots, GitHub objects and the historical collectors. Run panel.py before current.py to populate metadata. display.py, history_tables.py and history_modes.py produce figures and tables in the Round 14 LaTeX project. The full retrieval steps need network access or populated caches. The independent offline check uses only the files included in this download.

