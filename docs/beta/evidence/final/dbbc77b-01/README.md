# dbbc77b 本机技术复验

受测提交：`dbbc77b54ccbd8df1598da4b39866a08490aef4f`，2026-12-09。开始验证时工作树干净，后续仅编辑交付文档与归档证据。机器、Python/SQLite 版本、执行时间和命令见 [运行汇总](verification.json)；[源码指纹](source-manifest.json) 包含受测脚本、应用、测试和导出工具。

- [pytest](pytest.txt)：217 通过，0 失败、0 跳过。
- [Node](node.txt)：74 通过，0 失败、0 跳过。
- [真实 HTTP 重启](http/process-smoke.json) 与 [迁移/暂离/worker](http/phase3-process-smoke.json)：通过。
- [恢复](recovery/recovery.json) 与 [优化运行](recovery-optimized/recovery.json)：通过。各目录的 upgrade、upgrade-replay、worker-first、worker-restart JSON 为命令执行后的即时数据库快照。首次 worker 处理 1 条，第二次 0 条。
- [Ruff](ruff.txt)、[格式](format.txt)、[JS 语法](js-syntax.txt)：通过。

`verification.json` 的 passed 仅指其 checks 内自动技术检查。Safari 驱动未创建会话，用户选择暂缓系统授权；Windows Edge、实体手机、真人、规则和非作者正式验收仍待完成。[验收状态](../../../final/ACCEPTANCE.md) · [Safari 交接](../../../final/SAFARI.md)

发布文本将本地项目、Node 运行时和输出目录前缀替换为 PROJECT/NODE/RUN 占位符，结果未改变。数据库、会话密钥和运行环境文件未归档。旧 e9d475c 环境中的失败证据原样保留。
