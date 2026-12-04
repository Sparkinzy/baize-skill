## 白泽 · 工作区 Agent 协议

开工先读 `.workbench/PROTOCOL.md`（规则真源），并先归类（判据见 PROTOCOL §5）：会不会改动工作区文件？会 → 单子；不会 → 直接查询；有歧义按"会"处理。

| 用户要什么 | 归类 | 动作 |
|---|---|---|
| 查状态/查数据/读文件/解释规则/看台子 | 直接查询 | 直接答，不登记或 `--noplan "查询"` |
| 改代码/改协议/改配置/加字段 | 施工单 | 需求单 → 用户确认 → 施工单 → step → done |
| 验证想法/选型/复现 bug | 验证单 | 假设 + 判据，不写测试 |
| 评审/运维/一次性脚本 | 直接查询 | `--noplan`，done 写清结果 |

开工对齐需求→写需求单（PROTOCOL §5）；`start` 记 token，压缩后 `list --mine <token>` 找回，不要再 start。每步 `update --progress`，形成结论 `note`，收尾 `done`。退出码 ≠0 = 没写。改 `AGENTS.md` / `CLAUDE.md` / `*.workbench/PROTOCOL.md` / `wb.py` / `SKILL.md` / 母本 `wb.py` / 母本 `PROTOCOL.md` 一律施工单，禁 `--noplan`；受保护文件改动前 `confirm`。实况 `python .workbench/desk.py`，起完台子第一条回复给完整网址（PROTOCOL §9）。
