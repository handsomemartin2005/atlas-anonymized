# ATLAS Round5

数据截止 2026-12-01，修订日期 2026-12-02。论文为 ATLAS_Round5.pdf。LaTeX 入口是 full_update/source/main.tex。

解压后进入 full_update/source，运行 `python reproduce.py`。输出 build/main.pdf。重建使用归档表，要求 Python 3.11、NumPy、Matplotlib、Times New Roman，以及包含 latexmk、pdfLaTeX 和 BibTeX 的 TeX Live。独立数值检查入口是包根目录的 `python verification/check_numbers.py`。

REVISION.md 按最终页码及图表编号说明修订。EVIDENCE.md 和 NUMBERS.md 对应逐项记录与分母；TERMINOLOGY.md 解释原始规则 ID；UNRESOLVED.md 列明证据边界。verification/reproduction.json 及 verification/rebuild.log 记录本包的空目录构建与比较。

GitHub 采集与固定链接核验使用网络。可选脚本 full_update/source/scripts/constructor_fields.py 需要原始 implementation_snapshot.sqlite3，并以只读方式核验 blob 与参数形态。离线入口直接读取已归档的 constructor_fields.csv。released_static/ 保留原静态实现，原始采集脚本及模型预测以冻结材料提供。

