# 12 月固定提交的依赖与源码证据

分析单位为 GitHub 仓库 ID 与 12 月清单中记录的提交 SHA。README 筛选覆盖整个抽样框。文件采集覆盖 README、仓库名或 topics 至少有一项命中的候选。每个仓库在一个筛选组中只出现一次。

在 15,299 个仓库中，原规则命中 11,655 份 README。对三个短词加入边界后，完整词典命中 6,717 份。原先只命中这三个短词的 5,025 个仓库中，70 个保留了独立的短词，另有 17 个因原来重叠的 agent 得以匹配而保留，4,938 个被移除。其中 25 个在固定提交的样本文件中仍有具名依赖或源码导入。

11,727 个候选中，9,428 个有符合条件的文件，2,299 个没有。选中的 11,007 个根目录清单和 18,168 个源文件全部读到，其中 79 个文件取 400,000 字节前缀。1 个 TOML 清单本身含格式错误，74 个源文件的语法树包含局部解析错误，文件索引保留了相应状态。局部解析仅使用可成功解析的导入节点。

| 候选组 | 候选 | 具名依赖 | 源码导入 | 两者都有 | 任一证据 |
|---|---:|---:|---:|---:|---:|
| README 只命中三个短词之一或多个 | 5,025 | 26 | 1 | 1 | 26（0.52%） |
| README 命中其他词 | 6,630 | 1,130 | 244 | 146 | 1,228（18.52%） |
| 仅仓库名或 topics 命中 | 72 | 3 | 1 | 0 | 4（5.56%） |
| 合计 | 11,727 | 1,159 | 246 | 147 | 1,258（10.73%） |

逐项标记共 4,294 条。[分组汇总](../december_update/source/Data/implementation_summary.csv)另外列出了以有样本文件的仓库为分母的结果，以及原规则在 README、清单和源码中的交集。

## 文件范围

采集器在固定提交的根目录检查匿名包列出的 11 个文件名（requirements.txt、pyproject.toml、Pipfile、environment.yml、package.json、Dockerfile、docker-compose.yml、pom.xml、build.gradle、go.mod、Cargo.toml）。随后依次从根目录和 src 的直接子文件中，按文件名排序，选取总计最多 10 个 py、js、ts、java、go、rs、cpp、c、h 源文件。仅选常规文件。保留候选所属语言组，即使其选中的文件使用其他语言。只读取原静态扫描器允许的前 400,000 字节。完整小文件用 Git blob SHA-1 校验，大文件前缀通过已固定的提交与路径获取，另存前缀 SHA-256。数据库对目录、文件和内容分别保存状态。没有符合条件的文件、文件读取不全、目录未解析在逐仓库表中分别标记。

## 三种测量

1. **README 词边界敏感性。** 使用保存的 README，在原字典中只改变 yi、rag、phi 的处理。若其左右存在字符，要求紧邻字符均不属于 ASCII 英文字母或数字。下划线、标点和汉字可作为边界。逐仓库表保留实际命中的词和此次变更是否移除该候选。原口径仍作为初筛分母。示例单词列为各自出现的仓库计数，可以重叠。
2. **复现包的原始规则。** 在相同的 400,000 字节前缀上，复用 atlas.evidence 的关键词与整文件排除逻辑、atlas.io 的文件分类和首个命中上下各 1,200 行的上下文，调用 atlas.usage.resolve_components。原规则计数保留短子串与宽泛组件名。README 初筛读取上限为 500,000 字节，且未使用静态扫描器的整文件排除逻辑，因此 readme_rule 和 readme_screen 有各自的分母与含义。
3. **具名依赖与源码标记。** 对根目录依赖清单读取指定包名或坐标，对源码只接受语法树中的静态导入、固定模块名的 require/import 调用、Rust use 或指定 llama.cpp 头文件的包含。Python 的通用 transformers 导入还需明确导入以 ForCausalLM 结尾的类。精确规则、包列表、所支持的语法在 implementation_markers.py 中。开发、测试、可选依赖也进入声明计数，结构化清单保留字段路径，文本清单与源文件保留行号。Docker 文件参与原规则扫描。该组数据只测量依赖声明和导入，不能确认运行时调用、生产部署或供应商实际使用。深层目录、转发服务、私有封装或词表之外的组件都可能使该规则漏检。

## 数据文件

| 文件 | 粒度和内容 |
|---|---|
| readme_boundary_by_repo.csv、readme_boundary_summary.csv | 全量 README、分语言的原筛选和敏感性结果 |
| implementation_by_repo.csv | 每个候选的组别、提交、文件覆盖、原静态规则、依赖或导入标记 |
| implementation_files.csv | 每个入选文件的路径、Git 对象哈希、下载状态、前缀校验值、静态命中和解析状态 |
| implementation_markers.csv | 每条命中的依赖声明或导入的仓库、提交、路径、组件及行号或字段位置 |
| implementation_snapshot.sqlite3 | 目录观察时间、样本文件列表、压缩的文件字节及其校验值 |
| implementation_rule_cache.sqlite3 | 按规则版本、分析脚本和内容哈希区分的离线缓存 |

在本目录中使用 Python 3.11。目录采集和快照重放使用 requests、tree-sitter==0.20.4、tree-sitter-languages==1.10.2 和 PyYAML。原匿名包路径通过参数传入。目录与内容采集可断点续跑，重新执行会重试未解析项。复算既有表格时无需联网。

```powershell
python readme_boundaries.py --atlas-dir <匿名复现包目录>
python -u collect_implementation.py all
python analyze_implementation.py --atlas-dir <匿名复现包目录> --stage export
```

论文源码 Data 目录含逐仓库、逐文件和逐证据表。scripts/update_implementation.py 用仓库 ID、提交、路径和对象哈希核对三张表后写入汇总表与正文数字。scripts/update_screening.py 复算图 2 和筛选表。
