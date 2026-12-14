# ATLAS Round9

ATLAS_Round9.pdf 是本轮主稿，数据截止 2026-12-01。RQ3 增加 AgentLaboratory 源码案例图及三项目对照表。RQ1_AUDIT.md 记录三方法比较，architecture_codebook.md 记录双层后端分类，EVIDENCE.md 索引证据和 RQ4 仓库进入分析。

在 full_update/source 中运行 `python reproduce.py` 生成 build/main.pdf。环境为 Python 3.11、NumPy、Matplotlib、Times New Roman 和带 latexmk、pdfLaTeX、BibTeX 的 TeX Live。默认构建使用已归档的案例图 PDF。Figures/agentlaboratory.drawio 是可编辑原图，如需重新导出，可使用 draw.io 桌面的 PDF 导出及裁剪选项。
仅重建案例表可运行 `python scripts/round9_cases.py`。附加 `--verify-online` 可按固定提交重新下载源码并验证全部摘录。也可以使用 `--blob-dir PATH` 核验按 Git blob SHA 命名的本地文件。两种核验均只读取文本。复现 ZIP 的独立解包重建记录见 verification/reproduction.json。

从原始 blob 重新提取 19 项同路径文件证据时，先运行python scripts/round8_history.py，再在 full_update/source 中运行 `python scripts/round8_blob_audit.py PATH_TO_HISTORY_SQLITE3 PATH_TO_IMPLEMENTATION_SNAPSHOT_SQLITE3`。常规离线重建直接使用归档的行号、哈希和规则命中记录。verification/reproduction.json 记录独立重建和与上一版的核对结果。
