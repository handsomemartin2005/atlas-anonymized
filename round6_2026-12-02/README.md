# ATLAS Round6

数据截止 2026-12-01。以 Round5 的实际复现 ZIP 为基准。本版扩展了 RQ3 后端集成架构和 RQ4 长期供应商关联分析。论文为 ATLAS_Round6.pdf。

进入 full_update/source 运行 `python reproduce.py`，输出 build/main.pdf。环境为 Python 3.11、NumPy、Matplotlib、Times New Roman 和支持 latexmk、pdfLaTeX、BibTeX 的 TeX Live。空目录重建结果见 verification/reproduction.json，日志在 verification/rebuild.log。全套统计可用已附观察表离线生成。

architecture_codebook.md 说明两个统计层次、证据等级与多标签。EVIDENCE.md 索引本轮原始证据、逐季度结果以及重提取入口。TERMINOLOGY.md 对应 ATLAS 的原始规则 ID。代码及图 1 的完整性由 verification/reproduction.json 记录。

