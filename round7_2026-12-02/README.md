# ATLAS Round7

ATLAS_Round7.pdf 为论文，数据截止 2026-12-01。Round7 以 Round6 复现包为底稿，恢复 RQ1 效果与效率对比。RQ1_AUDIT.md 记录原预测、基准、输入和计时的核对结果。EVIDENCE.md 索引实证数据，architecture_codebook.md 说明双层后端架构分类，TERMINOLOGY.md 列出原始架构和实证指标的对应口径。

进入 full_update/source 运行 `python reproduce.py`，输出 build/main.pdf。依赖包括 Python 3.11、NumPy、Matplotlib、Times New Roman 和带 latexmk、pdfLaTeX、BibTeX 的 TeX Live。仅复算 RQ1 可运行 `python scripts/round7_benchmark.py`。复算以包内冻结观察为输入，无需网络或模型 API。verification/reproduction.json 记录独立解包重建、PDF 渲染与受保护文件的一致性核验。
