## 白泽 · 工作区 Agent 协议（所有客户端必须遵守）

凡在本目录工作的 agent，开工先读 `.workbench/PROTOCOL.md`，并：

**开工前先归类**（决定是否下施工单；判据：会不会改动工作区文件？会 → 单子，不会 → 直接查询处理；有歧义按"会"处理）：

| 用户要什么 | 归类 | 动作 |
|---|---|---|
| 查状态/查数据/读文件/解释规则/看台子 | 直接查询处理 | 直接答，不登记或 `--noplan "查询"` |
| 改代码/改协议/改配置/加字段 | 施工单 | 需求单 → 用户确认 → 施工单 → step → done |
| 验证想法/选型/复现 bug | 验证单 | 假设 + 判据，不写测试 |
| 评审/运维/一次性脚本 | 直接查询处理 | `--noplan`，done 写清结果 |

1. 开工先对齐需求：写 `plans/<日期>-<短名>.md` 需求单（目标/约束/未知与结论），有疑问一次列 ≤5 条问用户（能自己查的不问），用人话总结并等用户明确确认（“确认/可以/开始”）；确认后才能开施工单——缺需求单 `start --plan` 会被拒（rc 2），接续历史单用 `--nobrief "<理由>"`。然后登记：`python .workbench/wb.py start --id <client>-<role>-<短名> --task "<动词+对象+验收>" --plan <施工单.md>`；非开发任务 `--noplan "<理由>"`。记下 token=，压缩后 `list --mine <token>` 找回，不要再 start。
2. 每步 `update --progress "N/N"`；等别人 `--status blocked --reason … --blocked-on <id>`；等人 `--status waiting --reason … --question …`。
3. 结论立即 `note --title … --conclusion … --evidence …`；收尾 `done --summary "<数字+对象+路径>" --artifacts "<相对路径>"`。
4. 实况：`python .workbench/desk.py`（无参，端口落 .workbench/desk.port，首启自动分配）。**起完台子第一条回复就把完整网址给用户**（`http://127.0.0.1:<desk.port>`），不要只说“已启动”，更不要等用户问端口。心跳命令退出码 ≠0 = 没写。
