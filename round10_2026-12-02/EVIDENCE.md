# Round9 证据索引

RQ1 的预测批次、历史原稿数字、计时边界和文件索引见 RQ1_AUDIT.md。

CSV 位于 full_update/source/Data，脚本位于 full_update/source/scripts。

| 需要核查的问题 | 对应文件 | 单位与操作 |
|---|---|---|
| 54 个生成调用点是什么 | call_chain_evidence.csv、round6_route_evidence.csv、constructor_fields.csv | 每行带仓库 ID、commit、blob、构造行、调用行和方法。可按 source_link 打开固定版本。 |
| P1–P4 与 Hybrid 怎样成立 | repository_feature_evidence.csv、feature_source_witnesses.csv、repository_backend_architecture.csv、architecture_summary.csv | 先核对功能内支持的边、实际代码行和声明，再对不同仓库取并集。architecture_scope.csv 记录原冻结 README 的可验证情况。 |
| 真实应用如何复用接口 | round6_glances_evidence.csv、case_evidence.csv | Glances 嵌套报告工厂、配置与原版插件文档。安装 extras、调用、特定后端的参数差异分别定位。 |
| 原 17/21 与 42/547 | call_argument_audit.csv、round5_constructor_options.csv、extras_coverage_audit.csv | 17 指显式传 base_url 的仓库。42 指独立命名且包名匹配的安装选项项目。 |
| 21 日期与 16 季度 | round6_hhi_support.csv、round6_hhi_suppliers.csv、round6_hhi_members.csv | 每行有成员数、可达仓库数、供应商阳性数、可达但未识别数、供应商标签种数、关联数与 HHI。成员表和各供应商分子可独立重算每个时点。 |
| 底层历史观察 | historical_repo_observations.csv、historical_path_evidence.csv、rq4_timepoints.csv | 保留 2022 年开始的原序列，季度取每季度最后一次观察，2026-05-31 单列。末次为 2026-12-01。成员支持要求按可达或供应商阳性分别计算。未获得快照不赋为零供应商；无可识别关联的仓库不贡献 HHI 权重。 |

如需从原采集缓存重新提取，先在 full_update/source 下运行 `python scripts/round6_extract.py PATH_TO_IMPLEMENTATION_DB`，再运行 `python scripts/architecture_extract.py PATH_TO_IMPLEMENTATION_DB PATH_TO_README_DB`。两者以只读方式核验固定提交与源码字节。联网重查 Glances 文档及源码使用 verification/glances_sources.py。仅凭归档观察表即可运行 reproduce.py 和 verification/check_numbers.py。

历史与特征解释边界保留于正文。固定样本的长期变化针对在最后一次采集中仍有包标记的项目及其固定路径。相同成员的标签组合可随日期变化。关联对按唯一仓库与供应商计数，未观测请求量、市场份额及运营者。每个季度都持续有供应商信号的 18 项偏向早期且持续可识别的项目。


## RQ4 仓库创建与供应商关联

以下 CSV 位于 full_update/source/Data。2023-12-31 和 2026-12-01 是两个端点。

| 文件 | 核查内容 |
|---|---|
| round8_first_observations.csv、round8_creation_cohorts.csv | 第一份涵盖全部 1,258 个仓库，含创建时间、首次供应商阳性日期、该日全部标签、commit 及证据路径。首次阳性可早于 2023 年底。空日期代表 21 次观察均无可识别供应商。第二份按创建年组汇总，供应商列统计首个阳性日的仓库—标签对。 |
| round8_endpoint_repositories.csv | 两端可达性、标签集合及互斥集合变化。旧仓库中 396 个两端可达，其中 325 个两端均无标签。8 个已创建但缺基线提交的仓库单列。 |
| round8_endpoint_events.csv | 共 241 个不同的端点并集关联。每行含仓库、供应商、两端提交、路径、blob 及状态。45 个保留，194 个新增，2 个消失。新增按仓库创建、基线提交可达性、同路径可比性依次判定。同一对有多个支持文件时只计一次。存在任一两端均可评分的证据路径，即优先列入同路径组。 |
| round8_turnover_by_date.csv | 每对日期、每一事件组一行。adjacent 表示相邻观察，from_dec_2023 表示相对 2023 年末；同一窗口可同时满足两者。供应商列为该组的关联数，lost 行为消失数量的绝对值，净变动在 net_pairs。仓库数可跨组重叠。跨窗口不能将同一对反复相加当作唯一事件。 |
| round8_continuing_blob_audit.csv | 19 个同路径新增关联逐一回放。两端完整文件均按 Git blob SHA 和缓存 SHA-256 校验，大小均在原扫描上限内。记录首关键词行、有效窗口、完整文件中的规则命中行及原窗口检测结果。所有基线文件的相应规则均无命中。 |
| round8_rename_sources.csv | 已知四次包标记路径改名在源文件消失前的供应商标签均为空。端点分析未回填任何文件。仅在新出现路径上检出的 14 对，可能同时反映新代码、文件搬迁或取样路径变化。 |

HHI 分解用两端平均份额与平均总数，公式见论文附录。对每个供应商先把唯一仓库数的变化按事件分组，再按公式分配集中度变化。各组用分数精确求和等于原始 HHI 差，表格最终显示三位小数。159/194 是新增关联的比例。−0.404 是后建仓库在该算术分解中对应的 HHI 变化。创建日期指 GitHub 仓库记录，首次观察指冻结路径上的首次规则匹配，两者都不能直接给出实际启用服务的日期。

## RQ3 源码案例

在 full_update/source/Data 中，round9_source_evidence.csv 提供三个固定提交、八个文件的 52 段源码，每行记录仓库 ID、commit、blob、路径、起止行、原文和永久链接。round9_case_routes.csv 中的 witnesses 字段将 13 条案例路径关联到这些摘录。28 个仓库中的 AgentLaboratory 和 AutoFigure-Edit 各有一个入表功能，Glances 的报告工厂来自单独追踪。Requests 表示普通 HTTP 客户端，LiteLLM 表示框架。案例新增的路由条目只用于解释调用结构。54 个初筛调用点与 28 个仓库的原始计数及分类仍由原始证据表计算。

AgentLaboratory 的四行对应 query_model 的代表性路径。原文件还保留旧版 OpenAI SDK 的兼容路径以及其他 GPT 和 Gemini 模型别名。AutoFigure-Edit 的 Bianxie 与 OpenAI 地址是可覆盖的配置默认值，custom 的地址由调用者给定。Glances 的 LiteLLM 行只能确定框架。固定版本代码不包含真实请求的执行记录。

在 full_update/source 运行 python scripts/round9_cases.py 可检查样本成员及路由引用并重建主文案例表。加 --verify-online 或 --blob-dir PATH 可重放逐文件 Git blob 哈希和逐段原文校验。
