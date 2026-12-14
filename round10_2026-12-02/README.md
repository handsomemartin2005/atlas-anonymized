# ATLAS Round10

The manuscript is ATLAS_Round10.pdf. The cohort cutoff is 1 December 2026. Revision 10 was prepared on 2 December 2026. The complete manuscript tree, images, bibliography and class are in full_update/source.

From that directory run `python reproduce.py` to build build/main.pdf. Python 3.11, NumPy, Matplotlib, Times New Roman and TeX Live with latexmk, pdfLaTeX and BibTeX were used. Figure 1 uses the original artwork. The source-case diagram is available in PDF and editable draw.io form. Eight pinned case files in verification/pinned support offline line and blob checks with `python scripts/round9_cases.py --blob-dir ../../verification/pinned`.

ROUND10_CHANGELOG.md maps the 22 input pages to the 21 final pages. NUMERICAL_AUDIT.md records denominators, raw benchmark counts and endpoint arithmetic. CLAIM_EVIDENCE_MATRIX.csv links claims and routes to their records. REPRODUCTION_AUDIT.md records the executed builds and UNRESOLVED_ITEMS.md identifies outstanding evidence gaps. The original prediction and timer provenance is indexed by RQ1_AUDIT.md and the empirical observations by EVIDENCE.md.
