# Round10 submission candidate

The baseline PDF has SHA-256 7961ded7d30378bf708964f553a1c96de3a48ea5c2eefd1646492497aa2a7898. The candidate is a separate release of revision 10. The candidate clarifies the sources in Tables 5 and 6, removes four redundant sentences from RQ1 and RQ3, and specifies the traced feature in the P1 definition.

| Check | Candidate page | Result |
|---|---|---|
| Effectiveness and timing provenance | 1, 6, 7 | The two captions begin with **Saved prediction files** and **Timed scoring logs**. Table 6 uses counts printed by each timed serial run. The abstract ties 47.8 and 29.3 s/repository to the archived deployment scoring loops. The printed numeric rows match the baseline. |
| Credential guard | 11–12 | AgentLaboratory commit d9017d9, inference.py lines 35–40. After the OpenAI environment fallback, the guard tests whether both the OpenAI and Anthropic arguments are None before dispatch. The manuscript describes that condition in source. No failed request is asserted. |
| Endpoint allocation | 14–16 | The later-created group contributes 159 of 194 later-only pairs from 115 repositories. Table 12 and the accompanying sentence assign −0.404 under the symmetric endpoint arithmetic; the full change rounds to −0.493. |
| HHI formula | 21 | Inspected the rendered equation, endpoint indices, event-group subscript, means, summation and following interpretation. The definitions and equation appear on one page. |
| Anonymous PDF, bibliography and supplement | 1, 18–21 | PDF author block and metadata are anonymous. All 11 cited keys match the bibliography and rendered entries. Data Availability names revision 10, the correct ZIP and the 1 December dataset cutoff. The distributed PDF matches the PDF inside the ZIP. |

The clean build is documented in REPRODUCTION_AUDIT.md. SHA256SUMS.txt accompanies the two final release files. Independent December annotations remain with the author. Venue-specific template, page limits and supplementary-material rules require the selected conference edition and track.
