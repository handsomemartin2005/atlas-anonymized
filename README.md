
# ATLAS v2 (Clean Pipe-and-Filter + Ports/Adapters)

Fresh pipeline that **does not run old scripts**. It only **imports legacy data as seeds** (S00)
and then performs **confidence fusion** (S03) to output `final_repos.csv` and `final_repos_top.csv`.

## Quickstart
```bash
pip install -r requirements.txt
# Put any of your old outputs into ./legacy/ (e.g. repos_raw.jsonl, evidence_raw.jsonl, repo_scores.csv, issues_summary.jsonl)
python -m app.atlas --from 0 --to 3 --cfg configs/atlas.yaml
```
Outputs will be in `artifacts/reports/`.
