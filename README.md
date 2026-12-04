# 白泽（baize）· 工作区 Agent 实况台

> 万物有名，有名则可见。让同一工作区里所有客户端（千问办公 / WorkBuddy / Codex / Claude Code / DeepSeek Harness / 其他）的 agent 把"我是谁、在做什么、做到哪、下一步、卡在什么、结论"写进本地结构化文件，人只看台子，不翻对话。

- wb.py **v2.3**（门禁电池 35 断言 + 真引擎行为评测通过；audit / Stop 守卫 20 项实测；v2.3 新增受保护文件 confirm 快照与 audit 未确认改动检查）
- 白泽图 PROTOCOL **v3.2**
- 纯 stdlib，零依赖

## 是什么

```
<项目>/.workbench/                 init 生成，数据在这
├── wb.py        白泽印：唯一写入工具（start/update/note/step/done/stop/rotate/claim/init/audit/hooks）
├── hooks/       session_start.py 自动登记 · stop_guard.py 收尾守卫（wb.py hooks --client 装进客户端）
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
npx skills update baize                                             # 升级到仓库最新
```

[skills CLI](https://github.com/vercel-labs/skills) 会自动探测本机装了哪些 agent，把 skill 装到各自的 `skills/` 目录（项目级 `./.agents/skills/baize`，`-g` 用户级 `~/.agents/skills/baize`），并写 `skills-lock.json` 锁定 commit。装入的是 `skills/baize/` 这一份文件副本（SKILL.md + assets，不含 evals/tools），不是 git 仓库。

**按客户端**：

| 客户端 | 怎么装 |
|---|---|
| Claude Code / Codex / CodeBuddy / Trae | `npx skills add Sparkinzy/baize-skill -g -a claude-code -a codex -a codebuddy -a trae -y`；Claude Code 也可 `/plugin marketplace add Sparkinzy/baize-skill` |
| DeepSeek Harness (dsh) | 装到 `~/.agents/skills`（上面 `-a codex` 的全局路径）即被 dsh 的 skills 根目录表覆盖 |
| 千问办公 / QwenWork | 同上，它读 `~/.agents/skills` |
| WorkBuddy | skills CLI 不认，它只读 `~/.workbuddy/skills`：`cmd /c mklink /J "%USERPROFILE%\.workbuddy\skills\baize" "%USERPROFILE%\.agents\skills\baize"`（已实测 WorkBuddy 按目录扫描加载，不依赖它的 skill store；`npx skills remove` 不会清这条 junction，会悬空） |

**维护者**（要改仓库并 push）：开发仓库放 `~/www/baize-skill`（`git clone git@github.com:Sparkinzy/baize-skill.git ~/www/baize-skill`，然后 `python skills/baize/assets/wb.py init .` 给仓库自己建 `.workbench/`——baize 的开发/测试心跳写这里，已 gitignore），**不要**clone 到 `~/.agents/skills/baize`——那是 npx 的安装位置，会撞目录。布局仿 agent-browser：`skills/baize/` 是 skill，根放 `tools/`、`evals/`、`.claude-plugin/`；`python tools/sync_baize.py --from-project` 把项目 `.workbench` 的工具同步进 `skills/baize/assets`，不带参数同步 fixture 并核对 sha8。`.gitattributes` 强制 LF——版本锚靠文件 sha256，不要改行尾。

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
python <项目>/.workbench/desk.py --host 0.0.0.0   # 显式对局域网开放（无鉴权，能读工作区内任意文件）；默认只本机
```

只读，写入只有 `desk.port`（缺省时补）与 `desk.pid`（运行中）。**默认监听 `127.0.0.1`，只有显式 `--host` 才对外**——台子没有登录，对外开放等于把工作区内容摊给同网段。**WSL 工作区例外：默认绑 `0.0.0.0`，要用 `http://<WSL-IP>:<port>` 打开（Windows 的 localhost 不会自动转发到 WSL）。** 端口被占直接报错退出，不叠绑。**每个工作区端口不同——换工作区先看它的 desk.port。** 起完台子第一条回复就把可点网址报给用户（原生 `http://127.0.0.1:<端口>`；WSL 用 `http://<WSL-IP>:<端口>`），别让人问端口。

## 守护：一键重启 + 常驻看门狗

```bash
python <项目>/.workbench/desk.py --status      # 在跑 rc 0 / 没在跑 rc 1
python <项目>/.workbench/desk.py --restart     # 按 desk.pid 停旧的（没有不算错）再起
python <项目>/.workbench/watchdog.py --install # 登录自启常驻看门狗：30s 探活，连续 3 次没应答自动 restart（最长约 45s 恢复）
python <项目>/.workbench/watchdog.py --uninstall
```

每个工作区一个看门狗，各管自己的 `desk.port`；单实例（`watchdog.pid` + 命令行核对），日志 `watchdog.log`。`--install` 先建 Windows 计划任务（ONLOGON，要管理员），被拒自动退回启动文件夹快捷方式（仅当前用户，无需管理员）；本次不起进程，下次登录生效。排障：`python <项目>/.workbench/watchdog.py --once --interval 1 --fails 2` 只查一轮。脚本所在工作区与解析出的工作区不一致会直接拒绝——管别的工作区用那个工作区自己的 `watchdog.py`。

## 自动登记 + 收尾守卫（推荐，一条命令）

```bash
python <项目>/.workbench/wb.py hooks --client workbuddy     # 写 ~/.workbuddy/settings.json（先备份），装完彻底退出重开
python <项目>/.workbench/wb.py hooks --client claude-code   # 写项目 .claude/settings.json
python <项目>/.workbench/wb.py hooks --client dsh           # 写 .workbench/hooks/dsh-hooks.json，并打印 cordis.patch.yml 片段（不代写用户 profile）
python <项目>/.workbench/wb.py hooks --client workbuddy --dry-run   # 先看会写什么
```

两个脚本都按会话 cwd 向上找 `.workbench`，非白泽工作区静默；已有同名脚本的 hook 不重复加。**SessionStart**：自动 `start --id <client>-hook-<sid8>`，id/token 注入会话，agent 首步 `update --task` 补任务。**Stop**：本会话的卡仍 working 就阻止会话结束，把"先 done / blocked / waiting"喂回模型——最多 2 次，第 3 次放行并在 `audit` 里列为"守卫放行"（dsh 桥接没有 `stop_hook_active`，故本地计数）。

## 合规审计

```bash
python <项目>/.workbench/wb.py audit        # rc 0 干净 / rc 1 有可疑
python <项目>/.workbench/wb.py audit --fix  # 只修一项：去掉卡 JSON 里的明文 token
```

逐卡列出：明文token、直写嫌疑（updated_at 晚于最后事件）、重开≥3、force≥2、刷心跳、复用证据、孤儿子卡、单子✓不符、守卫放行。只报不拦；noplan 改代码与证据真伪查不出，靠人抽核。

## 修订流程

开发仓库 `skills/baize/assets/` 为版本真源，项目 `.workbench/` 为生效真源。改仓库与改工作区协议走同一流程：需求单（分析 → 提问 → 用户确认）→ 施工单 → ≥2 份带实测对抗评审 → `VERIFY.md` → `accepted/` → `python tools/sync_baize.py --from-project`（在开发仓库运行，默认取兄弟目录 `video-work/.workbench`）→ `git commit && git push` → 使用方 `npx skills update baize`。

## 回归评测（可选，需本机装有 skill-up）

```bash
skill-up run evals/eval.yaml          # 门禁电池：生命周期 / 笔记与单子 / 并发
skill-up run evals/eval-agent.yaml    # 真引擎行为评测
python evals/scripts/gates.py lifecycle   # 不装 skill-up 也能直接跑某一组（lifecycle / note-plan / concurrency）
powershell -NoProfile -File evals/scripts/desk-host.ps1   # 台子绑定与 /file 越权回归（6 断言）
```

只在开发仓库跑（安装副本不含 evals）。judge 脚本被 skill-up 拷到临时目录时找不到 `gates.py`，回退用环境变量 `BAIZE_REPO` 指向仓库（未设则 `~\www\baize-skill`）；仓库不在默认位置就 `set BAIZE_REPO=<仓库路径>`。

## 陷阱

- `assets/wb.py` 只用于 `init`；心跳一律用项目本地 `.workbench/wb.py`，否则数据会写进 skill 目录。baize 自己的开发/测试在 `~/www/baize-skill/.workbench/` 登记，不写别的项目名册。
- 不要把运行数据（agents/events/notes）提交进 skill 仓库（`.gitignore` 已挡）。
- 多客户端共用一个项目目录时 id 必须各自唯一，不借别人的 id。
