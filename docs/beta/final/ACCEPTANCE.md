# StudySeat Beta 最后阶段验收记录

本轮受测技术提交为 `dbbc77b54ccbd8df1598da4b39866a08490aef4f`，基于远程 main `19606f77116f2ae4dd0a54aa900dead38413a143`。2026 年 12 月 9 日在本机执行。技术验证由 Codex 完成，正式非作者验收尚未签署；补充 PR 不自动合并、不自动发布。

## 最新技术验证

| 检查 | 本轮实际结果 | 证据 |
| --- | --- | --- |
| 后端全量 pytest | 217 通过，0 失败、0 跳过（97.84 秒） | [日志](../evidence/final/dbbc77b-01/pytest.txt) |
| Node | 74 通过，0 失败、0 跳过，包含 live 页面、课程导出与源码哈希检查 | [日志](../evidence/final/dbbc77b-01/node.txt) |
| Ruff、格式和 JS 语法 | 全部通过 | [运行汇总](../evidence/final/dbbc77b-01/verification.json) |
| 真实 HTTP 重启 | 两个独立服务进程完成登录、预约、重启、原会话与预约保留、同键重试、取消、B 重订和管理员共享审计 | [报告](../evidence/final/dbbc77b-01/http/process-smoke.json) |
| 迁移、暂离和独立 worker | 独立进程检查迁移、HTTP 重启、会话与暂离期限保留、超时及锁竞争后恢复通过 | [报告](../evidence/final/dbbc77b-01/http/phase3-process-smoke.json) |
| 恢复逐步验证 | v1→v5；首次迁移保留原始字段和审计，重复迁移快照不变；首次 worker 过期 1 条，重启后 0 条且记录与审计不变；源库摘要一致 | [报告](../evidence/final/dbbc77b-01/recovery/recovery.json) |
| Python 优化运行 | `python -O` 独立恢复演练通过，检查不依赖可被优化移除的 assert | [报告](../evidence/final/dbbc77b-01/recovery-optimized/recovery.json) |
| Safari | 未创建真实浏览器会话。驱动启动退出 1，启用命令提示密码；用户选择暂缓授权。未计入通过 | [续验清单](SAFARI.md) |

新增 4 个反例与原 5 项恢复测试通过：首次迁移或 worker 以 0 空跑必须立即失败；重复迁移或 worker 在不增加审计条数时篡改原审计，仍必须失败。每阶段保存实际快照，不能靠第二次执行补救第一次失败后再报告通过。

前一环境的 211 通过、2 项端口绑定失败和浏览器受限结果保留在 [旧报告](../evidence/final/e9d475c-01/README.md)。本轮真实 HTTP 可以运行，两份报告各自对应实际环境，未覆盖旧失败。前轮测试客户端的 A/B 冲突、越权和管理员审计记录见 [历史证据](../evidence/final/e9d475c-01/clean-test-client.json)。

## 2026-12-09 追加技术补齐

技术提交 `6991462` 增加百会话真实 HTTP 验证。追加完整后端回归为 224 项通过、0 失败/跳过；Ruff 与 66 个文件的格式检查通过。本机使用 Waitress 3.0.2 的 16 线程服务、独立 SQLite WAL 库和 100 个独立学生会话，完成 2300 个业务请求；查座、本人列表、创建和取消 P95 均小于 2 秒。同座竞争恰好 1 次成功、99 次冲突拒绝，数据库与审计正确。[完整证据](../evidence/final/capacity-6991462-01/README.md) 保留首次脚本失败和修正后结果。此为本机短时负载，不等同线上持续容量验收。

用户于本会话明确确认沿用 BETA-R01/BETA-R02，正式 SRS 原件修订和团队批准由负责人完成。用户随后明确要求“先不部署”，本轮不部署、不合并、不发布。其余实际设备、真人和非作者记录按 [同学验收表](TEAM-ACCEPTANCE.md) 接续。

## 合并与正式验收

| 待办 | 当前记录与完成条件 |
| --- | --- |
| 第五阶段任务与补充 PR | [Issue #17](https://github.com/hoangthithang880-dotcom/studyseat-prototype/issues/17) 已补建。补充 PR 链接见 [GitHub 交接](GITHUB-HANDOFF.md)；团队审查后再决定合并 |
| 合并后的候选 | 记录 main 的实际合并 SHA，核对本轮源码指纹并复验必要路径；不能用分支技术 SHA 冒充已合并版本 |
| BETA-R01、BETA-R02 | 当前规则已有技术测试；用户于 2026-12-09 明确确认沿用两条现有规则。正式 SRS 修订及团队批准记录待补。[候选口径](../../../alpha/docs/SRS-BETA-DECISIONS.md) |
| Safari、Windows Edge、实体手机 | 分别用真实服务和实际设备检查，记录 SHA、版本、访问方式、预期、实际及证据。[Safari 清单](SAFARI.md) · [设备说明](PILOT.md) |
| 真人试用及第四阶段原始证据 | 匿名逐任务记录待收集；第四阶段原脚本、完整 21 张截图和日志未定位，需团队补原件或可读链接。[记录表](PILOT.csv) |
| 非作者验收 | 未参与本轮编码的同学在干净环境完成同一候选的双角色、规则边界和恢复流程，填写身份、日期、SHA、环境及结论；AI 技术验证不代签 |
| 托管与发布 | 本轮仅验证本地服务；如提供共享 staging，再实测 WSGI、HTTPS、登录限流和隔离配置。必要验收通过后由团队决定标签与发布 |
| 课程交付 | 完成第五篇博客、实际调查汇总、Beta 总结、合集、演示和答辩资料；会议照片和个人工时由团队如实提供 |

使用 [Flask 启动说明](../../../alpha/README.md) 与 [恢复说明](../../../alpha/docs/BETA-RECOVERY.md) 续验。未通过或未执行的项目保持开放，修复后在对应新候选复测。
