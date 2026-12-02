# 白泽（baize）· 工作区 Agent 实况台

> 万物有名，有名则可见。让同一工作区里所有客户端（千问办公 / WorkBuddy / Codex / Claude Code / DeepSeek Harness / 其他）的 agent 把"我是谁、在做什么、做到哪、下一步、卡在什么、结论"写进本地结构化文件，人只看台子，不翻对话。

- 母本 wb.py **v2.1**（门禁电池 29 断言 + 真引擎行为评测通过）
- 白泽图 PROTOCOL **v2.8**
- 纯 stdlib，零依赖

## 是什么

```
<项目>/.workbench/                 init 生成，数据在这
├── wb.py        白泽印：唯一写入工具（start/update/note/step/done/stop/rotate/claim/init）
├── PROTOCOL.md  白泽图：协议全文（状态语义、门禁、工作流、各客户端接入）
├── desk.py      便携只读台（HTTP，stdlib）  desk.html 台子页面  desk.port 本工作区端口
├── plans/       验证单 / 施工单（模板常驻）
├── agents/<id>.json   每个 agent 一份心跳（原子写）
├── events.jsonl       每次状态变化追加一行（字节锁，>5MB 轮转）
├── notes/<日期>/<id>.md   结论笔记
└── review/      对抗评审：BRIEF → 评审（带实测）→ VERIFY → accepted/
```

三条总则：结论落文件不落对话；先验证、后施工、最后测试；心跳可被检验（冒名 / 裸 done / 刷心跳 / 同值更新一律拒或标出）。

## 安装

```bash
npx skills add https://github.com/Sparkinzy/baize-skill            # 仓库只有这一个 skill，直接装
npx skills add https://github.com/Sparkinzy/baize-skill --skill baize -g -y   # 指定 skill、装到用户级（~/.agents/skills/baize 等）、免确认
npx skills add https://github.com/Sparkinzy/baize-skill --list      # 只看有哪些 skill
```

[skills CLI](https://github.com/vercel-labs/skills) 会自动探测本机装了哪些 agent，把 skill 装到各自的 `skills/` 目录（项目级 `./.agents/skills/baize`，`-g` 用户级 `~/.agents/skills/baize`），并写 `skills-lock.json` 锁定 commit。装入的是文件副本，不是 git 仓库。

**维护者**（要改母本并 push）：`git clone git@github.com:Sparkinzy/baize-skill.git ~/.agents/skills/baize`，再 `python ~/.agents/skills/baize/tools/sync_baize.py` 给 `.claude` / `.codex` / `.codebuddy` 建 junction（指向母本，零副本）。同一台机器上别对 baize 再跑 `npx skills add -g`，会和这份 clone 撞目录。`.gitattributes` 强制 LF——版本锚靠文件 sha256，不要改行尾。

## 给项目初始化

```bash
python ~/.agents/skills/baize/assets/wb.py init <项目目录>
```

生成 `.workbench/`，在项目 `AGENTS.md` 追加（或新建）白泽段落，并写 `CLAUDE.md` 指针。已初始化会拒绝；升级工具用 `init --force`（只覆盖工具与模板，不碰 agents/notes/plans/desk.port）。

验证：`python <项目>/.workbench/wb.py list` rc=0。

## 开工（任何客户端）

```bash
WB="python <项目>/.workbench/wb.py"
$WB start --id <client>-<role>-<短名> --task "<动词+对象+验收>" --plan <单子.md>     # 改代码/验证想法
$WB start --id … --task "…" --noplan "<理由>"                                        # 研究/评审/运维
$WB update --id … --token <token> --progress N/N --next "…"
$WB note   --id … --token <token> --title … --conclusion … --evidence …
$WB done   --id … --token <token> --summary "<数字+对象+路径>" --artifacts "<相对路径>"
```

- `start` 打印的 `token=` 是身份凭证，不带匹配 token 的写入一律 exit 3；上下文压缩后 `list --mine <token>` 找回，不要再 start。
- 退出码 ≠0 = 没写（2 内容校验、3 身份/生命周期）；先 `list --mine` 看状态再决定，不盲重试。
- Windows gbk 控制台先 `PYTHONIOENCODING=utf-8`。

## 看实况

```bash
python <项目>/.workbench/desk.py        # 无参：端口按工作区落 .workbench/desk.port（8788–8887），启动打印 URL
```

只读，写入只有 `desk.port`（缺省时补）与 `desk.pid`（运行中）。端口被占直接报错退出，不叠绑。**每个工作区端口不同——换工作区先看它的 desk.port。**

## 守护：一键重启 + 常驻看门狗

```bash
python <项目>/.workbench/desk.py --status      # 在跑 rc 0 / 没在跑 rc 1
python <项目>/.workbench/desk.py --restart     # 按 desk.pid 停旧的（没有不算错）再起
python <项目>/.workbench/watchdog.py --install # 登录自启常驻看门狗：30s 探活，连续 3 次没应答自动 restart（最长约 45s 恢复）
python <项目>/.workbench/watchdog.py --uninstall
```

每个工作区一个看门狗，各管自己的 `desk.port`；单实例（`watchdog.pid` + 命令行核对），日志 `watchdog.log`。`--install` 先建 Windows 计划任务（ONLOGON，要管理员），被拒自动退回启动文件夹快捷方式（仅当前用户，无需管理员）；本次不起进程，下次登录生效。排障：`python <项目>/.workbench/watchdog.py --once --interval 1 --fails 2` 只查一轮。脚本所在工作区与解析出的工作区不一致会直接拒绝——管别的工作区用那个工作区自己的 `watchdog.py`。

## 自动登记（可选）

WorkBuddy（`~/.workbuddy/settings.json` → `hooks.SessionStart`）与 DeepSeek Harness（`hooks-claude-code` 桥接挂 profile `cordis.patch.yml`）都支持 Claude Code 格式的 SessionStart hook，可在会话开始时自动 `wb.py start`。示例脚本与绑定方式记录在各项目 `.workbench/PROJECT.md`，不随本仓库分发。

## 修订流程

母本 `assets/` 为版本真源，项目 `.workbench/` 为生效真源。改母本与改工作区协议走同一流程：施工单 → ≥2 份带实测对抗评审 → `VERIFY.md` → `accepted/` → `python tools/sync_baize.py --from-project`（在项目树内运行）→ `git commit && git push`。

## 回归评测（可选，需本机装有 skill-up）

```bash
skill-up run evals/eval.yaml          # 门禁电池：生命周期 / 笔记与单子 / 并发
skill-up run evals/eval-agent.yaml    # 真引擎行为评测
```

## 陷阱

- 母本 `assets/wb.py` 只用于 `init`；心跳一律用项目本地 `.workbench/wb.py`，否则数据会写进 skill 目录。
- 不要把运行数据（agents/events/notes）提交进 skill 仓库（`.gitignore` 已挡）。
- 多客户端共用一个项目目录时 id 必须各自唯一，不借别人的 id。
