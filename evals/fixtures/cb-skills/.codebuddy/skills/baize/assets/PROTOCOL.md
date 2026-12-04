# 白泽图 · Workspace Agent Protocol

> 凡在本工作区工作的 agent，不论客户端，一律遵守本文件。规则只在此处定义；操作入口见 `SKILL.md`，项目说明见 `README.md`。
> 版本锚：`python .workbench/wb.py version`。

## 0. 总则

1. 结论、进度、下一步、卡点都落到 `.workbench/` 的结构化文件，不留在对话上下文。人只看白泽台。
2. 先验证、后施工、最后测试。想法没证实不开施工单；施工单没走完不 done；验收只认实际输出。
3. 心跳可检验：冒名、裸 done、刷心跳、同值更新会被拒绝或标记。

## 1. 目录

```
.workbench/
├── PROTOCOL.md        本文件（规则真源）
├── wb.py              唯一写入工具  wb.cmd  Windows 入口（CRLF）
├── desk.py / desk.html / watchdog.py   只读台与守护
├── plans/             需求单 / 验证单 / 施工单（模板常驻）
├── agents/<id>.json   每个 agent 一份心跳（原子覆盖写）
├── events.jsonl       状态变化追加行
├── notes/<日期>/<id>.md   结论笔记（追加写）
└── review/            对抗评审与变更日志
```

- 一单一文件 `plans/<日期>-<短名>.md`，不建子目录。
- `events.jsonl` >5MB 时整卷改名归档（保留不删）再新建。
- 母本（`skills/baize/assets/`）为版本真源，工作区 `.workbench/` 为生效真源。执行、验收、审计以工作区为准；两边漂移先比对哈希再显式升级。
- `PROJECT.md` 是项目绑定，不得抵触本文件（冲突以本文件为准）。
- 运行数据不进 git、不随 skill 分发。

## 2. 身份

| 项 | 规则 |
|---|---|
| id | `^[A-Za-z0-9][A-Za-z0-9_\-/]{0,63}$`；禁 `:` `__` `//` 结尾 `/`。结构 `<client>-<role>-<短名>`。 |
| 一个会话一个 id | 同 id 30 分钟内非 done 再 `start` 拒；`start` 时旧 task/summary/artifacts 进 `history`（留 5 轮）。 |
| token | `start` 发 8 位 hex；JSON 只存 sha256。上下文压缩后用 `list --mine <token>` 找回，**不要再 start**。泄露即 `rotate --id --token`。 |
| 孤儿认领 | `claim --id <孤儿> --by <新父id> --token <新父token>`；非孤儿拒 2。 |
| 跨工作区迁移 | `start --carry <旧卡json路径> --token <旧卡token>`；新 id 重新起。 |
| 子 agent | id 必须为 `<父id>/<子名>`；**派单前先 `start` 子 id**，收回即 `done`；父 `done` 时子未收尾则拒（`--force` 标 orphan）。长时间脚本用 `<id>/script` 子 id。 |
| client/role/parent | 只在 `start` 设，`update` 不许改。 |

## 3. 状态

| 状态 | 谁能让它继续 | 必填 |
|---|---|---|
| `working` | 自己 | `--task`；预计 >5 分钟建议 `--eta 1–240`(分) |
| `blocked` | 另一个 agent / 外部系统 | `--reason` + `--blocked-on <id 或 系统>` |
| `waiting` | 用户 | `--reason` + `--question "<一句要用户回答的话>"` |
| `done` | 没人 | `--summary`（含数字+路径）+ `--artifacts`（相对路径）；给人的待办用 `--handoff` |

- 失联只对 `working` 判：黄 = max(10 min, eta×1.5)，灰 = max(30 min, eta×2.5)；`age<0` 标"时钟错乱"。`waiting` 不老化；`blocked` 继承被等者失联色，否则 30 min 黄。多机时钟按绝对时间排序，偏差只标 skew。
- 红只表示"现在需要你做一件事"：waiting、handoff、blocked 指向已灰的 agent。
- `working` 带 `--reason` 拒；`--progress` 只接受 `N/N` 或 `P<n>…`；同值更新距上次 beat <30s 拒（防刷）。
- 会话结束前自己的卡必须离开 working（done/blocked/waiting）。装了 Stop 守卫的客户端会阻塞并喂回"先收尾"，最多 2 次，第 3 次放行并留 `stopguard/<id>.json`。

## 4. 生命周期与拒绝条件

```
start ──► working ──update(有变化)──► working
            ├──update(同值)──► beat（不动 updated_at，beats+1）
            ├──blocked/waiting──► 等 ──update──► working
            └──note（任何时候，不动 updated_at）──► done
done 后：update / rotate / confirm 拒；note 允许但不改心跳；再 start = 新一轮
```

| 动作 | 拒绝条件 → 单码 | 退出码 |
|---|---|---|
| start | id 非法→2；30 min 内活跃非 done→3（`--force` 例外）；无 `--plan` 也无 `--noplan`→2 | 2 / 3 |
| update | 未 start→3；done→3；token 不符→3；working+reason→2；progress 格式错→2；eta 越界→2；同值 <30s→2 | 3 / 2 |
| note | 未 start→3；token 不符→3；title/conclusion/evidence 缺或"无"→2 | 3 / 2 |
| step | token 不符→3；未登记单/步号不在单内（只认 `1 / 1.1 / 1.1.1` 数字层级）/重复/evidence<4 字→2 | 3 / 2 |
| confirm | 未 start→3；done→3；纯 noplan 卡→3；token 不符→3；改受保护文件缺施工单/对应主题评审/实测输出→3；文件不在 `PROTECTED`→2；缺 `--original`→2 | 3 / 2 |
| done | token 不符→3；单未走完（`--aborted` 例外）/summary 无数字+路径/artifacts 不存在或绝对路径/子未收尾（`--force` 例外）→2 | 3 / 2 |
| stop | 无 token 且无 `--force`→3；无 `--reason`→2 | 3 / 2 |
| 任何 | 退出码 ≠0 = **没写**。先 `list --mine` 看状态，同一动作最多 3 次，仍败则 `note` 记原因转 `waiting`/`blocked` | — |

**受保护文件确认**：`wb.py confirm --id … --token … --file <路径> --original "<用户许可原话>"` 把当前 sha256 + 原话写进 `protected.json`。受保护清单 = wb.py 的 `PROTECTED` 常量（AGENTS.md、CLAUDE.md、PROTOCOL.md、wb.py、SKILL.md、母本 PROTOCOL.md、母本 wb.py）。`audit` 比对当前 hash 与快照：不同报"未确认改动"，无快照报"未登记许可"；另给两类提示（不计 rc）：noplan 理由含运维/返工/修正/提交前/沿用却 confirm 受保护文件、confirm 事件标记旧快照 sha 与当前不同（先改后登记）。首次启用先 `confirm` 建基线。能力边界：这是**事后可发现**，不是事前强制——要真强制"改前必问"需 PreToolUse hook。

## 5. 工作流

**需求单**：`start` 之后、开施工单之前，先分析（目标/约束/未知）、把会改变做法的疑问一次列完 ≤5 条问用户（能自己查的不问）、用人话总结、用户明确回"确认/可以/开始"才生效。写 `.workbench/plans/<日期>-<短名>.md`（模板 `模板-需求单.md`），确认原话抄进 `## 用户确认` 段内的 `- 原话：`。

施工单门禁：必须写 `- 需求单：<相对路径>` 指向一份首行含"需求单"、有 `## 用户确认`、该段内 `- 原话：` 非空的文件；缺任一项 `start --plan` / `update --plan` / `plan` rc 2。`--nobrief "<理由>"` 显式跳过并记卡（audit 可见）。研究/评审/运维/生成类用 `--noplan`，不受此限；但改 `AGENTS.md` / `CLAUDE.md` / `PROTOCOL.md` / `wb.py` / `SKILL.md` / 母本 `wb.py` / 母本 `PROTOCOL.md` 一律施工单，禁 `--noplan`。

验收命令至少要能检出一次失败态（负向 / 边界 / 拒绝路径），不能只测正常路径；只写"exit 0"不算验收。

| | 验证单 | 施工单 |
|---|---|---|
| 什么时候 | 想法/路线没证实 | 验证单判"成立"后，或改动无需验证 |
| 必填 | 首行含"验证单"；`- 假设：`一句可推翻；每步有判据 | `- 依据：`指向验证单结论/任务书；`- 需求单：`；每步有**验收命令 + 期望输出**，且至少一条能检出失败态 |
| 测试 | 不写 | 只对已验证行为写，放实现步骤之后 |
| 收尾 | `done --summary` 含成立/不成立/部分成立 + 依据 | 每步 `step --evidence "<实际输出>"`，全 ✓ 才能 done |

- 按单子走：步骤标题只用数字编号（`1 / 1.1 / 1.1.1 / 2.1`），禁 `S1` 等字符前缀；每步先跑验收命令，把实际输出关键行写进 `step --evidence`；单子外改动不做，要改先换单（`update --plan`，旧单 `--aborted`）。
- 改受保护文件：`confirm` 还查调用卡施工单主题对应的 `VERIFY-<日期>-<主题>.md`、`accepted/<日期>-<主题>-rA.md`/`-rB.md`，且三份都要有"实测"和 `rc=`；缺一即 rc 3。主题 = 施工单名去日期前缀和 `-build` 后缀。
- 换标只严不松：施工单改验证单，done 仍须全部 step 走完。
- 证据防伪造：step 记 sha256(evidence)，同哈希复用标 `touch_suspect`。

## 6. 笔记

```
## NNN · HH:MM <标题>            ← 编号由印生成，引用写 <id>#NNN
- 结论：<≥8 字，可被引用>
- 依据：<文件/数据/输出路径，或"实测 <命令>"，不许"无">
- 决策：<因此做什么/不做什么>      ← 没有就不写
- 待办：<下一步，给谁>             ← 没有就不写
```

形成结论的那一步就写，不攒。跨日引用写 `<id>@<YYYY-MM-DD>#NNN`。

## 7. 命令

入口：`python <工作区>/.workbench/wb.py`（Windows 可用 `.workbench/wb.cmd`）。一切路径相对 wb.py 所在工作区，不依赖 cwd。传参用双引号包；值内不含 `"` `$` `` ` `` `%`；`--next=-先读` 处理以 `-` 开头的值。

```bash
WB="python .workbench/wb.py"
$WB start  --id qw-leader --task "为 A001 出草稿并过 QA" --eta 40 --next "抽 3 seed"
$WB start  --id qw-tooling --task "白泽印 v2 加锁" --plan .workbench/plans/2026-12-01-wb-v2.md
$WB start  --id review/kimi --task "v2 评审" --noplan "评审，不改代码"
$WB update --id qw-leader --progress "2/5" --next "3 开包"
$WB update --id qw-leader --status blocked --reason "rd-prompt 58 分钟未返回" --blocked-on hive/rd-prompt
$WB update --id qw-leader --status waiting --reason "等用户选 QA 模型" --question "QA 用 Jev 还是像素检查？"
$WB note   --id qw-leader --title "抠图路线定型" --conclusion "棚拍图用 GrabCut v2" --evidence "实测 P0 报告 §8"
$WB step   --id qw-tooling --n 1 --evidence "exit 0, 600/600 行, 0 坏行"
$WB confirm --id qw-leader --file AGENTS.md --original "用户许可改 AGENTS.md"
$WB done   --id qw-tooling --summary "13 步全过，3 份自测 600/600" --artifacts "out/A001/x.mp4"
$WB list --mine <token>         # 压缩后找回自己
$WB list                        # 全员
$WB audit [--fix]               # 合规审计，rc 1 = 有可疑；--fix 只去明文 token
$WB hooks --client workbuddy|dsh|claude-code [--dry-run]
```

退出码：0 写了；2 内容校验不过；3 身份/生命周期不允许。

## 8. 客户端接入

| 客户端 | 读哪里 | 要做的 |
|---|---|---|
| 千问办公 / Codex | 工作区 `AGENTS.md`（自动加载） | 开工 `start`，按 §3–§5 |
| Claude Code | `CLAUDE.md` → 指向 `AGENTS.md` | 同上 |
| WorkBuddy / 其他 | 开场第一句让它读 `.workbench/PROTOCOL.md` | 同上 |
| DeepSeek Harness (dsh) | `dsh-agent-instructions` 自动注入项目 AGENTS.md 链；hook 经 `hooks-claude-code` 桥接 | 同上 |
| 多 agent 编排 | 项目的 `.workbench/PROJECT.md` | 父派单即登记、收回即收尾 |

`wb.py hooks --client <c>` 装 SessionStart 自动登记 + Stop 收尾守卫（幂等、先备份）。WorkBuddy 写 `~/.workbuddy/settings.json`，Claude Code 写项目 `.claude/settings.json`，dsh 只写 `.workbench/hooks/dsh-hooks.json` 并打印 profile 片段。

## 9. 白泽台

`python .workbench/desk.py`（无参，端口落 `desk.port`，按工作区哈希 8788–8887，被占直接报错不叠绑）。默认只听 `127.0.0.1`，本机免口令；`--host 0.0.0.0` 对外时，非本机访问必须带只读口令（`?token=...` / `X-Baize-Token` / Cookie），无口令返回 401。口令存 `.workbench/desk.token`（32 位十六进制，删文件即轮换），启动/`--status`/SessionStart 给出的对外网址自动带 `?token=...`。WSL 工作区默认绑 `0.0.0.0` 并报带口令的 `http://<WSL-IP>:<port>/?token=...`。`/file` 只服务工作区内真实文件。

**启动即报门**：起完台子（含 `--restart`）下一条回复直接给完整可点网址，不许只说"已启动"，不许等用户问端口；对外台子的网址必须带 `?token=...`。台子没在跑不许报网址。

`--status` / `--stop` / `--restart` 探活停机；`watchdog.py` 每 30s 探活，连续 3 次没应答自动 restart，每工作区一个。

只读：全员卡、事件流、结论笔记、审计。写入仅 `desk.port` / `desk.pid` / `desk.host` / `desk.token`（非回环时）/ `watchdog.pid` / `watchdog.log`。

## 10. 合规

四级，缺一级有盲区：L1 文档（软约束）、L2 门禁（拒越权写）、L3 hook（SessionStart 自动登记、Stop 守卫）、L4 audit（事后发现）。协议对"写了"很硬，对"没写"只能靠 L3 和 L4。

`wb.py audit` 逐卡列出可疑（明文 token / 直写嫌疑 / 重开≥3 / force≥2 / 刷心跳 / 复用证据 / 孤儿子卡 / 单子✓不符 / 受保护文件未确认改动 / 守卫放行），rc 1 = 有可疑。`--fix` 只去明文 token，其余只报不改，处置由用户定。

## 11. 修订

改本协议或母本：先开验证单或施工单 → ≥2 份带实测对抗评审 → `VERIFY.md` → `accepted/` → 同步母本并 push。仓库修订纳入同一流程，不受理"只改仓库不留记录"。
