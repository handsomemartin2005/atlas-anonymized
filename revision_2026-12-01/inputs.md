# 输入材料与缺失项

| 材料 | 已核对的位置及内容 | 缺口 |
| --- | --- | --- |
| 送审稿 | `C:/Users/A/Downloads/esem26-paper192.pdf`，20 页。用 PDF 页码定位表与图 | 无 |
| 可编辑稿 | `C:/Users/A/Downloads/ESEM_26_Atlas.zip`，含 main.tex、章节、BibTeX、表格和图片。主表与送审 PDF 相符 | ZIP 版本与送审稿的完整提交记录 |
| 审稿意见 | 两份粘贴附件包含 15 项清单摘要、启动指令和 A/B/C 审稿评价与意见归纳 | 三份审稿原文及附件引用的完整版清单文件。当前按粘贴内容执行 |
| 当前实现 | 工作区 `app/atlas.py`、`configs/atlas.yaml`、`benchmark/`、`draw/` | 送审时的代码提交号、批次运行清单及各表的输入文件映射 |
| 匿名包 | 桌面 `论文冲刺阶段/DSN/atlas-anonymized-7A8E`，含实现、脚本、规则及 1,036 条发布数据。发布表仓库 ID 与本地工作表全匹配 | README 说明该包只保留发布数据表，缺实验缓存、benchmark 标签和原始模型输出 |
| 样本数据 | `legacy/repos_raw.jsonl` 有 4,667 条记录、3,898 个唯一仓库。其 ID 集合与 `benchmark/final_repos_raw.csv` 相同。1,036、1,006、974 和 874 子集有逐仓库数据 | 12,991 初始名单、3,631 README 候选名单、筛选判定和采集快照。当时的 9,360 阴性样本框及各排除原因 |
| benchmark | `benchmark/benchmark.csv`、50 条追加前参考集和 150 条负例来源表。历史预测 31 个 CSV | 原始双人标注、分歧裁决、样本版本 SHA。负例是已有 Low 子集，缺独立人工核查记录和抽样日志 |
| 送审 RQ1 | 三组二分类预测与送审表计数相同。规则功能、Flash disabled 部署 URL 对照的汇总也匹配 | 其他属性单元格的逐仓库送审输出或可验证运行清单。汇总匹配仍需核对来源 |
| RQ2/RQ3 | `legacy/final_repos_functions_en.csv`、`artifacts/reports/loadmode_compare_summary.csv`、`legacy/final_repos_loadmode_code.csv`、桌面 DSN 的 RQ3 旧汇总 | 构成 691 的主模式逐仓库数据、供应商图明细及端点归属、原始统计脚本版本 |
| RQ4 | 有创建、更新、推送时间和历史绘图脚本。现存部署趋势脚本会选用 pushes 的时间元数据 | 首次真实集成、历史部署和供应商事件的提交及前后证据。图 5、6 的确切输入与 HHI 分母 |
| RQ5 | `artifacts/intermediate/secrets_llm_review.csv` 有 874 个模型筛查记录 | 75 个暴露及 70 个许可个案的审计台账、进入分母的仓库、已有回复及修复的脱敏证据 |
| 效率 | 有 DeepSeek 功能复核的逐行耗时与 token，还有属性消融摘要和部分运行日志 | 送审各方法的端到端计时、请求及重试清单、同期价格以及完整运行配置 |

置信度与标签以 [逐仓库样本流](results/repository_sample_flow.csv) 为准。初始集合和 README 筛选成员字段保留为 `unknown`。
