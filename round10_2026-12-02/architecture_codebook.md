# 后端集成架构判定手册

## 两个统计单位

1. 调用链。call_chain_evidence.csv 的 54 行与 Round5 的 54 个生成调用点一一对应。主键为仓库 ID、提交、路径、调用行和方法。每行追到 import、接收变量、构造器与实际调用，并保存 blob、URL 参数来源、用途和代码行号。代码可达性、源码支持的目标和真实服务运营者是三个不同问题。所有实际运营者都保留为 unobserved。
2. 仓库内的功能。repository_feature_evidence.csv 记录每个可分别复查的功能或具名 helper 范围。当分派、调用者或实现相同命名任务且写出相同产物的入口能连接它们时，才合并路径。同仓库出现 SDK 名字本身不足以合并。没有更高层调用关系的记录保留原文件和函数名。补查到的兄弟分支通过 feature_source_witnesses.csv 单列，它们不改变 54 个种子调用点。repository_backend_architecture.csv 每个仓库一行，每种模式在仓库内取并集。

## 后端证据

| 等级 | 必需支持及解释 |
|---|---|
| E1 Code-confirmed | 具名服务的明确主机地址、与实际调用相连的后端映射、具名分支或指向特定运行时的构造与生成。一个明确选择 OpenAI 的分支可沿用其 SDK 默认地址。经网关的调用，记录首先可识别的网关。vLLM 的库内调用记录运行时，运营者未知。 |
| E2 Configuration/documentation-supported | 固定版本的配置或说明能把一个目标与同一功能的设置相连。原生客户端的提供方专属凭据配合模型或 helper 名称也可构成配置支持。缺少实际后端分派或固定主机时，保留为 E2。 |
| E3 Unresolved | 只有接口、未指定的 SDK 默认值、用户输入、动态 URL、透传变量，或只有回环地址而服务进程身份未知。库名、模型名和模型下载来源均不能单独证明远端服务方。 |

每个种子按其可证明的最强目标等级记一行。一个构造器既可沿用有名默认目标，也可接收自定义地址，未定的备选路径另存 unresolved_alternative。较宽的仓库或其他功能的 README 陈述不能自动提升该调用点的等级。配置或文档例示的目标另存在 configured_or_documented_targets。purpose 优先使用已定位的功能、入口和明确的测试、演示、基准文件名；其他记录为 unknown。

## 功能架构和仓库多标签

| 标记 | 最小充分证据 | 边界 |
|---|---|---|
| P1 | 在同一功能范围只定位到一个 E1 接口与目标组合。 | 对源码连接的计数；覆盖不到的备选实现仍可存在。本地库级运行时计入。 |
| P2 | 同一功能中的同一 SDK 家族连接至少两个不同 E1 目标。 | 另查 method 以区分完全相同请求方法和同一 SDK 的不同 API。显式 base_url 单独不能触发。 |
| P3 | 同一功能至少两个不同的 SDK 或运行时接口，且有不同 E1 目标。 | 共存依赖、互不相干的功能不能触发。多个提供方分支也可以直接在不同入口实现。 |
| P4 | 至少一条已定位接口的路径缺少 E1 目标，或有未定的自定义分支。 | 与 P1、P2、P3 均可同仓库出现。只有 P4 表示在本次追踪的全部功能中都没有 E1 目标。 |
| Hybrid | 同一功能同时具备 P2 和 P3 的 E1 证据。 | 两个不相关功能各有一种模式不计为 Hybrid。有未定路径另报 P4。 |

architecture_summary.csv 每行按仓库 ID 去重，分母始终为 28。E1 行给出正文架构数。additional feature-level support using E2 行只报告加入声明后才出现的功能模式。同一仓库可以在不同功能以不同证据等级支持一个模式，等级间也不可求和。E1、E2、E3 的调用级分布合计 54。

## 接口直接调用与统一封装

- 所有种子均有实际 SDK 或运行时方法。direct_sdk_present 只标明有已追踪的直接入口，例如 main、模块级调用，或业务分支直接选择具体 helper。范围未查明时，0 表示当前口径未确认。
- shared_client_interface 表示同一功能在不同 E1 目标复用同一 SDK。unified_abstraction_present 表示存在具名、提供方无关的生成入口，将相同操作分派至多个 SDK。AgentLaboratory 的 query_model 和 AutoFigure-Edit 的生成入口有此类证据。
- MoA 的 generate_with_references 接受生成函数参数。其 shared_callback 为 1，此处追到的两条命名路径共用 OpenAI SDK。amai_ocl 中对应两个目标的生成脚本具有共同任务和输出文件，两个独立入口各自调用 SDK。
- framework_mediated 为本次追踪中可定位到的 LLM 框架生成入口标志。检查种子函数及已定位功能代码中的已知框架调用，兄弟模块、间接包装和动态注入仍可能遗漏。0 只表示在所追路径中未检出。Glances 的单列案例在同一工厂中确有 LiteLLM 分支。

## 单列的 Glances 案例

Glances 的系统监控报告可走原生 Anthropic 客户端，也可在 OpenAI/Ollama 两个后端选项之间共用 OpenAI 客户端及同一个 Chat Completions 方法。Ollama 有回环默认地址，token-limit 参数名也随配置改变。它同时符合 P2、P3、Hybrid，并有统一工厂及额外 LiteLLM 路径。round6_glances_evidence.csv 提供提交、blob、代码行和官方插件文档。这个嵌套插件来自独立案例取证，未加入 28 个项目或 54 个调用点的分母。

