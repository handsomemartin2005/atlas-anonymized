# ATLAS 第三轮证据核查复现包

论文为 ATLAS_Round3.pdf。日期口径是 2026-12-01 的固定队列，第二轮在 2026-12-02 对同一批提交补查路径和重算。本轮结果见 EVIDENCE.md。先读 REVISION.md 查看原 17 页、10 表、6 图的去向、数字与验证边界。

## 从归档观察表生成论文

进入 full_update/source，执行 `python reproduce.py`。要求 Python 3.11、Matplotlib、NumPy、Times New Roman 和安装了 latexmk、pdfLaTeX、BibTeX 的 TeX Live。该入口离线复算筛选、包标记、基准指标、联合分布、历史变化与结果图表；图 1 直接使用投稿原图，然后生成 build/main.pdf。采集耗时字段为已保存的当次测量，重算只汇总该字段。Data/README.md 说明各层输入。

## 复查证据

- full_update/source/Data/case_evidence.csv 提供正文案例的双端提交、blob、字段或行号和链接。path_move_checks.csv 记录九个消失事件的提交对、Git rename 与目标文件包标记。
- released_static/atlas 保存原匿名实现用于本研究的 Python 静态模块。benchmark_reference、benchmark_december_predictions、benchmark_predictions_normalized 分别保存历史标签、12 月输出、归档预测。archived_vs_submission_counts 对照当时论文汇总。完整的历史逐次模型服务版本、调用日期和部分输入快照缺失。
- github_refresh_2026-12-01 与 full_update/collection 保留早期采集器。重新运行搜索将接触变化中的 GitHub 索引。离线复算固定队列请用提供的表。全量原始 blob 缓存留在本地，不在公开包内。
- 第二轮联网取证脚本在 full_update/source/scripts。depth_audit.py 按固定 SHA、分层和文件规则补查，path_moves.py 通过 GitHub compare 检查相邻观测。二者使用已有 GitHub CLI 登录或 GITHUB_TOKEN，安装 requests、tree-sitter==0.20.4、tree-sitter-languages==1.10.2、PyYAML。context_evidence.py 接受 --implementation-db 与 --benchmark-db。case_evidence.py 接受 --implementation-db 与 --history-db。其目标是重建底层观察表，完整论文的离线复算不需要这些缓存。
- independent_review 保存两个独立表和裁决表。两名研究者独立完成后才能报告当前提交的人工一致性或准确率。脚本 review_pack.py 只向新位置写模板，以免覆盖已标材料。
