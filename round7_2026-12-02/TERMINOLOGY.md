# ATLAS 规则与论文指标

原规则见 released_static/atlas/rules.py 的 LOAD_MODE_RULES。表 7、8 与图 5 省略共同的 indicator 字样。原架构图的 Static、Dynamic、Hybrid 是原有模块标签，本研究的四项指标独立匹配。

| 原始规则 ID | 论文显示名称 | 例示匹配 | 更强结论需要的证据 |
|---|---|---|---|
| cloud_api | API-access indicator | 服务域名、提供方凭据变量或 Bedrock 标记 | SDK 构造和请求支持接口使用。确定托管服务方需要可追踪的端点或提供方配置。 |
| separate_model_runtime | Runtime/loading indicator | vLLM、CUDA、from_pretrained 或加载操作 | 构造与生成支持库级调用。独立服务需要进程启动或与服务绑定的端点。 |
| bundled_model_runtime | Bundling indicator | 权重后缀或随包分发措辞 | 确认分发需要可在特定版本包或发布中定位的模型工件。 |
| configurable_backend | Backend-configuration indicator | 提供方或后端开关、注册表、base URL 配置 | 从配置到实现分支的调用路径支持源码可选择性。实际操作者选择需要运行证据。 |

