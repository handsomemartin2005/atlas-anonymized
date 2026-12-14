# Round7 证据索引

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

