# ATLAS 首轮修订

以 2026 年 5 月 19 日的送审 PDF 为审计对象，以同题 LaTeX 压缩包为可编辑底稿。压缩包的主表与送审 PDF 相符，底稿的逐页同版本性未证实。稿件保留了待追溯的部分 RQ1、RQ3、RQ4 和 RQ5 历史结果，详见数值差异表。

| 交付 | 文件 |
| --- | --- |
| 材料盘点、缺失项 | [inputs.md](inputs.md) |
| 数值差异、处理状态 | [numeric_audit.md](numeric_audit.md) |
| 标签、统计单位、参考集来源 | [protocol.md](protocol.md) |
| 最小实验矩阵、人工任务、调用估计 | [experiments.md](experiments.md) |
| 15 项任务和审稿意见处理状态 | [status.md](status.md) |
| 修订稿 | [PDF](ATLAS_round1.pdf) · [LaTeX](manuscript/main.tex) · [文本差异](manuscript.diff) |
| 样本流 | [逐仓库 CSV](results/repository_sample_flow.csv) · [总数](results/audit_summary.json) |
| Benchmark | [指标](results/benchmark_metrics.csv) · [逐标签](results/benchmark_per_label.csv) · [与送审表对照](results/benchmark_vs_submission.csv) · [配对区间](results/benchmark_paired_deltas.csv) |
| 逐项证据 | [参考标签](results/benchmark_reference.csv) · [逐仓库预测](results/benchmark_predictions_normalized.csv) · [缺失记录](results/benchmark_coverage_gaps.csv) · [二分类分歧](results/benchmark_binary_errors.csv) |
| 实证重算 | [图 3 源数据](results/figure3_source.csv) · [语言内功能比例](results/language_function_counts.csv) · [功能与部署共现](results/function_mode_cooccurrence.csv) |
| 人工复核 | [100 个候选的抽样名单及本地缓存提示](results/positive_review_pending.csv) |

## 从历史记录复算

在 ATLAS 项目根目录使用 PowerShell 执行以下命令。前两个命令读取保存的本地预测和样本，生成统计与图 3。第三个命令以送审 PDF 第 4 页为底图更新图 1。Matplotlib 和 PyMuPDF 分别用于绘图和 PDF 处理。

```powershell
python revision_2026-12-01/audit.py --released-csv 'C:/Users/A/Desktop/论文冲刺阶段/DSN/atlas-anonymized-7A8E/data/final_repos_1036.csv'
python revision_2026-12-01/plot_functions.py
python revision_2026-12-01/update_overview.py 'C:/Users/A/Downloads/esem26-paper192.pdf'
Push-Location revision_2026-12-01/manuscript
latexmk -pdf -interaction=nonstopmode -halt-on-error '-outdir=../qa' main.tex
Copy-Item ../qa/main.pdf ../ATLAS_round1.pdf
Pop-Location
```

`--released-csv` 可省略，届时跳过匿名数据表与本地工作表的仓库 ID 核对。[输入校验值](results/input_hashes.csv)记录了本次复算所读文件的 SHA-256。文本差异以原 ZIP 为基线，图 1 和图 3 的新增二进制图表由对应脚本生成。

## 重新运行完整流程

匿名包的 README 给出了从采集、缓存、筛选、ATLAS 到基准评估及报告的命令入口。重跑送审实验需要原始样本清单、每仓库快照 SHA、保存的标签或裁决、实际使用的运行版本和模型配置。直接按脚本重新采集会产生新的 GitHub 样本。当前项目的 `python -m app.atlas --from 0 --to 3 --cfg configs/atlas.yaml` 是导入 legacy 数据后汇总的入口。匿名包的 `scripts/run_rq1_benchmarks.py` 是按外部参考标签和缓存运行方法的入口。付费调用前需给出可运行的模型配置和预算。
