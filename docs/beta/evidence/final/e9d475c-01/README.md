# Beta 最后阶段技术复核证据

执行时间为 2026 年 12 月 9 日北京时间 09:14–09:16。受测代码为 `e9d475cc4c7bc95560de46e34046466981bb1c4e`，运行报告记录工作树干净。[源码指纹](source-manifest.json) 由 Git 对象生成，已和受测工作树、Beta 验证报告及恢复报告相互核对。

| 范围 | 对应材料 |
| --- | --- |
| 完整回归和失败传播 | [Beta 入口](verification.json)、[完整检查](phase4-verification.json)、[pytest](pytest.txt)、[JUnit](pytest.xml)、[Node](prototype-tests.txt)、[Ruff](ruff-check.txt)、[格式](ruff-format.txt) |
| HTTP 与浏览器限制 | [一般重启](process-smoke.txt)、[阶段三重启](phase3-process-smoke.txt)、[负载](performance.txt)。监听失败后，生成的控件清单只用于安排复验 |
| 独立初始化与服务内核验 | [CLI 初始化](clean-init.log)、[Flask 测试客户端结果](clean-test-client.json)。此项在初次复核代码 `21e271b` 上执行，与本次受测版本的 `alpha/` 内容一致 |
| 恢复演练 | [JSON 报告](recovery.json)、[第一次迁移](upgrade.log)、[重复迁移](upgrade-replay.log)、[第一次超时](worker-first.log)、[重复超时](worker-restart.log) |
| 远程查询 | [Git 远程查询](remote.log)，退出 128，GitHub 域名未能解析 |

归档日志中的本机工作目录、临时路径和主机名已脱敏。演示库与密钥未写入归档。[验收记录](../../../final/ACCEPTANCE.md)
