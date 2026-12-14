# 第五轮证据索引

本版名为 ATLAS_Round5_replication.zip，队列截止 2026-12-01。方法图与投稿版相同。下列 CSV 均在 full_update/source/Data。每个仓库的全名可用 repo_id 与 repository_screening.csv 关联。当前语义准确率和标注者一致性尚未测量。

| 问题 | 复算或取证材料 | 核对结果 |
|---|---|---|
| 可检查安装选项的范围 | extras_coverage_audit.csv、extras_field_audit.csv | 1,258 个队列项目中，取得 832 个完整根 pyproject.toml，全部解析成功。547 个有非空标准 extras 表，42 个在六个支持家族中满足至少两个独立命名且包名对应的条件。逐个校验了已缓存文件的 Git 哈希。 |
| 代码调用与分母 | call_argument_audit.csv、context_files.csv | 按原提交、blob、导入、赋值和调用行重新定位 54 个调用点。17 个项目的 27 个调用点关联显式 base_url 参数，均为 OpenAI 接口。分母分别为 21 个 OpenAI 接口项目、23 个有服务 SDK 链的项目、28 个含本地运行时的全部调用链项目。 |
| URL 与参数转发 | call_argument_audit.csv | 27 个调用点中，19 个传表达式，1 个传回环地址字面量，7 个传其他字面量。服务 SDK 构造器均未命中 http_client、http_options、vertexai、关键字解包或位置参数。唯一带位置参数的构造器属于本地 vLLM。多个调用点可共用一个构造器。 |
| 项目用途 | call_argument_audit.csv、case_evidence.csv | path_purpose_cue 仅按文件名注明 test、demo 或 benchmark 线索。其他记录保留 unspecified。Glances 的可配置报告功能有独立嵌套路径记录。42 个安装选项项目与 28 个浅层调用链项目的交集为零。 |
| 核心标签的证据位置 | core_label_paths.csv、attribute_file_index.csv | 针对全部 1,258 个仓库重建两种关系。526 个推理与运行时指标共现项目中，504 个在至少一个实现文件中同时匹配，22 个只在不同文件中分别匹配。77 个供应商多标签且带 API 接入指标的项目均有文件内重合。是否出自同一功能需要代码路径证据。 |
| 部署标签边界 | released_static/atlas/rules.py、论文表 4 | 原 separate_model_runtime 标识运行时/加载线索，cloud_api 标识 API 接入线索，bundled_model_runtime 标识打包线索，configurable_backend 标识配置线索。外部进程、云端服务方、实际分发和实际配置选择分别需要附加证据。 |
| 历史单位与路径 | manifest_changes.csv、fixed_path_audit.csv、path_move_checks.csv | 551/1,129（48.8%）和 551/10,773（5.1%）均按清单相邻区间。9 个旧路径在 12 月均含标记，中间曾消失，最终全部重新出现。4 个重命名目标保留标记，4 个比较无重命名，1 个比较不可用。主表和主曲线按原固定路径计算。 |
| 完整标签与覆盖 | rq2_rq3_attributes.csv、rq1_december_per_label.csv、benchmark_macro.csv、depth_audit_files.csv | 完整 17 类角色、各语种分母、逐标签历史参考吻合度与深层补查记录。 |
| 离线复现 | full_update/source/reproduce.py、verification/reproduction.json | 在 full_update/source 运行 python reproduce.py。运行记录给出解压后独立复算的文件数、页数和 PDF 核验结果。 |
| 基准稿复现 | verification/round4-rebuild.json、verification/round4-rebuild.log | 在空目录重建 Round4 实际归档。15 页渲染结果均与包内 PDF 相同。 |
| 构造器选项 | constructor_fields.csv、round5_constructor_options.csv | 从本地固定 blob 提取参数名称与位置参数形态，验证 17/21、17/23 和 17/28 的分母与分子 ID。 |
| 固定仓库 HHI | round5_hhi_members.csv、round5_hhi.csv | 相同的 161 个仓库中，5 月 31 日为 209 个关联，12 月 1 日为 212 个关联。 |
| 固定版本案例核验 | verification/check_case_links.py、verification/case_link_audit.json | 按原提交读取 15 个文件版本，核验路径、Git blob、53 条案例记录对应的字段或源码行，以及 4 个重命名目标的包标记。 |

scripts/audit_frozen_files.py 接受原有 implementation_snapshot.sqlite3 的路径，可从已采集字节重建两组逐项审计表，需要 Python 3.11 与 packaging。scripts/audit_results.py 从归档表重建共现位置、历史路径、关键数量和论文证据表。安装选项与调用的逐项重查是机械证据核验。运行时选择、实际服务方、产品用途和当前语义准确率须由相应证据另行判定。
