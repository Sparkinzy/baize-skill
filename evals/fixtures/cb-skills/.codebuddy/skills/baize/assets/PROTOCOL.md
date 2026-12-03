# 白泽图 · Workspace Agent Protocol v3.2

> 白泽：知万物之名。凡在本工作区做事的 agent，有名（id）、有形（心跳）、有据（单子与笔记），白泽台上无所遁形。
> 适用：所有在**本文件所在工作区根目录**（`.workbench/` 的上一级）下工作的 agent，不论客户端是千问办公、WorkBuddy、Codex、Claude Code、DeepSeek Harness (dsh) 还是其他。
> 便携：本协议与白泽印不绑定任何项目。引入新项目：`python <已有项目>/.workbench/wb.py init <新项目目录>`。项目专属绑定（专用面板、业务接入）写 `.workbench/PROJECT.md`，不进本文件。
> 版本：v3.2（2026-12-03）。v2 基线由 6 份对抗评审汇总修订；此后各版变更按 §10 实施状态表逐条登记，评审记录在各工作区 `.workbench/review/`。

## 0. 三条总则

1. **凡是形成的结论、正在做的进度、下一步、卡在什么，都落到 `.workbench/` 下的结构化文件里**，不留在对话上下文。人只看白泽台，不翻对话。
2. **先验证、后施工、最后测试。** 想法没证实不开施工单；施工单没走完不 done；验收只认实际输出。
3. **心跳可以被检验。** 写心跳的工具对所有人一样：冒名、裸 done、刷心跳、同值更新，都要被拒绝或被台子标出来。

## 1. 目录

```
.workbench/
├── PROTOCOL.md        本文件（白泽图，通用）
├── PROJECT.md         本项目绑定（专用面板、业务接入；新项目可无）
├── wb.py              唯一写入工具（白泽印，stdlib）  wb.cmd  Windows 入口（CRLF）
├── desk.py            便携只读台（stdlib）  desk.html  台子页面
├── plans/             验证单 / 施工单（模板-验证单.md、模板-施工单.md）
├── agents/<id>.json   每个 agent 一份心跳（当前状态，覆盖写，原子）
├── events.jsonl       每次状态变化追加一行（字节锁）
├── notes/<YYYY-MM-DD>/<id>.md  结论笔记（追加写，编号）
└── review/            对抗评审：BRIEF*.md → 评审.md → VERIFY.md → accepted/
```

**目录形态定稿**：`plans/` 一单一文件（`日期-短名.md`），不建子目录；两份模板常驻。`--eta` **可选**：给则夹 1–240 分（越界拒 2），不给按默认 10/30 min 判失联；预计 >240 分钟的任务拆步（§8），不夹上限。

**events 轮转**：`events.jsonl` >5MB 时整卷改名 `events-<时间戳>.jsonl` 归档（保留不删）再新建；台子与 audit 只读当前卷，历史查归档。阈值是工程默认，改它先换单。

**PROJECT.md 不得抵触本文件**（冲突以 PROTOCOL 为准）。**init 源丢失恢复**：安装副本在 `~/.agents/skills/baize/`（`npx skills add Sparkinzy/baize-skill -g -a codex`，升级用 `npx skills update baize`），开发仓库在 `~/www/baize-skill/skills/baize/`（维护者 `python tools/sync_baize.py --from-project` 把工作区工具同步进去再 push）；工作区 `.workbench` 损坏用任一份的 `wb.py init <目录> --force` 重建工具（agents/events/notes 数据不在母本，靠 git 恢复）。**半写容错**：events 尾行损坏时读端逐行跳过（desk/monitor 实测不崩）；agents 靠原子写不产生半写。

**部署形态与定源**：skill 有两份——开发仓库 `~/www/baize-skill/skills/baize/`（维护者改这里并 push）与安装副本 `~/.agents/skills/baize/`（`npx skills add` 装出的文件副本，`SKILL.md` + `assets/`）；两份都只负责版本与分发，不是工作区，不写心跳、不纳入 audit。**开发仓库为版本真源，工作区为生效真源**：agent 的执行、验收与审计以项目 `.workbench/` 实际文件为准，并以 `wb.py version` / `source.json` 的版本锚双登记；两边漂移时先比对哈希并显式升级，不让仓库暗中改变工作区行为。**仓库修订纳入同一评审流程**：无论改工作区协议还是仓库 `skills/baize/assets/`、`SKILL.md`，都走施工单 → ≥2 份带实测对抗评审 → `VERIFY.md` → `accepted/` → 同步仓库并 push；禁止只改仓库绕过施工与评审记录。

## 2. 身份

| 项 | 规则 | 印 |
|---|---|---|
| id | `^[A-Za-z0-9][A-Za-z0-9_\-/]{0,63}$`；禁 `:` `__` `//` 结尾 `/`（`:` 会进 NTFS 备用数据流，`__` 与 `/` 的转义碰撞）。文件名映射：`agents/<id 中 / 替换为 __>.json`，由印自动完成；id 本身禁 `__`，故无碰撞 | 强制 |
| 结构 | `<client>-<role>-<短名>`，例如 `qw-leader-hive`、`codex-research`、`wb-tooling` | 约定 |
| 一个会话一个 id | 同一 id 30 分钟内非 done 再 `start` → 拒；`start` 时上轮 task/summary/artifacts/next 进 `history`（留 5 轮） | 施工单 S5 |
| token | `start` 发 8 位 hex，写进 JSON 和 stdout 的 `token=`。上下文被压缩后：`list --mine <token>` 找回 → `update`；**不要再 start** | 施工单 S5 |
| token 轮换 | 泄露即 `rotate --id --token`：发新 token、旧 token 即废；done 卡拒 3 | v2.5 |
| 孤儿认领 | `claim --id <孤儿> --by <新父id> --token <新父token>`：parent 改新父、orphan 清；非孤儿拒 2 | v2.5 |
| 找不回 | 按 cwd/task 文本认；认不出就 `start` 新 id，task 里写"（接续 <旧 id>）" | 约定 |
| 跨工作区迁移 | `start --carry <旧卡json路径> --token <旧卡token>`：history 收旧 task/summary/时间，新卡记 `carried_from{id,cwd,at}`；新 id、新 client 重新起。`blocked-on` 指向外部工作区 id 时只展示不解析 | v2.4 |
| 子 agent | id 必须是 `<父id>/<子名>`，`start --parent` 自动填。**父对子负全责**：**派单前先 `start` 子 id**（登记成功才派）；派发失败先 `done --summary "派发失败：<原因>"` 收尾子再重派，收不回用 `--force`；收回即 `done`；父 `done` 时子未收尾 → 拒，`--force` 则子标 `orphan`。重派复用同 id 时 parent 由 id 前缀决定、指向新轮父卡，无死父悬挂 | 施工单 S5/S7 |
| 脚本心跳 | 长时间脚本用 `<id>/script` 子 id，不借 agent 自己的 id（否则掩盖"人没动、只有脚本在动"） | 约定 |
| client/role/parent | 只在 `start` 设，`update` 不许改 | 施工单 S6 |

## 3. 状态：按"谁能让它继续"划分

| 状态 | 谁能让它继续 | 必填 | 台上颜色 |
|---|---|---|---|
| `working` | 自己 | `--task`；预计 >5 分钟建议 `--eta 1–240`(分)，不给按默认阈判失联 | 蓝；超时黄、灰 |
| `blocked` | 另一个 agent / 外部系统 | `--reason` + `--blocked-on <id 或 系统>` | 继承被等者的失联色；被等者没失联则 30 分钟黄 |
| `waiting` | 用户 | `--reason` + `--question "<一句要用户回答的话>"` | **红**，t=0 起 |
| `done` | 没人 | `--summary` + `--artifacts`；给人的待办用 `--handoff` | 绿；有 handoff 归"等你"红 |

- `thinking` 删除（与 working 在计数、失联上完全等价，旧文件兼容读取）。
- **红只表示"现在需要你做一件事"**：waiting、handoff、blocked 指向已灰的 agent。按时变色的只有黄（旧了）和灰（可能已结束）。
- `working` 带 `--reason` → 拒（workng 不是等待；要等就换 blocked/waiting）。
- `--progress` 只接受 `N/N` 或 `P<n>…` 阶段名；长文本进 `--next` 或 `note`。
- **beat 限速**：同值更新距上次 beat <30s → 拒 2（防刷心跳；有实际变化的 update 不受限、不刷限速窗）。`--force` 使用次数累计进 `force_count`（start/done/stop 三处），台子可查，不进七度量。

**失联判定（白泽台）**：只对 `working` 判。黄 = max(10 min, eta×1.5)，灰 = max(30 min, eta×2.5)；`age<0` 标"时钟错乱"不判灰。`waiting` 不按自身时间老化；`blocked` 继承被等者失联色、被等者没失联则自身 30 min 黄（desk.py 与 hive_monitor 同口径，v2.4 统一）。**多机时钟**：`now_iso` 带本地偏移（ISO8601），跨机排序按绝对时间；时钟偏差只标 skew 不猜测容忍度。

## 4. 生命周期与幂等

```
start ──► working ──update(有变化)──► working
            │ ├──update(同值)──► beat（不动 updated_at，beats+1）
            │ ├──blocked/waiting──► 等 ──update──► working
            │ └──note（任何时候，不动 updated_at）
            └──► done ──handoff──► 等用户
done 后：update → 拒；note 不许改 updated_at；再 start = 新一轮
```

| 动作 | 拒绝条件 → 单码 | 退出码 |
|---|---|---|
| start | id 非法→2；30 min 内活跃非 done→3（`--force` 例外）；无 `--plan` 也无 `--noplan`→2 | 2 / 3 |
| update | 未 start→3；status=done→3；token 不符→3；working+reason→2；progress 格式错→2；eta 不在 1–240→2；同值更新距上次 beat <30s→2；client/role/parent 传入=忽略不拒 | 3 / 2 |
| note | 未 start→3；token 不符→3；title/conclusion/evidence 任一缺或"无"或 conclusion <8 字→2 | 3 / 2 |
| step | token 不符→3；未登记单/步号越界/重复/evidence <4 字→2 | 3 / 2 |
| done | token 不符→3；单未走完（`--aborted` 例外）/summary 无数字+路径/artifacts 不存在或绝对路径/子未收尾（`--force` 例外）→2 | 3 / 2 |
| stop | 无 token 且无 `--force`→3；无 `--reason`→2；事件记 `force=true/false`（v3.0，audit 可见谁强停） | 3 / 2 |
| rotate | 未 start→3；status=done→3；token 不符→3 | 3 |
| claim | 非孤儿→2；新父未 start→3；新父 token 不符→3 | 2 / 3 |
| audit | 只读比对名册/事件/单子，不拒写；有问题 rc 1 并逐卡列出，`--fix` 只去明文 token | 1 |
| hooks | `--client workbuddy\|dsh\|claude-code` 装客户端 hook（幂等、先备份）；`--dry-run` 只打印 | 0 / 2 |
| 任何 | 退出码 ≠0 = **没写**。不要凭感觉重试：先 `list --mine` 看当前状态 | — |

**收尾义务（v3.0）**：会话结束前，自己的卡必须离开 working（done / blocked / waiting）。装了 Stop 守卫的客户端（§8）会话结束时卡仍 working → 守卫阻塞并把"先收尾"喂回模型，最多 2 次，第 3 次放行并留 `stopguard/<id>.json`（`audit` 列为"守卫放行"）；没装守卫的靠 `audit` + 人处置。

## 5. 工作流：需求单 → 验证单 / 施工单 → 测试

**需求单（v3.2，用户指令 2026-12-03）**：`start` 之后、开施工单之前，必须先对齐需求——分析（目标 / 约束 / 未知与结论）、把会改变做法的疑问**一次列完 ≤5 条**问用户（能自己查的事实不问），然后用人类语言总结（"你要什么 / 我打算怎么做 / 不做什么 / 要你拍板的"）发用户，**用户明确回"确认/可以/开始"才算确认**。结论写 `.workbench/plans/<日期>-<短名>.md` 需求单（模板 `模板-需求单.md`），确认原话抄进 `## 用户确认`。**门禁**：施工单必须写 `- 需求单：<相对工作区根的路径>`（`.workbench/plans/x.md` 或 `plans/x.md` 都认），且该文件首行含"需求单"、有 `## 用户确认` 段、该段内 `- 原话：` 非空非占位；缺任一项 `start --plan` 直接 rc 2。验证单与 `--noplan` 不受此限（探索/研究不需要用户先点头）。接续历史单或用户明确要求跳过时用 `--nobrief "<理由>"`，卡片记 `nobrief`，审计可见。

`start` 必带 `--plan <单子>` 或 `--noplan "<理由>"`。研究/评审/运维/生成类用 `--noplan`；**要改代码或要证实一个想法，先开单**。单子是 markdown，放 `plans/`，用模板起头，步骤用 `### S<n> <动词+对象>` 起头。

| | 验证单 | 施工单 |
|---|---|---|
| 什么时候 | 想法/路线没证实 | 验证单判"成立"后，或改动本身无需验证 |
| 必填 | 首行含"验证单"；`- 假设：`一句可被推翻；每步有**判据**（什么输出=成立/不成立） | `- 依据：`指向验证单的结论编号 / 任务书 / 事实卡；`- 需求单：`指向已确认的需求单；每步有**验收命令 + 期望输出** |
| 测试 | **不写** | 只对验证过的行为写，放在实现步骤之后 |
| 收尾 | `done --summary` 含 **成立 / 不成立 / 部分成立** + 依据 | 每步 `step --evidence "<实际输出>"`，全部 ✓ 才能 `done` |

- 两张单子开头都有一节 **拷问**（grilling 的搬法：事实自己查，决策才问人）：验证单答"最先在哪露馅 / 反例 / 放弃条件"；施工单答"最可能跑偏的地方 / 哪一步会让后面全白做 / 要人拍板的"。要人拍板的先 `waiting`。
- **按单子走，不按记忆走**：每步先跑该步验收命令，把实际输出关键行写进 `step --evidence`，印追加到单子底部"执行记录"（这就是验收单，不另建文件）。单子外的改动不做；要改先换单（`update --plan`，旧单未走完须 `--aborted`）。
- **效率规则**：验收命令写一条能原样执行的，不是整套回归；验证阶段跑通判据就算过；验证不成立就停，写 `note`，不开施工单。
- **类型由首行标记定，换标只严不松**：验证单改标施工单→多要依据行+每步验收命令；施工单改标验证单→done 仍须全部 step 走完（"单未走完"门禁不分类型）+判定词。故换标题不构成绕过。
- **证据防伪造**：step 记 sha256(evidence) 入单；同哈希复用→agent 标 `touch_suspect`（不拒写），供审计复核。

## 6. 笔记（结论必须落盘）

```
## NNN · HH:MM <标题>            ← 编号由印生成，引用写 <id>#NNN
- 结论：<≥8 字，可被引用>
- 依据：<文件/数据/输出路径，或"实测 <命令>"；不许"无">
- 决策：<因此做什么/不做什么>      ← 没有就不写这行
- 待办：<下一步，给谁>             ← 没有就不写这行
```

形成结论的**那一步**就写，不攒；笔记不刷心跳、不改状态。引用 `<id>#NNN` 指当日；跨日引用写 `<id>@<YYYY-MM-DD>#NNN`（note ok 行已带日期）。

## 7. 工具用法

**入口**：`python <工作区>/.workbench/wb.py`（一切路径相对 wb.py 所在工作区根，不依赖 cwd）；Windows 可用 `.workbench/wb.cmd`（固定解释器、CRLF；exit 9009 = 没找到 Python）。`.cmd` 文件必须 CRLF，LF 会逐字符乱解析。

**传参**：值用双引号包；值内不要出现 `"` `$` `` ` `` `%`；以 `-` 开头的值写 `--next=-先读`。**禁字符是 shell 层约定，代码层不校验**（实测含 `%` 的 evidence rc=0）；值含禁字符时按 shell 规则包裹（PowerShell 用单引号包整值）或转义，不得截断/改写证据。值内换行/制表符允许（argv 与 JSON 承载）；单值 80 字为软限（建议不硬拒）；重复键 argparse 后值胜。

```bash
WB="python .workbench/wb.py"   # Windows 也可用 .workbench/wb.cmd

$WB start  --id qw-leader-hive --client qwenwork --role PM --task "为 A001 出 S1 草稿并过 QA" --eta 40 --next "抽 3 seed"
$WB start  --id qw-tooling --task "白泽印 v2 加锁" --plan .workbench/plans/2026-12-01-wb-v2.md
$WB start  --id review/kimi --task "v2 评审 人机交互" --noplan "评审，不改代码"
$WB update --id qw-leader-hive --progress "2/5" --next "S3 开包"
$WB update --id qw-leader-hive --status blocked --reason "rd-prompt 58 分钟未返回 T-P2-1" --blocked-on hive/rd-prompt-T-P2-1 --next "改派"
$WB update --id qw-leader-hive --status waiting --reason "等用户选 QA 模型" --question "QA 用 Jev 还是像素检查？"
$WB note   --id qw-leader-hive --title "抠图路线定型" --conclusion "棚拍图用 GrabCut v2，场景图搁置" --evidence "实测 P0 报告 §8 + cutout_v3 输出" --decision "A002/A003 改单色首帧" --todo "rd-pipeline 重做 S1_ff"
$WB step   --id qw-tooling --n 1 --evidence "exit 0, 600/600 行, 0 坏行"
$WB done   --id qw-tooling --summary "13 步全过，3 份自测 600/600" --artifacts ".workbench/wb.py,.workbench/plans/2026-12-01-wb-v2.md"
$WB done   --id qw-leader-hive --summary "3 段草稿入选，2 段返工" --artifacts "out/A001/x.mp4" --handoff "看成片，定 S4 是否返工"
$WB list --mine <token>     # 压缩后找回自己（★ 标记）
$WB list                    # 全员
$WB audit                   # 合规审计：明文token / 直写嫌疑 / 重开≥3 / force≥2 / 刷心跳 / 复用证据 / 孤儿子卡 / 单子✓不符 / 守卫放行（rc 1 = 有可疑）
$WB audit --fix             # 只修一项：去掉卡 JSON 里的明文 token
$WB hooks --client workbuddy|dsh|claude-code [--dry-run]   # 装 SessionStart 自动登记 + Stop 收尾守卫
```

退出码：0 写了；2 内容校验不过；3 身份/生命周期不允许。

**重试规范**：rc≠0 不盲重试——先 `list --mine` 读状态再决；同一动作最多 3 次（含首次），仍败则 `note` 记放弃原因并转 `waiting`/`blocked` 交人，不无限循环。

## 8. 各客户端接入

| 客户端 | 读哪里 | 要做的 |
|---|---|---|
| 千问办公 / Codex | 工作区 `AGENTS.md`（开工自动加载） | 开工 `start`，之后按 §3–§5 |
| Claude Code | `CLAUDE.md` → 指向 `AGENTS.md` | 同上 |
| WorkBuddy / 其他 | 不确定是否读 AGENTS.md：**开场第一句让它读 `.workbench/PROTOCOL.md`** | 同上 |
| DeepSeek Harness（dsh-desktop，命令 `dsh`） | 工作区 `AGENTS.md`：`dsh-agent-instructions` 在首个请求自动注入 `$DSH_HOME/AGENTS.md`（`~/.dsh/`）全局链 + 项目根到会话目录的 AGENTS.md 链；`CLAUDE.md` 内容重复时不重复注入 | 同上；hook（SessionStart 等）经 `hooks-claude-code` 桥接挂 profile `cordis.patch.yml`，`configPath` 指向 Claude Code 格式 hooks.json（本项目绑定见 PROJECT.md） |
| 多 agent 编排（swarm 等） | 该项目的 `.workbench/PROJECT.md` | 父代理派单即登记、收回即收尾；任务书末尾三行心跳模板照抄，不是自己想 |

**Stop 收尾守卫（v3.0）**：`wb.py hooks --client <c>` 把两个脚本写进客户端配置——`hooks/session_start.py`（SessionStart：有 `.workbench` 的会话自动 `start --id <client>-hook-<sid8>`，id/token 注入会话，agent 首步 `update --task`；dsh 的 `source=compact` 不动卡）与 `hooks/stop_guard.py`（Stop：本会话卡仍 working → 阻止停止并喂回"先 done/blocked/waiting"）。WorkBuddy 写 `~/.workbuddy/settings.json`、Claude Code 写项目 `.claude/settings.json`（都先备份 `.bak-<ts>`，幂等，配置启动时快照须彻底退出重开）；dsh 只写 `.workbench/hooks/dsh-hooks.json` 并打印 cordis.patch.yml 片段，**不代写用户 profile**。守卫自限：Claude Code/WorkBuddy 有 `stop_hook_active` 防循环；dsh 桥接 `stop_hook_active` 恒 false 且无连续阻塞上限，守卫本地计数最多阻塞 2 次，第 3 次放行并留痕。

**长任务派发规则**（教训：子代理会话重建后无句柄、杀不掉）：需要可停的任务走客户端的定时任务（进任务列表），不走子代理；执行者每跑完一步心跳；**心跳静默 >15 分钟且最终文件未出 → 判死 → `wb.py stop --id <id> --reason <理由>`（须匹配 token 或 --force）→ 重派**，简报注明"复用上一位临时目录里的测试，不要重跑"；已验收产出拷进 `accepted/`，僵尸晚到也以它为准。**cron 任务注册即 `start --id <client>-cron-<job名>`，每轮 `--force` 开新轮（上轮进 history）；预计 >240 分钟的任务拆步，不夹 eta 上限。**

**对抗评审规则**：评审必须带实测复现块（命令 + 实际输出 + rc），零实测的代码推演打回重做；核对人逐条抽核引用的代码行，结果写 `review/VERIFY.md`；通过的在 `accepted/`。

## 9. 白泽台（只读；写入仅 desk.port / desk.pid / watchdog.pid / watchdog.log）

**便携台**：`python .workbench/desk.py [--port N]`（只读、stdlib）。**启动即报门（v3.1）**：起台子（`desk.py`、`--restart`）后，agent 的**下一条回复必须直接给出可点网址** `http://127.0.0.1:<desk.port>`（WSL 工作区报 `http://<WSL-IP>:<desk.port>`，`desk.py --status` 直接给这条；`<desk.port>` 换成实际数字端口，别原样输出；端口以启动打印为准，显式 `--port` 时可能与 `desk.port` 不同），不许只说"已启动"，更不许等用户问"几号端口"——用户问了就是本条没做到。台子没在跑时不许报网址（先起，或明说没在跑）。watchdog 自动拉起时没有 agent 在场转述，不计入本条（见 §10）。**端口按工作区（v2.7）**：`--port` > `.workbench/desk.port` > 工作区路径哈希落 8788–8887 并写回 `desk.port`；被占（回环有人应答或已绑）直接报错退出、绝不叠绑；换工作区先看它的 desk.port，不默认 8788。**监听地址（v3.1）**：默认 `127.0.0.1`（仅本机）；`--host` 只认 `127.0.0.1`（含 `localhost`）与 `0.0.0.0`，指定具体网卡直接拒（rc 2）——`--status`/watchdog 探的是 127.0.0.1，否则会被静默降级回回环；`0.0.0.0` 才对外，无鉴权、能读工作区内任意文件，属有意识的安全降级，启动行打印实际绑定地址并告警。`/file` 只服务工作区内真实文件（`relative_to` 校验，兄弟前缀 `ROOT-x` 与 `..` 穿越一律 404）。**token 取舍（审计快照 W007）**：`token` 是写授权令牌、经模型上下文回传，台子本身只读且不持有明文 token，故默认封在本机；对外暴露的真实代价是工作区内容可见。**WSL（v3.1）**：`/proc/version` 含 microsoft 即判定 WSL，默认绑 `0.0.0.0` 并打印 `http://<WSL-IP>:<port>` 作为主网址——Windows 的 localhost **不会**自动转发到 WSL（本机实测：绑回环时宿主机完全访问不到），所以 WSL 里的 agent 报网址要报 WSL IP 那条；NAT 模式下局域网仍访问不到，镜像网络模式则等于对外暴露；`--host 127.0.0.1` 可强制回环（只剩 WSL 内可看）。WSL IP 每次重启可能变，换 IP 后按 `desk.py --status` 重新取；NAT 模式下局域网本来访问不到（除非你给该端口配了 portproxy 或开了镜像网络）。**工作区定位**：`--workspace` > 环境变量 `BZ_WORKSPACE` > 从 cwd 向上搜 `.workbench` > 脚本所在兜底（v2.5，不再读死脚本所在项目）；旧 JSON（无 proto）卡面标"未升级工作区"，不冒充新字段。读 `.workbench/`：全员卡（状态、task、progress、施工单 K/N、next、卡在什么、多久没进展、多久没心跳、最近笔记）、目录分布、事件流、结论笔记。项目增强面板（业务雷达、机台探测等）写 PROJECT.md，与便携台并行不悖。**计数口径**："在干"只数未失联的 working；失联的进"失联"；waiting/handoff/孤儿进"等你"；由目录推导的未登记条目进"卡住"并标"无名"。徽章文字随失联状态改写，灰卡不算在干。**五格归属定稿**：blocked 被等者失联或自身 >30 min → 进"失联"（黄/灰随继承色）；其余 blocked → 进"卡住"；working 失联 → "失联"；done 带 handoff → "等你"。

**守护（v2.9）**：`desk.py --status`（回环 GET /api/state，在跑 rc0 否则 rc1）/ `--stop`（只按 `.workbench/desk.pid` 杀，pid 不是 python 进程不杀；端口仍有台子应答但没 pid → rc1 提示不杀）/ `--restart`。`watchdog.py`：每 30s 探活，没应答每 5s 复查，连续 3 次没应答 → `desk.py --restart`（最长约 45s 恢复）；单实例（`watchdog.pid` + 命令行含 watchdog.py）；日志 `watchdog.log`。`watchdog.py --install` 登录自启——计划任务 ONLOGON 要管理员，被拒自动退回启动文件夹快捷方式（仅当前用户）；`--uninstall` 两边都清。**每个工作区一个看门狗**，各管自己的 desk.port；脚本所在工作区与解析出的工作区不一致直接拒（防 A 评审踩过的"管错工作区"）。

**度量只留七个**（hive_monitor `/api/audit`；便携 desk.py 不带度量，只读卡面）。**窗口=当前名册全量**（agents/*.json 全部含 done）+ 笔记块全量，无滚动窗（名册规模小；要滚动另开单）。公式以 `build_audit` 实现为准：

| 度量 | 公式 |
|---|---|
| 及时率 timely_rate | updated_at 距今 ≤600s 的 agent 数 / agent 总数 |
| 失联开口数 stale_open | status∈(working,thinking) 且 age>600s 的个数（固定阈，与台子 eta 公式不同口径） |
| 空心跳率 empty_beat_rate | beats≥3 的 agent 数 / agent 总数（同值更新才加 beats，故 ≥3 即空心跳嫌疑） |
| 裸 done 数 bare_done | status=done 且 summary 空的个数（数字+路径门禁在写入层） |
| evidence 覆盖率 evidence_coverage | "- 依据："非空非"无"的笔记块数 / 笔记块总数（无笔记=null） |
| 孤儿数 orphans | orphan 为真的 agent 个数 |
| 结论可见率 conclusion_visibility | 有 last_note 的 agent 数 / agent 总数 |

**跨工作区审计口径**：各工作区名册独立计算，不合并、不去重（同一人在两工作区=两条 agent）；跨区接续靠 `--carry` 的 `carried_from` 追溯。

## 10. 实施状态（诚实表）

| 条款 | 状态 |
|---|---|
| §5 验证单/施工单门禁（模式识别、依据行、验证单判定）、`step --evidence`、done 需 summary、施工单未走完不能 done | **已落地** wb.py v1.2 |
| §4 working 禁 reason、同值=beat、done 后禁写；§6 note 三段必填且不动心跳 | **未落地**（现状：note 仍 stamp、默认"无"；working 可带 reason）→ 施工单 S3/S4 |
| D1–D3 并发锁 / 原子写；D4 start 保护+token；D5 done 后禁写；D7 同值=beat；D9 eta；D10 done 数字+路径+artifacts exists；D11 父子链；D12 id 校验；§3 blocked-on/question/handoff | **已落地** 瘦身版 wb.py（27/27 门禁实测，见 `plans/2026-12-01-wb-slim.md`） |
| §3 失联公式（eta/skew/blocked 继承）、§9 计数口径与 /api/audit、台子渲染门控 | **已落地** hive_monitor + workbench.html + desk.py（见 `plans/2026-12-02-baize-panel.md`）；wb.cmd 可选未做 |
| §9 七度量公式与窗口（v2.3 定稿） | **已落地** hive_monitor build_audit；**desk.py 无 /api/audit**（原文误记，已纠）；hive_monitor blocked 不继承/不 30 min 黄，与 desk.py 口径差异待统一单 |
| §2 casefold 碰撞拒、start --adopt（v2.3） | **已落地** wb.py（NTFS 大小写不敏感实测拒 2；adopt=resume 别名+aborted=adopt） |
| §2 --carry 跨工作区、§1 events 5MB 轮转、monitor blocked 口径统一（v2.4） | **已落地** wb.py + hive_monitor（临时名册实测继承 dead/自身 warn/新鲜空；carry 0/错 token 3；轮转归档 1 新卷 1 行） |
| §2 rotate/claim、§3 beat 限速+force_count、§6 跨日引用、§7 重试规范、§9 台子工作区定位+降级标注、§1 PROJECT 优先级/init 恢复/半写条款（v2.5） | **已落地** wb.py + desk.py + desk.html（v25_accept 全断言实测；半写读端原已容错，实测确认后补条款） |
| §1 母本为版本真源、工作区为生效真源、母本修订纳入同一评审流程（v2.6） | **已落地** PROTOCOL + 母本 SKILL.md（条款双命中、四工具文件哈希一致；见 `plans/2026-12-02-v26.md`） |
| §9 便携台端口按工作区 + 占用即拒启（v2.7） | **已落地** desk.py（2 份带实测评审 `review/accepted/2026-12-02-desk-port-rA/rB.md`，核对 `review/VERIFY-2026-12-02-desk-port.md`；母本已同步）。已知限制：backlog 打满/非回环地址/后到者劫持探不到，靠 desk.port 避开；`wb.py` init 片段与打印已改无参 `desk.py`（v2.8，见下行） |
| `wb.py` init 片段与打印去硬编码端口，改无参 `desk.py`；母本纳入 GitHub 管理（v2.8） | **已落地** wb.py `cmd_init` 两处字符串 + 母本 SKILL.md 结构节（2 份带实测评审 `review/accepted/2026-12-02-init-port-rA/rB.md`，核对 `review/VERIFY-2026-12-02-init-port.md`；母本 = `git@github.com:Sparkinzy/baize-skill.git` main 分支 clone） |
| §9 台子守护：desk --status/--stop/--restart + watchdog.py 登录自启（v2.9） | **已落地** desk.py + watchdog.py（2 份带实测评审 `review/accepted/2026-12-02-watchdog-rA/rB.md`，核对 `review/VERIFY-2026-12-02-watchdog.md`；init 随工具分发 watchdog.py）。已知限制：非管理员只能走启动文件夹快捷方式；WSL 劫持回环后 watchdog 会反复 restart 失败，靠 desk.port 避开 |
| §8 新增 DeepSeek Harness (dsh) 行（v2.7 补） | **文档行**（用户指令 2026-12-02，无行为变更，未走评审）：dsh 经 `dsh-agent-instructions` 自动读工作区 AGENTS.md（app.asar 内 README 实证），hook 经 `hooks-claude-code` 桥接 |
| §4 收尾义务 + §7 `audit`/`hooks` + §8 Stop 守卫 + stop 事件 force（v3.0） | **已落地** wb.py `cmd_audit`/`cmd_hooks` + `hooks/session_start.py`/`stop_guard.py`（审计依据 `review/2026-12-02-compliance-audit.md`，施工单 `plans/2026-12-03-compliance.md`，2 份带实测评审 `review/accepted/2026-12-03-compliance-rA/rB.md`，核对 `review/VERIFY-2026-12-03-compliance.md`）。已知限制（评审 rA/rB 共 19 条，修 11 条，余为限制）：events 锁超时丢事件会误报直写（A4）；同一单子文件重登记后 ✓ 留在文件会报"单子✓不符"（A7）；协议规定的 cron/hook `--force` 流程必报 force≥2，是提示不是罪证（A8）；直写不动 updated_at 或 <2s 查不出（A9）；手动 `start`（非 hook 登记）的卡无 Stop 守卫，靠 audit（B2）；V6 noplan 改代码、V8 证据真伪靠人抽核；dsh 侧 Stop→deny 的映射未实测（守卫双通道输出）；`audit --fix` 只去明文 token |
| §9 台子默认只听回环 + `--host` 显式对外 + `/file` 路径校验（v3.1） | **已落地** desk.py（`DEFAULT_HOST=127.0.0.1`；`--host` 只认 `127.0.0.1`/`localhost`/`0.0.0.0`，具体网卡直接拒 rc 2——否则 `--status`/watchdog 探 127.0.0.1 探不到会静默降级；`0.0.0.0` 启动告警；`/file` 改 `relative_to`，3.8 可用；`--status` 与 SessionStart 注入地址按平台给（原生 127.0.0.1、WSL 给 WSL IP）；启动行改称"只读工作区"）。回归 `evals/scripts/desk-host.ps1`（6 断言：默认绑定 / 穿越 404 / 兄弟前缀 404 / 合法 200 / `--host 0.0.0.0` 全网卡 / 具体网卡被拒），已登记 `evals/cases/desk-host.yaml`；对 HEAD 旧版复现兄弟前缀 200，证明断言有鉴别力。已知限制：无鉴权与 HTTPS；`/file` 可读整个工作区（项目面板读产物所需），非仅 `.workbench/`；`/file` 会按扩展名回 text/html 且同源、无 CSP 与 Host 校验（DNS rebinding 面），工作区里被塞恶意 HTML 时能反打台子；`/api/state` 仍下发 `token_hash`（HTTP 无写接口，台子不持有明文 token）；token 经模型上下文回传（审计项 W007，属设计取舍未改）；`pythonw`/watchdog 拉起时启动告警不可见 |
| §9 起台子必须主动报网址（v3.1，用户指令 2026-12-03） | **文档 + init 文案**：PROTOCOL §9"启动即报门"、`SKILL.md` 流程 A/C、`README.md` 看实况、`.skill-metadata.yaml` 的 open-desk prompt（中英）、`wb.py cmd_init` 的 AGENTS 段落第 4 条与 init 打印，统一要求"起完台子第一条回复就给出 `http://127.0.0.1:<desk.port>`（换成实际数字，以启动打印为准），不许等用户问端口"。行为变更仅 `desk.py --status` 文案（没在跑时不再打印网址，改印"没在跑（端口 N 未监听）"rc1）；门禁未变（17/17、10/10、2/2）。老项目升级：`wb.py init <目录> --force` 只覆盖工具文件、**不改**已有 AGENTS.md（实测三种情形），该句需手工补；只有 AGENTS.md 不含"白泽"字样时 init 才会追加段落。已知限制：watchdog 自动拉起台子时没有 agent 在场转述，条款不适用——用户可 `desk.py --status` 自查 |
| §9 台子页面带工作区名（v3.1，用户指令 2026-12-03） | **已落地** `/api/state` 增 `workbench.workspace{name,path}`；`desk.html` 页头显示工作区名+绝对路径，浏览器标签为 `白泽台 · <工作区名>`（读不到该字段时标签保持"白泽台"、页头提示"旧版台子没报工作区名"）。两端需同时升级：旧 py + 新 html 只是少个名字，不崩；新 py + 旧 html 多一个字段，无副作用。未做"一台看多工作区并按组展示"（另单） |
| §5 需求单：先分析/提问/总结/确认，再开施工单（v3.2，用户指令 2026-12-03） | **已落地** wb.py `brief_missing()`：施工单须 `- 需求单：` 指向一份首行含"需求单"、有 `## 用户确认` 且该段内 `- 原话：` 非空非占位的文件（空行、`（待填）`/`无`/TODO、照抄模板都判不确认），否则 `start` / `update` / `plan` 三个入口 rc 2；`--nobrief "<理由>"` 显式跳过并记卡（`audit` 列"跳过需求单"）。验证单、`--noplan` 不受限。模板 `plans/模板-需求单.md` 随 init 分发；`cmd_init` 的 AGENTS 第 1 条、`SKILL.md` 流程 B、本文件 §5 已写全流程。门禁电池 note-plan 组补 6 断言（10→16，合计 35）。已知限制：门禁只校验"有没有确认过的需求单"，不判断需求本身是否清晰，也不防"agent 自己编一句原话"；把开发写成 `--noplan "运维"` 或把施工单标题改成"验证单"能绕过（协议已声明类型由首行定，改标只严不松：验证单多要假设+判据+成立结论）；需求单可指向工作区外文件。`--nobrief` 是显式出口，滥用会被 audit 列出 |
| §9 WSL 工作区台子让宿主机能打开（v3.1，用户指令 2026-12-03） | **已落地** desk.py：`IS_WSL`（`/proc/version`，`/.dockerenv` 排除容器）+ `wsl_ip()`（先 `ip -4 -o addr show eth0`，退 UDP 源地址；rocky9 无 `hostname` 命令）+ `windows_reachable()`（绑 WSL IP 探测：绑得上=只绑回环，EADDRINUSE=绑了 0.0.0.0）。WSL 默认绑 `0.0.0.0`，启动行与 `--status` 都报 `http://<WSL-IP>:<port>`；`--host 127.0.0.1` 可强制回环。POSIX 开 `SO_REUSEADDR`（`Desk` 与占用探针），修掉"浏览器访问后 TIME_WAIT 导致 `--restart`/watchdog 60s 内起不来"；Windows 仍关闭以免地址劫持。实测：WSL 绑回环 → Windows `127.0.0.1/localhost/<WSL-IP>` 全失败；绑 0.0.0.0 → Windows 用 `<WSL-IP>:port` 200、`localhost` 失败；TIME_WAIT 下 stop→立起重绑成功、真 LISTEN 仍 rc1。已知限制：`--restart` 不保留上次 `--host`（回落平台默认）；watchdog 拉起按平台默认（WSL 即 0.0.0.0，无告警转述）；WSL IP 重启会变；`desk-host.ps1` 仅 Windows，WSL 靠评审实测。未做：`netsh portproxy` 自动转发（要管理员、重启失效）、WSL `networkingMode` 改动 |
| 用户第一性原理指令（2026-12-01）移除：selfcheck、--from-file、history/round 记账、thinking 兼容、load/replace 长重试 | 已移除；门禁全留。原 S9 的 selfcheck/from-file 部分作废，wb.cmd 仍可选 |
| 被评审证错、不再采用的修法 | O_EXCL 锁文件（崩溃后静默丢事件）、共用 `.json.tmp`、mtime 校验 evidence（touch 绕过）、全小写 id 正则（拒 7/12 真实 id）、`list --client` 作主找回路径 |

（项目级实施记录与真实违规见 PROJECT.md；本表只跟踪随身工具 wb.py 的版本状态。）

**版本锚**：不写死哈希——`python .workbench/wb.py version` 三行（proto/wb_sha8/proto_sha8）与 init 写的 `source.json` 比对即当前锚；母本分发哈希见 `tools/sync_baize.py` 输出。

**改本协议或母本**：先开验证单或施工单，过对抗评审（≥2 份带实测），再改并同步母本；母本 `assets/`、`SKILL.md` 不得成为绕过评审的旁路。被改条款在此表登记。

## 12. 实现义务（v2.1 新增，qwen4-max P1-5 修复）

- **编码**：wb.py 入口 `sys.stdout.reconfigure(errors="replace")`（gbk 控制台不崩）；读 JSON 用 utf-8-sig 兼容 BOM；git subprocess 显式 utf-8。
- **events.jsonl 字段 schema**：t(ms) kind id status task progress next reason summary artifacts parent eta changed；step 加 n/evidence，note 加 title/evidence，stop 加 force（v3.0），audit_fix 加 field。/api/audit 七度量依赖此 schema。
- **版本常量与迁移**：agent JSON 写 `proto=2`；load 幂等迁移（旧明文 token→token_hash、thinking→working）；审计按 proto 区分版本。
- **token 防冒名**：start 发明文 token 仅 stdout；JSON 只存 sha256 哈希；update/note/step/done/plan 须带匹配 `--token`，否则 exit 3；`list --mine <token>` 按哈希找回。
- **跨平台锁**：nt→msvcrt 字节锁，posix→fcntl.flock；语义等同（互斥、随句柄释放）。
