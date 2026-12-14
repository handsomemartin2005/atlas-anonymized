# ATLAS Round8

ATLAS_Round8.pdf 是本轮主稿，数据截止 2026-12-01。第 14 页表 11 分解端点关联与 HHI，第 15 页表 12 按仓库创建年份报告首次可见的供应商。两张表使用 Round7 的冻结观察。RQ1_AUDIT.md 记录历史三方法比较，architecture_codebook.md 记录双层后端分类，EVIDENCE.md 索引逐项证据。

在 full_update/source 中运行 `python reproduce.py`，生成 build/main.pdf。环境为 Python 3.11、NumPy、Matplotlib、Times New Roman 和带 latexmk、pdfLaTeX、BibTeX 的 TeX Live。仅复算新增分析可运行 `python scripts/round8_history.py`，再运行 `python ../../verification/validate_round8.py`。这些步骤使用包内冻结数据。

从原始 blob 重新提取 19 项同路径文件证据时，先运行上述新增分析，再在 full_update/source 中运行 `python scripts/round8_blob_audit.py PATH_TO_HISTORY_SQLITE3 PATH_TO_IMPLEMENTATION_SNAPSHOT_SQLITE3`。常规离线重建直接使用归档的行号、哈希和规则命中记录。verification/reproduction.json 记录独立重建和与上一版的核对结果。
