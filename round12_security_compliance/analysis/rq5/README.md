# RQ5 evidence

The repository snapshot date is 1 December 2026. The RQ5 review and the release-specific PyPI license checks took place on 3 December 2026.

Run the following from the project root with Python 3.11 or later and the packaging module installed. When extracting the evidence ZIP separately, pass absolute paths for both inputs.

    python round12_security_compliance/analysis/rq5/replay.py --release round10_submission_candidate --cache revision_2026-12-01/github_refresh_2026-12-01

The release contains the frozen cohort tables and released static detector. The local cache supplies the commit-bound README and implementation SQLite databases. The default calculation runs offline. The optional --refresh-pypi flag fetches license fields for the exact releases named in the dependency review.

* counts.csv counts repositories once per measure, except measures explicitly labeled as files or releases. Five repository-level credential matches comprised three README examples and two unresolved cases. The latter have no verification of validity or maintainer confirmation in this analysis.
* readme_license_review.csv records line references for 25 affirmative licensing statements among 72 projects lacking both a named root license file and a recognized GitHub label. The review looked for named terms covering the project or its own artifacts. A third-party attribution or a badge alone did not qualify. Eight manifests also supplied a named license, six in the same repositories. The 45 remaining repos are unresolved within these checks.
* dependency_pins.csv links 13 manifest observations in 12 repositories to exact releases. One repository listed a release in two files. release_licenses.csv preserves the version-specific PyPI license fields and source URLs. The two-package check covers exact direct pins in requirements.txt and the project.dependencies field in pyproject.toml. The evidence establishes the declared dependency and the release terms. Distribution, license election and performance of obligations require separate evidence.
* The historical counts and disclosure outcomes come from section 4.6, pp. 15–16, of esem26-paper192.pdf (SHA-256 926885bdf43fa034d7d4a34b316416b86620c67d6ff8855a2571b0537d393aa6). The two percentages use the manuscript's stated denominator of 1,036 and are rounded to one decimal place. The overlap total of 403 uses the Python, Java and C++ marker-positive counts of 399, 1 and 3 in the Round 11 previous-release overlap table.
