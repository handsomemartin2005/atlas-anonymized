# 独立标注说明

265 个去重后的固定仓库提交覆盖可访问的 197 个基准项目、48 个深层文件覆盖审计项目，以及按语言和供应商规则标签个数分层抽取的队列项目。重叠项目只出现一次。队列分层每格至多六个，哈希顺序和入选规则见 review_pack.py。该组合用于查证测量误差。跨分层的未加权比例不可外推为总体准确率。

两名标注者各自只打开自己的 CSV 和 pinned_tree 链接，独立填写后保存。对照旧标签、规则输出和案例清单在交回两份表之后进行。每条记录必须有固定提交、路径、行号或结构化配置字段。不可访问、未覆盖和无法判定使用 unknown。查阅范围写入 basis。保留可选、示例、测试、开发和产品实现之间的差异。

| 列 | 填写约定 |
|---|---|
| evidence_state | mention_only、declaration、source_import、implemented、unknown。多种证据写入 basis。|
| function_labels | 使用 function_mode_joint.csv 的角色标识。未知填 unknown，可解释的空集合填 none。|
| mode_labels | cloud_api、separate_model_runtime、bundled_model_runtime、configurable_backend，可多选，用竖线分隔。|
| provider_interfaces / serving_entity | 分别记录可核验的接口家族和服务方。协议兼容但 URL 可覆盖时后者可为 unknown。|
| purpose / default_evidence | product、framework、dev、test、example、optional 或 unknown。单独给出默认选项的配置位置。|
| path_and_lines / basis / confidence | 列出每个结论的支持路径、证据强弱及容易混淆的反例。|

第三方或两位标注者共同在 adjudication.csv 保留分歧字段、裁决依据及证据。汇总时分别公布可判定数、unknown 数、按类支持度、逐标签一致率和裁决前后结果。当前文件为空白模板。人工未交付前，当前提交上的独立语义精确率、召回率和标注者间一致性均为待测。
