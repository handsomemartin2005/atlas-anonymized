# RQ1 benchmark audit

The Round7 manuscript uses the batch selection already made in Round6. Its effectiveness table can be regenerated from original prediction fields. The historical model runs, the December static replay and the separate role-review telemetry have different units and timing boundaries. Only the December replay has pinned December commits. Round7 reruns the analysis offline. All reference labels come from the archived benchmark.

## What each method received

| Task | RuleRegEx | VanillaLLM | ATLAS |
|---|---|---|---|
| Repository identification | Name, URL and cached README searched by regex | The saved file is named llm_binary_method2_llm_readme.csv. The surviving llm_binary.py routes M2 to the name-and-URL prompt and would write method2_llm_url. No historical request payload resolves the conflict. | The unsuffixed README run uses the repository identity and available README. 132/200 output reasons carry the driver’s missing-README prefix. |
| Functional roles | Patterns on the cached README | Repository URL, task instructions and candidate role names | Up to 4,000 README characters and component-to-role hints. The driver returns an empty set for fewer than 120 stripped characters. |
| Deployment | Local artifact rules | Repository URL and deployment-label instructions | Available README plus selected dependency and code excerpts. The driver permits up to four dependency and four code excerpts of 1,200 characters each. |
| Supplier | Supplier patterns on the README, dependency files and source | Repository URL and supplier vocabulary | Up to 2,200 README characters, ten cached file blocks and six source blocks, each excerpt capped by the driver. |

The attribute files selected for both LLMs specify DeepSeek V4 Pro with thinking enabled. The function and deployment command log corroborates this choice. The supplier batch summary identifies the same setting. Model temperature in the surviving callers is 0.1. Exact historical service revisions, dates, request payloads, cache bytes at execution and successful URL retrieval are unverified. The binary files lack matched model metadata. The three method names identify the benchmark procedures. In particular the role variant of ATLAS supplies README evidence and hints, whereas the deployment variant builds a multi-file evidence bundle.

The extraction script validates the original 200 benchmark rows against the saved 50-positive and 150-negative lists. It checks the historical reference fields and the URL/repository join. The analysis requires one output per method for each eligible repository. Attributes use reference-positive repositories with at least one identified label. All supplier files include one additional row for Artrajz/vits-simple-api with a speech-API note and no vendor ID. Its empty predictions and ambiguous reference are excluded for all three methods. The scored supplier set has 36 repositories and 106 pairs. Archived supplier summaries using 37 rows and 107 units have a different denominator.

## Submitted-table reconciliation

The two verbatim TeX tables from the supplied submission ZIP are in Data/rq1_archive as text. The 12 selected comparisons are in rq1_submission_reconciliation.csv. The inherited archived_vs_submission_counts.csv also covers the alternative saved configurations.

| Task | Submission F1 in method order, % | Recomputed selected files, % |
|---|---|---|
| Repository identification | 84.40 / 72.73 / 89.11 | 84.40 / 72.73 / 89.11 |
| Functional roles | 59.87 / 60.58 / 70.42 | 59.87 / 53.98 / 63.93 |
| Deployment | 49.33 / 68.54 / 84.97 | 80.97 / 75.43 / 84.54 |
| Supplier | 60.36 / 47.67 / 71.74 | 63.10 / 62.10 / 70.00 |

Four selected rows agree with the submitted predicted, correct and reference totals. Equal totals do not uniquely identify predictions. The submission typeset rule-based identification recall as 82.00%. Its 46 true positives out of 50 give 92.00%, consistent with the reported F1. The submitted deployment rule had 45 predictions and 37 correct. The selected rule output contains 142 and 100, respectively. The displayed historical gap was 35.64 points. The selected paired result is 3.56 points. The submission’s deployment VanillaLLM counts also match a separate Flash thinking-disabled file. Using that file alongside the Pro thinking-enabled ATLAS file would mix model settings. The alternate explicitly named Pro thinking-enabled binary ATLAS file gave 43 true positives among 60 predictions (78.18% F1), versus 45 among 51 for the unsuffixed file.

## Statistical unit and error handling

The effectiveness CSV reports pooled precision, recall and F1, confusion counts and exact-set matches. Binary uses the positive class. Attribute micro metrics count all labelled repository–category pairs. Macro-F1 gives equal weight to each category with positive reference support and assigns zero F1 to an unrecovered supported category. The per-category CSV gives descriptive names, support, false positives, false negatives and F1 for the entire vocabulary, including categories with zero support. Paired intervals resample complete repositories within each task, keeping both methods’ predictions together. Binary resampling preserves the designated positive and negative counts. The 2.5th and 97.5th percentiles describe benchmark sampling variability conditional on the stored predictions. They exclude uncertainty from rerunning the model and from historical reference drift.

The raw function files record errors in the reason column. The earlier normalized generic logged_error field only inspected a separate error column. Round7 reads both fields and retains the archived empty predictions on all three affected rows. The cohort-level error fractions are 1/46 for VanillaLLM and 2/46 for ATLAS on roles. The other selected model files encode zero row errors. A final-row error fraction does not measure failures per API attempt, as retries can succeed. The 132 missing-README markers concern the binary ATLAS input and are distinct from exceptions.

## Recoverable efficiency

| Batch | Measurement boundary | Coverage |
|---|---|---|
| Function and deployment benchmark | Serial repository loops, including local evidence assembly where applicable, response wait and parse. Dataset loading, upstream downloads, metric aggregation and final file writing fall outside the loop. | Six loops of 46. Each LLM loop has all 47 cumulative readings, including zero. The final readings give the total. Differencing adjacent integer-second readings yields approximate per-row medians. |
| Identification and supplier benchmark | No comparable timer in the inspected outputs and batch summaries | Scored outputs and final-row errors are available. Stage times, tokens and invoices for these runs are unavailable. |
| December static replay | Scoring after file bytes were loaded | 197 repositories, 6.560 seconds summed scoring time, mean 33.3 ms and median 18.2 ms. |
| Separate historical role review | Reported row time and reported model time in a different pipeline run | 974 rows, mean row time 21.89 s and median 19.84 s. Of these, 971 report 1,690,050 input and 592,916 output tokens, totalling 2,282,966. Reasoning tokens are part of output. Two rows record an error. |

The role and deployment model timings can be linked by command, output filename, model setting and matching aggregate counts. The logged rule runs give 190 predictions / 106 correct for roles and 65 / 60 for deployment. The selected files give 159 / 94 and 142 / 100. Their row-level linkage to the timed run fails. The efficiency table therefore prints the rule F1 from the log. Both rule loops finish inside the first displayed second. A rule median is unrecoverable at this resolution. The role rule process subsequently encounters a console encoding exception at the status print after scoring. A process exit and a repository-level prediction error are separate events.

The returned benchmark records lack itemized evidence-extraction, component-resolution, model, complete end-to-end, billed tokens, and API-cost fields. The rules incur no inference API fee. No price has been imputed for either model. The separate role-review file supplies context for token volume only. The empirical December study used the static procedure.

## Reproduction

Run `python reproduce.py` from full_update/source. The RQ1 analysis alone is `python scripts/round7_benchmark.py`. Both commands run offline. The Data paths below are relative to that source directory.

| File | Contents |
|---|---|
| Data/rq1_archive/prediction_fields.csv | Original reference and prediction fields, repository ID, input cues, output sequence and error flags for the 12 selected files, including out-of-scope rows. |
| Data/rq1_archive/progress.csv and logged_totals.csv | Selected log counters with original line numbers and aggregate counts from the same command. |
| Data/rq1_archive/source_sha256.csv | Original driver, prediction, log, summary, historical telemetry and reference fingerprints. |
| Data/rq1_effectiveness.csv and rq1_archived_per_category.csv | Task-level and labelled per-category scores. |
| Data/rq1_paired_differences.csv | Conditional paired F1 differences and percentile intervals in percentage points. |
| Data/rq1_efficiency.csv and rq1_other_timing.csv | Same-task benchmark timing coverage and separate contextual measurements. Empty stage fields denote missing measurements. |
| Data/rq1_submission_reconciliation.csv | Selected prediction counts against the submission. |

With the original local materials, `python full_update/collection/extract_rq1_archive.py PATH_TO_ATLAS PATH_TO_SUBMISSION_ZIP` repeats the field extraction. The distributed records omit free-text model rationales, client configuration and absolute host paths.
