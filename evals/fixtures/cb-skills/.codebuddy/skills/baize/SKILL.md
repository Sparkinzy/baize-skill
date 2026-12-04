---
name: baize
name_en: Baize
name_zh: 白泽
description: Baize is a cross-client workspace agent protocol with a live status desk. Use when the user asks to initialize Baize / the desk / workspace agent rules / heartbeat logging, when starting work in a directory that contains .workbench/, to register progress, conclusions or blockers, to audit compliance, or to view the live status desk. Works with any client (QwenWork, WorkBuddy, Codex, Claude Code, DeepSeek Harness/dsh).
description_en: Baize is a cross-client workspace agent protocol with a live status desk. Use when initializing Baize, starting work in a .workbench/ directory, registering progress, auditing compliance, or viewing the desk.
description_zh: 白泽 · 跨客户端 agent 工作规范与实况台。用于初始化白泽、在含 .workbench/ 的目录开工、登记进度/结论/卡点、审计合规、查看实况台。适用千问办公、WorkBuddy、Codex、Claude Code、dsh 等。
argument-hint: Name the project directory to initialize, or say what you want (open the desk / audit / register work)
argument-hint-en: Name the project directory to initialize, or say what you want
argument-hint-zh: 给出要初始化的项目目录，或说明要做什么（开台子 / 审计 / 登记开工）
user-invocable: true
allowed-tools: Bash(python *wb.py:*), Bash(python *desk.py:*), Bash(python *watchdog.py:*)
metadata:
  title: 白泽
  version: 2.7.0
---

# 白泽（Baize）

规则真源：项目 `.workbench/PROTOCOL.md`（安装时由母本 `assets/PROTOCOL.md` 生成）。本文件只给操作命令；版本见 README，历史见 `.workbench/review/CHANGELOG.md`。

**铁律**：`assets/wb.py` 只用于 `init`；心跳一律用项目 `.workbench/wb.py`。

## 安装副本 / 开发仓库 / 实例

```
安装副本（npx skills add 装入）        开发仓库（维护者）
~/.agents/skills/baize/                ~/www/baize-skill/skills/baize/
├── SKILL.md  .skill-metadata.yaml    ├── SKILL.md  .skill-metadata.yaml
└── assets/                           └── assets/  ← 版本真源
<项目>/.workbench/  ← init 生成，实例（生效真源）
```

安装：见 README §安装。WorkBuddy 用 junction 指向 `~/.agents/skills/baize`。

## 流程 A · 初始化项目

```bash
python ~/.agents/skills/baize/assets/wb.py init <项目目录>   # 维护者用仓库里的 assets/wb.py
python <项目>/.workbench/wb.py list                          # 验证 rc=0
```

生成 `.workbench/`（工具+协议+模板），写 `AGENTS.md` / `CLAUDE.md` 指针。已初始化会拒；升级工具用 `init --force`（只覆盖工具与模板，不碰数据）。项目专属绑定写 `<项目>/.workbench/PROJECT.md`。详见 PROTOCOL §1。

## 流程 B · 在已有 .workbench 的目录开工

开工先读 `.workbench/PROTOCOL.md`，再：

```bash
WB="python <项目>/.workbench/wb.py"
$WB start --id <client>-<role>-<短名> --task "<动词+对象+验收>" --plan <单子.md>   # 开发/验证
$WB start --id … --task "…" --noplan "<理由>"                                    # 研究/评审/运维/生成
$WB update --id … --progress "N/N" --next "…"
$WB note   --id … --title … --conclusion … --evidence …
$WB step   --id … --n <数字步号> --evidence "<实际输出>"   # 1 / 1.1 / 1.1.1，不用 S1
$WB done   --id … --summary "<数字+对象+路径>" --artifacts "<相对路径>"
```

开工先对齐需求：分析 → 一次问 ≤5 → 人话总结等用户确认 → 写需求单。详见 PROTOCOL §5。token 是身份凭证，压缩后 `list --mine <token>` 找回，不要再 start（PROTOCOL §2）。受保护文件改动前 `confirm`（PROTOCOL §4）。退出码 ≠0 = 没写（PROTOCOL §7）。

## 流程 C · 看实况

```bash
python <项目>/.workbench/desk.py                # 端口见 .workbench/desk.port；起完立刻把输出里的完整网址给用户
python <项目>/.workbench/desk.py --status | --stop | --restart
python <项目>/.workbench/watchdog.py --install  # 登录自启看门狗
```

只读台。起完台子第一条回复直接给完整网址（规则见 PROTOCOL §9）；对外台子网址带 `?token=...`，非本机访问无口令返回 401。台子掉了先 `--status`，装了 watchdog 会自动拉起。

## 流程 D · 合规

```bash
python <项目>/.workbench/wb.py audit            # rc 0 干净 / rc 1 有可疑
python <项目>/.workbench/wb.py hooks --client workbuddy|dsh|claude-code
```

`confirm` 给受保护文件留许可快照；卡 `done` 后 `confirm` 拒，确需补许可必须 `start` 新一轮。四级防线的说明见 README §合规；规则见 PROTOCOL §8/§10。`--fix` 只去明文 token，其余只报不改，处置由用户定。

## 陷阱

- Windows gbk 控制台打印 ✓ 会崩：命令前设 `PYTHONIOENCODING=utf-8`。
- 传参值内不要出现 `"` `$` `` ` `` `%`；长值走文件。
- 多客户端共用一个项目目录时 id 必须唯一。

## 维护者

改协议或母本：施工单 → ≥2 份带实测评审 → `VERIFY.md` → `accepted/` → `tools/sync_baize.py --from-project <项目>/.workbench` 同步母本 → push（只跑默认参数只刷 fixture）。回归评测与安装维护见 README；实现义务见 `.workbench/review/IMPLEMENTATION.md`。
