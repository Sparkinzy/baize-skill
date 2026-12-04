---
name: baize
name_en: Baize
name_zh: 白泽
description: Baize is a cross-client workspace agent protocol with a live status desk. Use when the user asks to initialize Baize / the Baize desk / workspace agent rules / heartbeat logging, when starting work in a directory that contains .workbench/, to register progress, conclusions or blockers, to audit whether agents complied, or to view every agent's live status in this workspace. Works with any client (QwenWork, WorkBuddy, Codex, Claude Code, DeepSeek Harness/dsh).
description_en: Baize is a cross-client workspace agent protocol with a live status desk. Use when the user asks to initialize Baize / the Baize desk / workspace agent rules / heartbeat logging, when starting work in a directory that contains .workbench/, to register progress, conclusions or blockers, to audit whether agents complied, or to view every agent's live status in this workspace. Works with any client (QwenWork, WorkBuddy, Codex, Claude Code, DeepSeek Harness/dsh).
description_zh: 白泽 · 跨客户端 agent 工作规范与实况台。当用户要求"初始化白泽/白泽图/白泽台/工作区 agent 规范/心跳落盘/审计 agent 是否遵守协议"，或在含 .workbench/ 的目录开工、需要登记进度/结论/卡点、或要查看本目录各 agent 实况时使用。适用千问办公/QwenWork、WorkBuddy、Codex、Claude Code、DeepSeek Harness (dsh) 等任何客户端。
argument-hint: Name the project directory to initialize, or say what you want (open the desk / audit compliance / register work)
argument-hint-en: Name the project directory to initialize, or say what you want (open the desk / audit compliance / register work)
argument-hint-zh: 给出要初始化的项目目录，或说明要做什么（打开白泽台 / 审计合规 / 登记开工）
user-invocable: true
allowed-tools: Bash(python *wb.py:*), Bash(python *desk.py:*), Bash(python *watchdog.py:*)
metadata:
  title: 白泽
  version: 2.4.0
---

# 白泽（Baize）

> 母本工具版本：wb.py v2.3 + PROTOCOL v3.2（2026-12-04；门禁电池 35 断言 + codebuddy 真引擎行为评测实测通过；audit/Stop 守卫 20 项实测；v2.3 新增受保护文件 confirm 快照 + audit 未确认改动检查）。第一性原理：只留心跳+单子+证据+并发安全+防冒名；无实测证据的防御机制（selfcheck/--from-file/history 记账）已移除。

万物有名，有名则可见。让同一工作区里所有客户端的 agent 把"我是谁、在做什么、做到哪、下一步、卡在什么、结论"写进本地结构化文件，人只看台子，不翻对话。

## 结构（仓库 / 安装副本 / 实例）

```
安装副本（npx skills add 装入，无 .git）           开发仓库 git@github.com:Sparkinzy/baize-skill.git
~/.agents/skills/baize/          ← 使用方拿到的   ~/www/baize-skill/                       ← 维护者（布局仿 agent-browser）
├── SKILL.md  .skill-metadata.yaml               ├── skills/baize/   ← 就是左边那份：SKILL.md  .skill-metadata.yaml  assets/
└── assets/                      ← 镜像 .workbench │   ├── wb.py  PROTOCOL.md  desk.py  desk.html  watchdog.py
    ├── hooks/session_start.py  stop_guard.py     │   ├── hooks/session_start.py  stop_guard.py（SessionStart 自动登记 / Stop 收尾守卫）
    └── plans/模板-验证单.md  模板-施工单.md       │   └── plans/模板-验证单.md  模板-施工单.md
                                                  ├── tools/sync_baize.py   ← 开发仓库→fixture / 项目→开发仓库 / 给 WorkBuddy 建 junction
                                                  ├── evals/                ← skill-up 回归（可选，不随 skill 安装）
                                                  └── .claude-plugin/marketplace.json

<项目>/.workbench/               ← 实例：init 生成，数据在这
├── wb.py PROTOCOL.md desk.py desk.html watchdog.py plans/ hooks/（工具副本+模板+hook 脚本）
├── PROJECT.md                   ← 项目绑定（可选，手写，不随 init 分发）
├── hooks/*-hooks.json           ← `wb.py hooks` 生成的客户端绑定（dsh 用；workbuddy/claude-code 写到客户端自己的配置）
├── agents/ events.jsonl notes/ plans/ review/ stopguard/（运行数据）
```

**铁律：assets 里的 wb.py 只用于 `init`。心跳一律用项目本地 `.workbench/wb.py`**——用 assets 里的 wb.py 写心跳会把数据写进 skill 目录。baize 自己的开发/测试也在它的工作区 `~/www/baize-skill/.workbench/` 登记心跳，不写别的项目名册。

**定源与修订**：开发仓库 `skills/baize/assets/` 为**版本真源**，项目 `.workbench/` 为**生效真源**。agent 执行、验收、审计只以项目副本为准，并用 `wb.py version` / `source.json` 登记版本锚；安装副本不直接驱动工作区运行。开发仓库或本文件的修订纳入**同一评审流程**：施工单 → ≥2 份带实测对抗评审 → `VERIFY.md` → `accepted/` → 同步开发仓库并 push，禁止只改仓库不留记录。

**安装与维护分离**：使用方 `npx skills add Sparkinzy/baize-skill -g -a codex -a claude-code -a codebuddy -a trae`（装入文件副本到各客户端目录；`-a codex` 的全局路径就是 `~/.agents/skills/`，dsh 与千问办公也从这里读），升级 `npx skills update baize`。skills CLI 不认的客户端（WorkBuddy 只读 `~/.workbuddy/skills`）手动建 junction：`cmd /c mklink /J "%USERPROFILE%\.workbuddy\skills\baize" "%USERPROFILE%\.agents\skills\baize"`（`npx skills remove` 不会清它，会悬空）。**不要把开发仓库 clone 到 `~/.agents/skills/baize`**——会和 npx 安装撞目录；本机这份开发仓库在 `~/www/baize-skill`（`.gitattributes` 强制 LF 以保 sha8 版本锚）。评审记录（`review/`、`plans/`）留在各工作区 `.workbench/`，不随仓库分发。

## 流程 A · 给项目初始化白泽

```bash
python ~/.agents/skills/baize/assets/wb.py init <项目目录>      # 安装副本（npx 装的）；维护者用 ~/www/baize-skill/skills/baize/assets/wb.py
```

- 生成 `.workbench/`（工具+协议+模板）、写 `AGENTS.md` 段落与 `CLAUDE.md` 指针（已存在则追加/不动）。
- 已初始化会拒绝；**升级工具用 `init --force`**：只覆盖 wb.py/PROTOCOL/desk/模板，不碰 agents/notes/plans 数据，`desk.port` 也保留。
- 项目专属绑定（专用面板、业务编排接入）写 `<项目>/.workbench/PROJECT.md`，不写进 PROTOCOL。
- 验证：`python <项目>/.workbench/wb.py list` rc=0。
- 告诉用户台子命令：`python <项目>/.workbench/desk.py`（不带 --port）。端口按工作区自动落在 `.workbench/desk.port`（路径哈希 8788–8887，可手改），启动打印的 URL 即台子。**默认只监听 `127.0.0.1`（仅本机）**；要让同事看才显式 `--host 0.0.0.0`（无鉴权，能读工作区内任意文件，属有意识的安全降级）。**每个工作区端口不同——换工作区先看它的 desk.port，别默认 8788**；端口被占会直接报错退出、绝不叠绑。**起完台子必须直接把完整网址报给用户**（原生 `http://127.0.0.1:<desk.port>`；WSL 工作区报 `http://<WSL-IP>:<desk.port>`，`desk.py --status` 会给），不要等对方问端口。
- 用户常用 WorkBuddy / DeepSeek Harness / Claude Code 时，装一次自动登记与收尾守卫：`python <项目>/.workbench/wb.py hooks --client workbuddy|dsh|claude-code`（幂等、先备份；`--dry-run` 先看）。装完 WorkBuddy 要彻底退出重开，dsh 要重启。

## 流程 B · 在已有 .workbench 的目录开工（任何客户端）

先读项目 `.workbench/PROTOCOL.md`（白泽图），然后：

```bash
WB="python <项目>/.workbench/wb.py"
$WB start --id <client>-<role>-<短名> --task "<动词+对象+验收>" --plan <单子.md>   # 开发/验证
$WB start --id … --task "…" --noplan "<理由>"                                    # 研究/评审/运维/生成
$WB update --id … --token <token> --progress "N/N" --next "…"   # 每完成一个可验证步骤
$WB update --id … --token <token> --status blocked --reason "…"  # >5 分钟等待前（等人用 waiting）
$WB note --id … --token <token> --title … --conclusion … --evidence …  # 形成结论那一步就写
$WB step --id … --token <token> --n <k> --evidence "<验收命令实际输出>"  # 施工单每步
$WB done --id … --token <token> --summary "<数字+对象+路径>" --artifacts "<相对路径>"
```

- **开工先对齐需求（v3.2）**：分析（目标/约束/未知）→ 会改变做法的疑问一次列 ≤5 条问用户 → 人话总结 → 用户明确回"确认/可以/开始" → 写需求单 `plans/<日期>-<短名>.md`（模板 `模板-需求单.md`，确认原话抄进 `## 用户确认`）→ 施工单加 `- 需求单：<路径>`。缺需求单 `start --plan` 会被拒 rc 2；接续历史单用 `--nobrief "<理由>"`。
- **token 防冒名**：start 打印的 `token=` 是身份凭证，update/note/step/done 不带匹配 `--token` 一律 exit 3；上下文压缩后 `list --mine <token>` 找回，不要再 start。

- 先验证、后施工、最后测试：想法没证实开验证单（假设+判据，不写测试）；证实后开施工单（依据+每步验收命令）；测试只对验证过的行为写。
- 退出码 ≠0 = 没写。2=内容校验不过，3=身份/生命周期不允许；先看报错，别盲目重试。
- 协议全文与门禁细节以项目内 PROTOCOL.md 为准（仓库与实例可能有版本差，升级用流程 A 的 --force）。

## 流程 C · 看实况

```bash
python <项目>/.workbench/desk.py      # 端口见 <项目>/.workbench/desk.port；被占直接报错，不叠绑
python <项目>/.workbench/desk.py --host 0.0.0.0   # 显式对局域网开放（无鉴权）；默认只本机，日常别加；WSL 里默认就是 0.0.0.0
python <项目>/.workbench/desk.py --status | --stop | --restart   # 探活 rc 0/1 | 按 desk.pid 停 | 停旧再起
python <项目>/.workbench/watchdog.py --install   # 登录自启常驻看门狗：30s 探活、连续 3 次没应答自动 restart（每工作区一个，最长约 45s 恢复）
```

只读：全员卡（状态/task/progress/施工单 K/N/next/卡点/多久没动）、事件流、结论笔记。写入仅 `desk.port`（缺省时补）、`desk.pid`、`watchdog.pid`、`watchdog.log`。**起完台子第一条回复就给网址**（`http://127.0.0.1:<desk.port>`），别让用户问端口。**WSL 工作区**：台子默认绑 `0.0.0.0`，网址要报宿主机可达的 `http://<WSL-IP>:<port>`（Windows 的 localhost 不会转发到 WSL，`desk.py --status` 会给这个地址）。**台子掉了先 `desk.py --status`；装了 watchdog 会自动拉起，想确认就看 `watchdog.log`。**

## 流程 D · 合规：发现与强制（用户问"agent 不遵守怎么发现 / 怎么让他遵守"）

```bash
python <项目>/.workbench/wb.py audit            # rc 0 干净 / rc 1 有可疑，逐卡列出；--fix 只去明文 token
python <项目>/.workbench/wb.py hooks --client workbuddy|dsh|claude-code   # 装 SessionStart 自动登记 + Stop 收尾守卫
```

四级，缺一级就有盲区（审计全文 `review/2026-12-02-compliance-audit.md`）：

| 级 | 手段 | 灭什么 | 局限 |
|---|---|---|---|
| L1 文档 | 项目 `AGENTS.md` Session Startup + PROTOCOL | 读了文档的 agent | 软约束，不读就没发生 |
| L2 门禁 | wb.py 拒越权写（token / 裸 done / 单未走完 / beat 限速） | 写了但不合规 | 看不见"没写" |
| L3 hook | SessionStart 自动登记；Stop 守卫把"仍 working"喂回模型 | 从未 start 的会话；start 后静默消失 | 守卫最多阻塞 2 次后放行留痕；dsh 无 `stop_hook_active` |
| L4 审计 | `wb.py audit`：明文token / 直写嫌疑 / 重开≥3 / force≥2 / 刷心跳 / 复用证据 / 孤儿子卡 / 单子✓不符 / 守卫放行 | 事后可发现 V3–V9 | 只报不拦；noplan 改代码、证据真伪查不出，靠人抽核 |

回答用户时先给结论：**协议对"写了"很硬，对"没写"只能靠 L3 hook 和 L4 audit**；`audit` 出来的清单要逐条给用户；`--fix` 只去明文 token，其余问题只报不改，处置由用户定。

**受保护文件确认（L4 扩展）**：`wb.py confirm --id … --token … --file <受保护文件> --original "<用户许可原话>"` 把当前 hash + 原话写进 `.workbench/protected.json`；`audit` 对受保护文件比对当前 hash 与快照，不同报"未确认改动"，无快照报"未登记许可"。受保护清单 = `wb.py` 的 `PROTECTED` 常量（可扩）。**首次启用先对当前存量 confirm 建基线**，否则首次 audit 会报"未登记许可"。边界：这是**事后可发现、可追溯，不是事前强制**——agent 改完再自己 confirm 就能洗白，原话也无法验真；要真强制"改前必问"只能靠 PreToolUse hook（用户默认不走）。措辞避免"保证改前问过"。

## 陷阱

- Windows gbk 控制台打印 ✓ 会崩：命令前设 `PYTHONIOENCODING=utf-8`（或 `chcp 65001`）。
- 读 JSON 用 `utf-8-sig`（PowerShell 写出的文件带 BOM）。
- 传参值内不要出现 `" $ ` %`；长值走文件。
- 不要把 PROJECT.md 放进 skill 分发；不要把运行数据（agents/notes/events）提交进 skill。
- 多客户端共用一个项目目录时，id 必须各自唯一（`<client>-<role>-<短名>`），不借别人的 id。

## 验证

init 后 `wb.py list` rc=0；`start --noplan "测试"` → `done --summary "1 条测试 rc=0，产物 .workbench/agents/<id>.json"` 全 rc=0 即通路。

## 回归评测（skill-up，可选加速器）

**白泽的验证不依赖 skill-up**：门禁（wb.py）+ 每步验收命令零依赖自成闭环；skill-up 只是把门禁电池批量回放的可选工具，未安装时一切照常。

改 wb.py / PROTOCOL / SKILL.md 后跑门禁回归（零模型开销，哑引擎 + script judge）：

```bash
skill-up run evals/eval.yaml        # 3 组门禁：生命周期 / 笔记与单子 / 并发，约 1 分钟
```

行为评测（真 codex 引擎，装本技能后是否照协议落盘；消耗一次 codex 额度）：

```bash
skill-up run evals/eval-agent.yaml
```

报告在 `<技能目录>-workspace/iteration-N/`。回归只在**开发仓库**跑（安装副本不含 evals）：`cd ~/www/baize-skill && skill-up run evals/eval.yaml`。注意：skill-up 会把 judge 脚本拷到临时目录执行，.ps1 里已做回退（找不到 gates.py 时用环境变量 `BAIZE_REPO` 指向仓库，见 README「回归评测」）；新增 judge 脚本要照此办理。