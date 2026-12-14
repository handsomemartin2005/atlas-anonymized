# ATLAS GitHub 数据更新

本批次于 2026 年 12 月 1 日采集 GitHub 公开仓库，主语言限定 Python、Java、C++，星数至少 1,000，最近推送日期为 2023-12-01 至 2026-12-01（GitHub UTC 日期）。星数和最近推送采用匿名复现包的实现。查询按互不重叠的星数区间划分，每段读取所有可分页结果，以 GitHub 仓库 ID 去重。GitHub 的搜索索引在采集期间可能变化，各分段的报告数、实际取回数与时间保存在搜索台账。

README 通过 API 解析到默认分支的提交 SHA。对于根目录下没有可用 README.md 的仓库，按同一 SHA 查询 GitHub 的首选 README。每份 README 读取最多 500,000 字节，内容及状态存于 SQLite。使用匿名复现包的原关键词字典和大小写无关子串匹配。送审论文按 README 筛选，匿名复现脚本还匹配仓库名和 topics，本轮分别导出两种候选表。候选表示命中关键词，后续 ATLAS 分析确定集成属性。

| 文件 | 内容 |
| --- | --- |
| [github_repositories.csv](github_repositories.csv) | 新的公开仓库抽样框 |
| [search_ledger.csv](search_ledger.csv) | 搜索分区、页数、报告计数和取回计数 |
| [repository_screening.csv](repository_screening.csv) | 全量 README 筛选状态、提交 SHA 与关键词 |
| [readme_only_candidates.csv](readme_only_candidates.csv) | 按论文 README 口径命中的候选 |
| [llm_candidate_manifest.csv](llm_candidate_manifest.csv) | 按复现包仓库名、topics 和 README 口径命中的候选 |
| [readme_only_negatives.csv](readme_only_negatives.csv) | README 无关键词或 GitHub 确认缺 README 的仓库，具体状态见 readme_status |
| [unresolved_readmes.csv](unresolved_readmes.csv) | API 无法判断 README 的仓库 |
| [previous_1036_overlap.csv](previous_1036_overlap.csv) | 旧候选与新抽样框的仓库名对照 |
| [refresh_summary.json](refresh_summary.json) | 各语言与筛选口径下的数量 |
| [verification.json](verification.json) | 全量联接核验、覆盖差异与校验值 |

在本目录运行以下命令。采集使用本地已登录的 GitHub CLI 或环境变量中的 GitHub token。已保存搜索页和 README 可续跑。在已经采集完成的目录中运行第三条可以独立重算筛选结果。

```powershell
python -u collect.py
python -u screen.py
python verify.py
```


## 与旧批次的可比性

[固定提交的文件分析、口径和复算命令](implementation_analysis.md)记录了新的 README 边界复算以及候选仓库的依赖与源文件检查。

本次 README 子串筛选命中 11,655 个仓库。其中 5,025 个仅命中 yi、rag、phi 中的一项或多项。旧批次的 3,631 个候选缺少逐仓库筛选记录和可核对的历史匹配参数，因此这两个候选数无法用于估计采用率变化。
