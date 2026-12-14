# Round10 reproduction audit

## Frozen baseline

The release began with the 22-page Round9 PDF containing Listing 1. Every archived member was compared to the same file in the source directory before edits. The intake ledger is verification/freeze/inventory.csv. The local freeze directory retains a complete copy of the input archive.

| Input | SHA-256 |
|---|---|
| Round9 PDF | ab480d628523ed9c636d9c04a01e99966581050a7d8bb9f106c9be83683138bb |
| Round9 replication ZIP | 6ca3d10dd70a2151c4c5375db1056340368ef97ed490db5a1552674846c2168c |
| Figure 1 PDF | d1b7bff7789e3fc49a9e2037e5dc362c07934373839f835eedb2ddf32e625f06 |
| Packaged static rule file | cbd862ab7f869a3b5fff6972501516671e46402485ae98fa94ebdbd7c8b4f660 |

Before polishing, the frozen ZIP was extracted into an empty temporary directory. Running `python reproduce.py` from full_update/source exited 0; all 22 page rasters matched Round9. verification/baseline-clean.json records the independent PDF hash.

## Executed evidence checks

| Operation | Inputs and outcome |
|---|---|
| Historical benchmark extraction | `python full_update/collection/extract_rq1_archive.py ATLAS_WORKSPACE SUBMISSION_ZIP` reread the 12 original prediction exports, the UTF-16 serial log and reference files. Extracted fields, counters and recorded SHA-256 list matched the frozen archive. No model calls. |
| Numerical replay | `python full_update/source/scripts/round7_benchmark.py` and the three verification scripts reconstructed benchmark, call, cohort and history measurements; all exited 0. Paired bootstraps reuse the archived predictions. |
| Pinned case checks | `python full_update/source/scripts/round9_cases.py --blob-dir verification/pinned` matched all 52 excerpts against eight Git blob identities and validated references on 13 routes. Both Listing 1 excerpts were compared after dedenting. |
| Continuing files | `python full_update/source/scripts/round8_blob_audit.py HISTORY_CACHE IMPLEMENTATION_CACHE` reread complete Git blobs from the two original read-only SQLite databases. The resulting 19-row CSV was byte-identical to Round9. The external databases are required for this optional raw-file replay. |
| Literature | Crossref metadata and OpenAlex indexed abstracts retrieved for nine DOI-bearing publications. Author order, titles, venues, year and pages checked against reference.bib (Decan uses its print issue year). Two other references were checked at the GitHub REST documentation and the RePEc record of Rhoades's 1993 Federal Reserve Bulletin article, 79(3), 188–189. All 11 cited keys equal the BibTeX and rendered bibliography key sets. |
| Architecture and anonymity | Figure 1 SVG matched the submitted ESEM ZIP and the figure assets matched Round9. The collection helper imports the packaged static rules without a machine-specific desktop path. Anonymous placeholders appear in the PDF author field and author block. Text and PDF metadata were checked for local paths and email addresses. |

## Clean release build

Environment: Windows build 26200, Python 3.11.9, NumPy 2.4.4, Matplotlib 3.10.9, PyMuPDF 1.28.2, TeX Live 2026, latexmk 4.88, pdfTeX 1.40.29. The build uses installed TeX packages and fonts. Commands run in full_update/source after extracting the candidate release into a new temporary directory:

1. `python reproduce.py`
2. `python ../../verification/check_numbers.py`
3. `python ../../verification/validate_round6.py`
4. `python ../../verification/validate_round8.py`
5. `python scripts/round9_cases.py --blob-dir ../../verification/pinned`

All five exit codes were 0. Six derived tables were removed first, including the saved-prediction, timed-run, co-occurrence, case, endpoint and creation-cohort tables. All 164 input-tree files matched their release SHA-256 after regeneration. The routine build uses frozen records. HTTP and HTTPS proxy settings pointed to loopback port 9 during this check. Remote GitHub retrieval and DOI lookups are separate operations.

The delivered and rebuilt PDFs have 21 pages. Every page matched in rendered pixels, extracted text and ordered URI/page link targets. The PDF files have different byte hashes across builds. The PDF copied into the distributed ZIP is byte-identical to the delivered file.

| Output | SHA-256 |
|---|---|
| Delivered Round10 submission candidate | 5c34e0ac7f2be6bdb1a756346f41749c852c692c9b4b4008fa6f64644218930f |
| Independent clean build of the candidate source | e71ba306bf5f8a1d4f0536ae30d36db35fa44197fe33864627d88844769ba5d7 |

Final TeX log: zero overfull boxes, undefined references/citations or duplicate labels; two underfull horizontal boxes and eight underfull vertical boxes. These are spacing diagnostics. Render inspection covered the text pages, the 8 figures, 16 tables, Listing 1 and the final-page equation. An intermediate command-line invocation with a relative output-directory option failed in PowerShell; the corrected invocation passed the absolute output path directly to latexmk. The clean build above uses the release's normal entry point.

verification/round10-clean.json contains the machine-readable result. The distributed clean-build transcript redacts local user and working directories. The local verification directory also retains the original logs. The 112-row claim/evidence matrix and the numerical ledger can be regenerated with `python verification/evidence_report.py` from the package root.
