# ATLAS Round 16 pilot

Run **python score.py** from the extracted evidence archive to reproduce metrics.json and label_changes.csv using predictions.json. Python's standard library suffices. Scoring is offline.

## Repository attributes

We ranked the 36 historical positive repositories with labels for all three attributes by SHA-256 of the design seed, a colon, and the repository name. We selected the first 16. Rules and GPT used identical redacted excerpts from the pinned README and up to three implementation files. GPT also received the rule output. The prompt combined all three attributes in a single request. The model identifier returned by the endpoint was gpt-6-sol.

Predictions and reference labels use the numeric taxonomy in design.json. In label_changes.csv, add_correct means GPT added a reference label and remove_correct means GPT removed a label absent from the reference. Incorrect edits are the converse. Accuracy is relative to the historical reference, which predates the replay commits.

## Call-site fields

We sampled seven distinct repositories, one per observed SDK interface and base_url form combination in the linked Python call audit. The model received numbered excerpts around the import, constructor and marked generation call. Exact-match scores use the archived syntax-tree extraction as the reference. The seven sites measure agreement on explicit source fields. They do not measure call discovery, cross-file configuration resolution or serving-operator identity.

## Artifacts

design.json records the sampling seed, prompts, ordered cases, commits and SHA-256 hashes of the user messages. packets.jsonl contains the frozen redacted messages. predictions.json records the references, predictions, per-request usage, input hashes and the applicable rule outputs or Git blob IDs. The input hash covers the model identifier, system prompt and user message concatenated without a separator. Token counts sum the usage fields returned for the 23 successful decisions. All three attribute tasks share their 16 requests.

pilot.py documents packet construction and inference. Rebuilding packets from the ATLAS workspace requires the Round 10 static rules, archived snapshots and Round 15 retrieval code at the paths referenced there. For a new inference run, configure the API base through ATLAS_GPT_BASE and the credential through GPT_API. The offline scoring route needs neither.
