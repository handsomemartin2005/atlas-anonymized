# 数值一致性报告

统计基于 2026-12-01 截止的固定队列。完整结果见 verification/numerical-checks.json，重跑命令为 python verification/check_numbers.py（先运行论文重建入口）。

| 位置 | 从逐项记录得到的结果 | 数据表（full_update/source/Data） |
|---|---|---|
| 表 1–3、图 2 | 15,299 个仓库；11,655 个 README 命中，加 72 个元数据候选得 11,727。并行边界筛选为 6,717。9,428 个候选有文件；1,159 个有清单标记、246 个有源码标记、147 个二者兼具，合计 1,258 个不同仓库。 | repository_screening、readme_boundary_by_repo、implementation_by_repo |
| 表 5–6 | December 可读 197 个；历史 50 阳性中匹配 49，126 次阳性预测。三项属性 macro-F1 为 47.8%、49.9%、22.9%。归档 M1 的识别结果为 46/59 精确率、46/50 召回率、84.4% F1。 | benchmark_reference、benchmark_december_predictions、benchmark_predictions_normalized、rq1_metrics |
| 图 3、表 7、11 | 热图打印绝对数，以 1,243、10、5 为各行颜色分母。推理/服务角色 798 个，其中 526 有 runtime/loading、153 有 API access、193 无四项指标。526 中 504 个可以定位到同一实现文件。 | attribute_file_index、rq2_rq3_attributes、function_mode_joint、core_label_paths |
| 图 4、表 8 | 所有 8 组均为不同仓库数。OpenAI 在实现文件命中 190 个，在全体工件命中 486 个。按实现文件中供应商标签数，999 + 182 + 77 = 1,258。 | cohort_attributes、rq2_rq3_attributes、integration_strategy |
| 安装与调用、表 10 | 1,258 → 832 个已解析根清单 → 547 个非空 extras → 42 个匹配项目。2,187 个 Python 文件中 2,179 个解析成功；28 个项目中有 54 个调用点。42 与 28 的项目 ID 交集为空。 | extras_coverage_audit、extras_field_audit、context_files、call_argument_audit |
| 表 9–10、图 5 | 21 个日期、20 个季度。10,773 个可比相邻清单区间中有 1,129 个变化，来自 601 个项目。五类计数为 303、551、133、25、117。551 分别占 48.8% 和 5.1%。776 个首次出现的仓库与指标组合。9 次路径消失中 4 个重命名目标保留标记。 | historical_repo_observations、historical_path_evidence、manifest_changes、fixed_path_audit |
| 图 6 | 5 月 31 日为 165 个仓库、213 个关联、HHI 0.363；12 月 1 日为 186、239、0.346。两期均有供应商标签的 161 个仓库，依次为 209 与 212 个关联、HHI 0.370 与 0.366。初始点为两个仓库的两个同供应商关联。 | rq4_timepoints、round5_hhi、round5_hhi_members |
| 表 12 | 队列 1,258 个。71 个有凭据环境变量读取语法，1,186 个有根目录许可文件，1,061 个有识别出的 GitHub 许可。 | cohort_attributes、cohort_metadata、rq5_governance |

## 构造器参数

下表每行按不同仓库计数。第三列按调用点计数。同一构造器可供多个调用点使用。所有 54 个调用点均回到原 blob 的构造行、调用行，提取了参数名称和解包形态。完整名单、定义和三个分母见 round5_constructor_options.csv。

| 参数条件 | 命中仓库 / 28 | 调用点 / 54 |
|---|---:|---:|
| 显式 base_url | 17 | 27 |
| 显式 endpoint 或 azure_endpoint 关键字 | 0 | 0 |
| 自定义传输 http_client 或 http_options | 0 | 0 |
| timeout | 3 | 4 |
| 展开 *args 或 **kwargs | 0 | 0 |
| 任意位置参数 | 1 | 1 |
| 归档宽口径 SDK 构造器条件 | 17 | 27 |

宽口径条件沿用 context_evidence.py 的非本地 SDK 分支，检查 base_url、http_client、http_options、vertexai、关键字解包或位置参数。按 ID 比较，其 17 个项目恰与显式 base_url 集合相同。分母依次为 21 个 OpenAI 接口项目、23 个服务 SDK 项目和全部 28 个含本地运行时的项目。唯一的位置参数属于本地 vLLM。3 个项目的超时设置单列。27 个地址调用点中，19 个用表达式，1 个用回环字面量，7 个用其他字面量。

