# 方法实现和待复核案例

| 声明 | 送审描述 | 本地匿名包实现 |
| --- | --- | --- |
| 置信阈值 | 置信分大于 9 可直接纳入候选 | `atlas/evidence.py::score_evidence` 条件为静态命中数 ≥9 或融合得分 ≥9。调参依据和送审实际版本待查 |
| 上下文 | 每个匹配点前后 1,200 行 | `scan_repository` 在每个文件选首个匹配位置。默认窗口 1,200 行，由 `atlas/io.py` 裁剪。另存各文件唯一关键词集合 |
| 模型预算 | 使用上下文细化 | `atlas/usage.py::build_llm_refinement_prompt` 以 2,000 字符截断单片段，累计预算默认 12,000 字符，并在下一个块超额时停止 |
| 归一化 | 将名称与供应商等归一化 | `resolve_components` 用规则组构造标准名称并汇总命中文件。发布包中可定位词典和输出 |
| 冲突 | 对不一致结论进行消解 | `analyze_repository` 写入规则摘要与独立 `llm_refinement`。本地部署报告另使用已有 LLM 标签优先、空时回退规则的合并约定。送审的完整冲突决定链和快照待查 |

## 本地证据候选

**a16z-infra/llama2-chatbot** 的缓存依赖清单第 48 行记录 Replicate SDK，第 55 行记录 Streamlit。`llama2_chatbot.py` 第 16–17 行导入这两个组件，第 130 行指向 Replicate 模型页，第 148–159 行展示聊天输入与界面。这些记录可形成 Replicate（接口实体）→ Cloud-based API 与对话/文本生成的候选。Replicate 位于当前 benchmark 八类供应商词表之外。完整案例仍需定位实际调用、锁定仓库快照并复核默认配置。

**Artrajz/vits-simple-api** 在历史二分类参考中为阳性，历史方法 3 判为阴性。供应商列仅有“有音声api”备注，缺少当前 8 类中的明确服务 ID。这一分歧适合检查语音生成能力与本文 LLM 边界，以及通用 API 接口与供应商标注规则。案例的最终标签待人工裁决。
