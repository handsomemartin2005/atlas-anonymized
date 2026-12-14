# Round10 numerical audit

Data paths below are relative to full_update/source/Data. The comparison column uses the frozen Round9 release. The evidence tables regenerated from the original prediction exports, serial log and source caches agree with that release. The revisions concern attribution, units and presentation.

## Tables 5 and 6

Table 5 uses the positive class for identification, and pooled repository–label pairs for attributes. TN equals 150 minus FP for identification; negative label pairs do not enter attribute F1. Macro-F1 averages reference-supported labels including zeros. The original prediction filename is the fixture plus .csv under benchmark/output. Each exported row retains its original row index. Source fingerprints are in rq1_archive/source_sha256.csv.

| Task | Method | n | Gold | Pred | TP | FP | FN | P % | R % | F1 % | Macro % | Supported | Prediction fixture |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| binary | RuleRegEx | 200 | 50 | 59 | 46 | 13 | 4 | 78.0 | 92.0 | 84.4 | — | 1 | llm_binary_method1_regex |
| binary | VanillaLLM | 200 | 50 | 71 | 44 | 27 | 6 | 62.0 | 88.0 | 72.7 | — | 1 | llm_binary_method2_llm_readme |
| binary | ATLAS | 200 | 50 | 51 | 45 | 6 | 5 | 88.2 | 90.0 | 89.1 | — | 1 | llm_binary_method3_llm_readme |
| function | RuleRegEx | 46 | 155 | 159 | 94 | 65 | 61 | 59.1 | 60.6 | 59.9 | 43.6 | 15 | func_eval_method1_regex |
| function | VanillaLLM | 46 | 155 | 71 | 61 | 10 | 94 | 85.9 | 39.4 | 54.0 | 38.9 | 15 | func_eval_method2_llm_url_deepseek_v4_pro_thinking_enabled |
| function | ATLAS | 46 | 155 | 89 | 78 | 11 | 77 | 87.6 | 50.3 | 63.9 | 54.1 | 15 | func_eval_method3_llm_readme_prompt_deepseek_v4_pro_thinking_enabled |
| load | RuleRegEx | 46 | 105 | 142 | 100 | 42 | 5 | 70.4 | 95.2 | 81.0 | 73.1 | 4 | loadmode_eval_method1_local_rules |
| load | VanillaLLM | 46 | 105 | 70 | 66 | 4 | 39 | 94.3 | 62.9 | 75.4 | 58.4 | 4 | loadmode_eval_method2_llm_url_deepseek_v4_pro_thinking_enabled |
| load | ATLAS | 46 | 105 | 89 | 82 | 7 | 23 | 92.1 | 78.1 | 84.5 | 65.0 | 4 | loadmode_eval_method3_llm_local_evidence_deepseek_v4_pro_thinking_enabled |
| supplier | RuleRegEx | 36 | 106 | 62 | 53 | 9 | 53 | 85.5 | 50.0 | 63.1 | 41.6 | 8 | api_eval_method1_local_regex |
| supplier | VanillaLLM | 36 | 106 | 113 | 68 | 45 | 38 | 60.2 | 64.2 | 62.1 | 43.9 | 8 | api_eval_method2_llm_url_deepseek_v4_pro_thinking_enabled |
| supplier | ATLAS | 36 | 106 | 74 | 63 | 11 | 43 | 85.1 | 59.4 | 70.0 | 48.4 | 8 | api_eval_method3_llm_local_evidence_deepseek_v4_pro_thinking_enabled |

The 12 scored rows reproduce Table 5 at its displayed precision. Repository counts are 50 positive and 150 negative. Attribute reference sizes are 155, 105 and 106 pairs; one speech-API record without a supplier ID is excluded consistently. Role TP are 78 (ATLAS) and 61 (VanillaLLM). On bundling the reference support is six and the recovered counts in method order are 4, 0, 0.

### Paired differences in percentage points

| Task | Contrast | Repos | Difference | 95% lower | 95% upper |
| --- | --- | --- | --- | --- | --- |
| binary | ATLAS minus RuleRegEx | 200 | 4.71 | -2.24 | 11.49 |
| binary | ATLAS minus VanillaLLM | 200 | 16.38 | 9.90 | 22.76 |
| function | ATLAS minus RuleRegEx | 46 | 4.06 | -6.46 | 14.34 |
| function | ATLAS minus VanillaLLM | 46 | 9.95 | -1.99 | 22.04 |
| load | ATLAS minus RuleRegEx | 46 | 3.56 | -1.28 | 8.46 |
| load | ATLAS minus VanillaLLM | 46 | 9.11 | 1.23 | 18.38 |
| supplier | ATLAS minus RuleRegEx | 36 | 6.90 | 1.02 | 12.76 |
| supplier | ATLAS minus VanillaLLM | 36 | 7.90 | -7.17 | 23.13 |

The analysis uses seed 20261202 and 10,000 draws of entire repositories with both predictions carried together. Only identification resamples positive and negative strata separately. These are pointwise percentile intervals conditional on the archived predictions. The deployment interval excludes zero for VanillaLLM and spans zero for RuleRegEx.

### Table 6 serial loops

The source is benchmark/output/function_loadmode_deepseek_ablation.log. Run-line numbers refer to the original UTF-16 log; progress.csv retains all extracted line numbers. F1 uses printed TP, predictions and reference size. The per-row median uses differences of successive cumulative integer-second readings.

| Task | Method | Log line | n | Gold | Pred | TP | Timed F1 % | Total s | Mean s | Median s |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| function | RuleRegEx | 4 | 46 | 155 | 190 | 106 | 61.4 | <1 | <0.022 | — |
| function | VanillaLLM | 359 | 46 | 155 | 71 | 61 | 54.0 | 552 | 12.0 | 11.0 |
| function | ATLAS | 412 | 46 | 155 | 89 | 78 | 63.9 | 979 | 21.3 | 19.5 |
| load | RuleRegEx | 465 | 46 | 105 | 65 | 60 | 70.6 | <1 | <0.022 | — |
| load | VanillaLLM | 798 | 46 | 105 | 70 | 66 | 75.4 | 1350 | 29.3 | 27.5 |
| load | ATLAS | 851 | 46 | 105 | 89 | 82 | 84.5 | 2199 | 47.8 | 44.0 |

The logged rule batches report 190 role predictions with 106 TP and 65 deployment predictions with 60 TP. Their saved prediction files have different totals (above). Whole-second progress readings bound both rule loops below one second. The role rule process reported an encoding error after scoring. Role model output errors are 1/46 and 2/46. Counting starts after benchmark loading and ends before output writes. Comparable historical timings cover these two tasks only.

### Table 7 · December replay

Reference and prediction totals were also reconstructed by refresh_results.py and checked against benchmark_reference.csv and benchmark_december_predictions.csv. In method order (repository, role, deployment, supplier), reference/predicted/TP are 50/126/49, 155/231/121, 105/55/47 and 106/31/29. F1 (%) is 55.7, 62.7, 58.8 and 42.3. All 50 historical positives are among 197 resolved snapshots. The 18.2 ms median uses already-loaded file bytes.

## RQ2–RQ5 and sensitivity denominators

| Finding | Round9 value checked (Round10 agrees) | Frozen source fields / derived tables |
| --- | --- | --- |
| Screening flow | 15,299 eligible; 11,655 README + 72 metadata = 11,727; 3,572 excluded. 9,428 with files = 8,170 without markers + 1,258 with markers; 2,299 without files. | repository_screening, implementation_by_repo, screening_by_language |
| Cohort and bounded screen | Python 1,243; Java 10; C++ 5. Bounded README replay 6,717. Manifest 1,159 + source 246 − both 147 = 1,258. | screening_by_language, readme_boundary_by_repo, implementation_by_repo |
| Targeted file depth | 48 repositories; 392 blobs; 12 per status. Extra markers in 3 previously file-free, 2 sampled negatives, 4 already positive, 0 exclusions. | depth_audit_repositories, depth_audit_files |
| Deployment paired micro-F1 | ATLAS − VanillaLLM +9.11 [1.23,18.38]; ATLAS − RuleRegEx +3.56 [−1.28,8.46] pp. | rq1_archive/prediction_fields, benchmark_reference, rq1_paired_differences |
| Timed deployment comparison | 29.3 and 47.8 s/repository from 1,350 and 2,199 seconds over 46 repositories. | rq1_archive/progress, rq1_archive/logged_totals |
| December replay | 197 snapshots; 50 historical positives; 18.2 ms post-load median. | benchmark_december_predictions, benchmark_reference, rq1_other_timing |
| Role and deployment co-occurrence | Inference: 798; runtime 526; API 153; none 193. Of the 526, 504 share a file; 22 occur only across files. | function_mode_joint, core_label_paths, attribute_file_index |
| Supplier breadth | 999 / 182 / 77 with zero / one / several labels. OpenAI 190 in implementation files, 486 in all artifacts. | cohort_attributes, integration_strategy, rq2_rq3_attributes |
| Python installation extras | 832 parsed root manifests; 547 with nonempty extras; 42 with at least two separately named backend options. | extras_coverage_audit |
| Traceable generation | 2,179 of 2,187 Python files parsed; 54 calls in 28 repos. Filename cues: 2 demo/example, 2 benchmark, 1 test, 49 unspecified. Explicit base_url: 27 sites, 17/21 OpenAI-interface repositories. | context_files, call_argument_audit, round5_constructor_options |
| Feature architecture | P1 11, P2 3, P3 4, Hybrid 2, P4 18; 13 P4-only. Call grades E1/E2/E3 = 28/14/12. | repository_feature_evidence, repository_backend_architecture, call_chain_evidence |
| Manifest transitions | 10,773 comparable adjacent path intervals; 1,129 changes across 601 repositories. Entry 303; expansion 551; contraction 133; empty 25; mixed 117. Expansion 48.8% of changed and 5.1% of comparable intervals. | historical_path_evidence, manifest_changes |
| First mode observations and renames | 776 distinct repository–mode pairs; 373 in the creation quarter and 403 later. Nine tracked-path disappearances; four recorded renames retained named packages. | rq4_quarterly_first_observations, fixed_path_audit, round8_rename_sources |
| Supplier concentration | 45 → 186 contributing repositories; 47 → 239 pairs; OpenAI 43 → 124 (91.5% → 51.9%). HHI 0.840 → 0.346. | historical_repo_observations, rq4_timepoints |
| Turnover and later-created group | 45 retained, 194 later-only, 2 lost; 159 later-only pairs from 115 later-created repositories. OpenAI 68, Bedrock 40, Gemini 24, Anthropic 20, DeepSeek 5, Mistral 1, Perplexity 1. | round8_endpoint_events, round8_turnover_by_date |
| HHI allocation | Later-created −0.404; continuing path −0.070; newly present −0.011; baseline unavailable −0.003; lost −0.005. Total −0.493 from unrounded indices. | round8_endpoint_events, round8_turnover_by_date |
| Continuing repositories | 396 at both dates: 325 both empty; 42 same nonempty; 26 empty-to-positive; 1 expanded; 2 lost only label. 33 gained pairs = 19 same path + 14 newly present path. Eight older repos lacked a baseline commit; two supplied a pair each. | round8_endpoint_repositories, round8_continuing_blob_audit |
| First-observed supplier by creation cohort | Through 2023, 2024, 2025, 2026: cohort/identified = 404/75, 272/46, 345/47, 237/29. OpenAI = 58/79, 28/59, 28/63, 11/36 pairs (73.4%, 47.5%, 44.4%, 30.6%). | round8_first_observations, round8_creation_cohorts |
| Fixed-member sensitivity | 43 positive at both endpoints: 0.833 → 0.766; 18 positive in all 16 quarters: OpenAI only, HHI 1.000. | round6_hhi_members, round6_hhi_suppliers, round6_hhi_support |
| Geography and RQ5 | 377 resolved, 670 blank, 211 unresolved owner locations. US 136, CN 91, SG 22. Environment-access syntax 71; root license file 1,186; identified license 1,061; neither 72. | cohort_attributes, cohort_metadata, rq2_geography, rq5_governance |

## Endpoints at full precision

| Event | Repositories | Net pairs | HHI allocation |
| --- | --- | --- | --- |
| baseline_unreachable | 2 | 2 | -0.003202867 |
| continuing_screened_path | 18 | 19 | -0.069750685 |
| created_after_start | 115 | 159 | -0.404174820 |
| lost | 2 | -2 | -0.004916317 |
| newly_present_path | 9 | 14 | -0.011226776 |
| retained | 43 | 0 | 0.000000000 |

Endpoint indices 0.839746491625 and 0.346475026698; exact change -62241136/126180289 = -0.493271464927. The signed event terms sum exactly using rational arithmetic.

## Editorial numbers

Nahar et al. contributed a dataset of 262 products and examined 30 for development practices and architecture (DOI 10.1109/ICSE55347.2025.00006, indexed abstract). The manuscript now identifies the 30 explicitly. The discussion's 91 other-label pairs equal 159−68 in the later-created group. No empirical score, count, label or denominator changed.
