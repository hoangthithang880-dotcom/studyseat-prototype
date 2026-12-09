# StudySeat Beta 最后阶段验收记录

状态为补充 PR 提交前的技术复核。受测代码 SHA 为 `e9d475cc4c7bc95560de46e34046466981bb1c4e`。合并后的候选 SHA 待登记。2026 年 12 月 9 日在 macOS 27.2.1 arm64、Python 3.13.15、Flask 3.1.3、SQLite 3.50.4 环境执行。技术复核由 Codex 执行，独立验收复核人待填写。

| 检查 | 实际结果 | 证据 |
| --- | --- | --- |
| 后端全量 pytest | 213 项，211 通过，2 失败，0 跳过。两项既有 HTTP 负载用例均因本地端口绑定被拒，基线同样失败 | [全量日志](../evidence/final/e9d475c-01/pytest.txt) |
| Ruff、格式、JS 语法 | 通过 | [验证报告](../evidence/final/e9d475c-01/phase4-verification.json) |
| Node | 74 通过，0 失败，0 跳过，含 71 个既有测试与 3 个新 live 页面回归 | [Node 日志](../evidence/final/e9d475c-01/prototype-tests.txt) |
| 新建环境、初始化和双角色 | 由缓存依赖新装独立环境，CLI 初始化 schema v5。Flask 测试客户端健康检查、A/B 学生及管理员登录通过 | [启动日志](../evidence/final/e9d475c-01/clean-init.log) · [核验记录](../evidence/final/e9d475c-01/clean-test-client.json) |
| 共享预约、权限、审计 | 测试客户端完成 A、B 同座冲突、越权拒绝、A 取消与重放、B 重订、管理员按原 ID 核对审计 | [核验记录](../evidence/final/e9d475c-01/clean-test-client.json) |
| 签到、关闭、重试及状态版本 | 后端规则边界、事务回滚、锁忙、同键重试和关闭阻断用例通过。页面模拟回执及操作文案用例通过 | [源码补审查](../../../alpha/docs/BETA-FINAL-REVIEW.md) |
| 恢复与 worker | v1→v5，重复迁移通过。两个独立 worker 分别过期 1 条和 0 条。原预约、创建审计、源摘要和完整性通过 | [恢复报告](../evidence/final/e9d475c-01/recovery.json) |
| 实际 HTTP 重启、浏览器、负载 | 本轮未能启动监听，待在可启动 Flask 的环境重跑。历史第四阶段仅有模拟走查记录 | [浏览器与进程结果](../evidence/final/e9d475c-01/phase4-verification.json) · [第四阶段索引](PILOT.md) |

## 合并与正式验收

| 待办 | 记录 |
| --- | --- |
| 第五阶段 Issue、补充 PR、团队合并 | 待重新查询 GitHub、登记任务并创建面向 `main` 的补充 PR。候选补录合并 SHA、实际运行时间及证据链接 |
| BETA-R01 和 BETA-R02 | 实现规则已做技术核验。团队确认人、确认日期及正式 SRS 修订待补。[候选规则](../../../alpha/docs/SRS-BETA-DECISIONS.md) |
| Windows Edge 和手机 | 两项均待设备实际操作。记录系统、设备、浏览器及版本、候选 SHA、访问方式和结果。[试用说明](PILOT.md) |
| 真人试用 | 待收集匿名逐任务记录。推荐 3–5 名参与者。[试用记录表](PILOT.csv) |
| 非作者验收 | 待未参与本轮编码的同学在干净环境核对同一候选。记录姓名或团队身份、日期、SHA、环境、步骤、预期、实际、证据与结论 |
| 正式交付 | 待上述项完成后确认是否发布 `beta-v1.0`，再核对第五篇博客、实际调查汇总、合集、演示及答辩资料 |

候选复验使用 [Flask 启动说明](../../../alpha/README.md) 和 [恢复说明](../../../alpha/docs/BETA-RECOVERY.md)。从干净环境验证双角色、签到和关闭边界、重启后会话与暂离期限、备份恢复。只有合并后的同一候选通过必要验证并获非作者签署，才填写正式结论和更新任务验收状态。
