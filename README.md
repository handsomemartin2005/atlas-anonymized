# Atlas Anonymous Artifact

This artifact contains the cleaned Atlas implementation and scripts needed to
recreate the paper workflow. It retains only one dataset file:
`data/final_repos_1036.csv`. Raw repository caches, benchmark annotations,
generated figures, model outputs, credentials, and local machine paths are not
included.

## Contents

- `atlas/`: reusable Atlas implementation.
- `scripts/`: end-to-end collection, fetching, analysis, benchmark, ablation,
  aggregation, plotting, and validation scripts.
- `benchmark/evaluate.py`: reusable metric utilities.
- `data/final_repos_1036.csv`: the released 1,036-repository table.
- `configs/atlas.yaml`: default relative paths.

## Script Inventory

- `scripts/collect_github_repos.py`: collect active GitHub repositories by
  language, stars, and recent activity.
- `scripts/fetch_github_artifacts.py`: fetch README files, dependency files,
  configuration files, and lightweight code samples.
- `scripts/build_candidate_manifest.py`: apply the LLM keyword filter to build
  the candidate manifest.
- `scripts/run_atlas_pipeline.py`: run Atlas on a local cache and export JSONL
  plus flat CSV reports.
- `scripts/run_rq1_benchmarks.py`: run rule, vanilla URL LLM, and Atlas local
  evidence benchmark methods.
- `scripts/run_model_ablation.py`: run model/provider ablations for LLM-based
  methods.
- `scripts/analyze_rq2_rq5.py`: aggregate adoption, implementation, evolution,
  security, and license counts.
- `scripts/plot_rq_figures.py`: generate paper-style aggregate figures.
- `scripts/validate_artifact.py`: verify the anonymity and data-retention
  constraints.

## Method Mapping

The implementation follows the paper pipeline:

1. Repository collection and keyword filtering:
   `scripts/collect_github_repos.py`, `scripts/fetch_github_artifacts.py`,
   and `scripts/build_candidate_manifest.py`.
2. LLM evidence extraction:
   `atlas/evidence.py` scans README files, dependency manifests,
   configurations, deployment files, and source code using `atlas/rules.py`.
3. Component resolution:
   `atlas/usage.py` normalizes framework, provider, model, runtime, and
   endpoint evidence using `COMPONENT_RULES`.
4. Usage characterization:
   `atlas/usage.py` infers load modes, suppliers, and functional roles.
   Optional LLM refinement is implemented in `atlas/llm_client.py`.
5. Risk analysis:
   `atlas/security.py` screens plaintext credential evidence and repository
   license risks.
6. Evaluation and ablation:
   `benchmark/evaluate.py`, `scripts/run_rq1_benchmarks.py`, and
   `scripts/run_model_ablation.py`.
7. RQ aggregation and plotting:
   `scripts/analyze_rq2_rq5.py` and `scripts/plot_rq_figures.py`.

## Setup

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

On macOS or Linux, activate the environment with:

```bash
source .venv/bin/activate
```

## Released 1,036 Repository CSV

```bash
python -m atlas.cli dataset-summary --csv data/final_repos_1036.csv
```

## Full In-The-Wild Workflow

Collect active repositories:

```bash
python scripts/collect_github_repos.py --languages Python,Java,C++ --min-stars 1000 --pushed-after 2023-08-01 --out artifacts/intermediate/github_repositories.csv
```

Fetch lightweight artifacts for the collected repositories:

```bash
python scripts/fetch_github_artifacts.py --manifest artifacts/intermediate/github_repositories.csv --out cache/repositories
```

Build the LLM-candidate manifest:

```bash
python scripts/build_candidate_manifest.py --repos artifacts/intermediate/github_repositories.csv --cache-root cache/repositories --out artifacts/intermediate/llm_candidate_manifest.csv
```

Run Atlas on the candidate cache:

```bash
python scripts/run_atlas_pipeline.py --manifest artifacts/intermediate/llm_candidate_manifest.csv --cache-root cache/repositories --reports-jsonl artifacts/reports/atlas_reports.jsonl --summary-csv artifacts/reports/atlas_summary.csv
```

Aggregate RQ2-RQ5 tables:

```bash
python scripts/analyze_rq2_rq5.py --repos data/final_repos_1036.csv --atlas-summary artifacts/reports/atlas_summary.csv --out-json artifacts/reports/rq_summary.json --out-csv artifacts/reports/rq_counts.csv
```

Generate figures:

```bash
python scripts/plot_rq_figures.py --repos data/final_repos_1036.csv --rq-counts artifacts/reports/rq_counts.csv --out-dir artifacts/figures
```

## Analyze One Local Repository

```bash
python -m atlas.cli scan --repo path/to/repository --repo-name owner/name --out artifacts/reports/owner_name.json
```

The JSON report contains confidence scores, normalized components, load modes, suppliers, functions, security findings, license findings, and evidence contexts.

## Recreate a Cache for the Released 1,036 Repositories

This step reconstructs a lightweight local cache from the released repository
list. It downloads only README files, dependency/configuration files, and a
small number of root or `src` code files.

```bash
python scripts/fetch_github_artifacts.py --manifest data/final_repos_1036.csv --out cache/repositories --limit 10
python scripts/run_atlas_pipeline.py --manifest data/final_repos_1036.csv --cache-root cache/repositories --limit 10
```

Set `GITHUB_TOKEN` in the environment if you need higher GitHub API rate limits.

## Optional LLM Refinement

Atlas can refine ambiguous rule-guided results with an OpenAI-compatible chat-completions endpoint. Credentials must be supplied only through environment variables.

OpenAI:

```bash
setx LLM_PROVIDER openai
setx OPENAI_API_KEY your_key_here
setx OPENAI_MODEL gpt-5.2
python -m atlas.cli scan --repo path/to/repository --repo-name owner/name --llm-refine
```

DeepSeek-compatible endpoint:

```bash
setx LLM_PROVIDER deepseek
setx DEEPSEEK_API_KEY your_key_here
setx DEEPSEEK_MODEL deepseek-chat
python -m atlas.cli scan --repo path/to/repository --repo-name owner/name --llm-refine
```

No API keys are stored in this repository.

## RQ1 Evaluation

Benchmark labels are not included in this package. Provide an external gold CSV
with a repository identifier column (`full_name`, `repo`, `repository`, or
`URL`) and task-specific gold columns.

Rule baseline:

```bash
python scripts/run_rq1_benchmarks.py --benchmark path/to/gold.csv --cache-root cache/repositories --method rule --out artifacts/benchmark/rule_predictions.csv
```

Vanilla URL-only LLM baseline:

```bash
python scripts/run_rq1_benchmarks.py --benchmark path/to/gold.csv --method vanilla-url --out artifacts/benchmark/vanilla_url_predictions.csv
```

Atlas local-evidence LLM method:

```bash
python scripts/run_rq1_benchmarks.py --benchmark path/to/gold.csv --cache-root cache/repositories --method atlas-llm --out artifacts/benchmark/atlas_llm_predictions.csv
```

Evaluate any prediction table:

```bash
python benchmark/evaluate.py --gold gold.csv --pred predictions.csv --id-col full_name --gold-col gold_labels --pred-col predicted_labels
```

Labels may be separated by `|`, `,`, `;`, or whitespace.

## Model Ablation

```bash
python scripts/run_model_ablation.py --benchmark path/to/gold.csv --cache-root cache/repositories --method atlas-llm --combo deepseek:deepseek-chat:enabled --combo openai:gpt-5.2
```

## Data Policy

Only `data/final_repos_1036.csv` is included. All raw repository contents and generated intermediate outputs must be recreated by the user if needed.

## Artifact Validation

```bash
python scripts/validate_artifact.py --root .
```
