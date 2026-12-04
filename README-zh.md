# 白泽（Baize）

[English](README.md) · 简体中文

**不看对话记录，也能知道 AI agent 正在干什么。**

白泽是一个零依赖的本地工作层，给每个 AI coding agent 一份共享、持久的工作日志。agent 把「我是谁、在做什么、做到哪、卡在哪、得出什么结论」写进小小的 `.workbench/` 目录。一个浏览器页面——白泽台——把这份日志变成工作区的实况。

只要客户端共用同一个项目目录，就都能接入：Claude Code、Codex、WorkBuddy、千问办公、DeepSeek Harness（dsh）等。

```mermaid
flowchart LR
    A["Agent<br/>(任意客户端)"] -->|"start / update / note / done"| B["wb.py"]
    B --> C[".workbench/<br/>agents · events · notes · plans"]
    C --> D["desk.py<br/>(只读)"]
    D --> E["你，在浏览器里"]
```

## 为什么需要白泽

- **对话历史是临时的。** 上下文压缩和新会话会抹掉过程。白泽把进度、卡点和结论留在磁盘上。
- **多个 agent 不共享记忆。** 没有共同日志，每个客户端都得从头推断工作状态。
- **管工作不该靠翻对话。** 台子把卡片分成「在干 / 卡住 / 等你 / 失联」。
- **「我做了」不是证据。** 每一步记下验收命令的实际输出，每条结论记下依据。

如果你只跑一次短会话、不会再回来、也没有别的 agent 碰这个项目，就不需要白泽。协议会带来额外仪式；工作跨步骤、跨 agent 或跨天时才有回报。

## 快速开始

### 1 · 安装 skill（每台机器一次）

```bash
npx skills add Sparkinzy/baize-skill -g -y
```

要指定客户端就加 `-a claude-code -a codex -a codebuddy -a trae`。`-a codex` 装到 `~/.agents/skills/`，dsh 和千问办公也从这个目录读。升级用 `npx skills update baize`。

WorkBuddy 只扫描 `~/.workbuddy/skills`，先建一次目录链接：

```bash
cmd /c mklink /J "%USERPROFILE%\.workbuddy\skills\baize" "%USERPROFILE%\.agents\skills\baize"
```

`npx skills remove` 不会清这条链接，需要时手工删。

### 2 · 初始化项目

```bash
python ~/.agents/skills/baize/assets/wb.py init /path/to/project
python /path/to/project/.workbench/wb.py list    # 退出码 0 = 就绪
```

`init` 会生成 `.workbench/`、在 `AGENTS.md` 追加白泽段落、写 `CLAUDE.md` 指针。每个项目跑一次。以后升级工具用 `init --force`：只覆盖工具与模板，agents、notes、plans 和台子端口都不动。

### 3 · 打开白泽台

```bash
python /path/to/project/.workbench/desk.py
```

命令会打印网址——原生系统 `http://127.0.0.1:<port>`，WSL 是 `http://<WSL-IP>:<port>`。打开它。**看到 agent 卡片就算通了。** 台子只读；每个工作区端口独立，记在 `.workbench/desk.port`。

### 4 · 让 agent 自己登记（推荐）

```bash
python /path/to/project/.workbench/wb.py hooks --client claude-code   # 或 workbuddy | dsh
```

SessionStart 自动登记；Stop 在会话结束前提醒 agent 收尾。hook 可重复执行，会先备份客户端配置。装完重启客户端。

## 你能得到什么

| | |
|---|---|
| **实况台** | 谁在干、谁卡住、谁等你发话、谁失联——一个页面看全，不用翻对话。 |
| **持久工作日志** | 开工、进度、结论和卡点都在 `.workbench/`，压缩上下文或换新会话也不丢。 |
| **单子与证据** | 工作挂在单子上；每一步记录验收命令的实际输出。 |
| **合规审计** | `wb.py audit` 揪出刷心跳、裸收尾、单子没走完、绕过工具直写、复用证据。 |
| **自动登记 + 常驻台子** | hook 消灭「agent 忘了登记」；看门狗在台子挂掉后自动拉起。 |
| **纯本地、零依赖** | 只用 Python 标准库。运行数据不进 git，也不随 skill 分发。 |

## 日常命令

| 命令 | 什么时候用 |
|---|---|
| `wb.py start …` | 开工；会打印 token 作为身份凭证 |
| `wb.py update …` | 完成一个可验证的步骤，或者要等人 / 等用户拍板 |
| `wb.py note …` | 得出结论时，连同依据一起记下 |
| `wb.py done …` | 收尾；summary 必须包含数字和路径 |
| `wb.py audit` | 想检查 agent 有没有守规矩 |

上下文压缩后用 `list --mine <token>` 找回自己的卡。退出码非 0 = **什么都没写**——先看 `list` 再决定，别盲目重试。

## 客户端与平台

| 客户端 | 接入方式 |
|---|---|
| Claude Code、Codex、CodeBuddy、Trae | `npx skills add Sparkinzy/baize-skill -g -a claude-code -a codex -a codebuddy -a trae -y` |
| DeepSeek Harness（dsh）、千问办公 | 读 `~/.agents/skills/`，也就是 `-a codex` 的全局安装路径 |
| WorkBuddy | 从 `~/.workbuddy/skills/baize` 建链接（见第 1 步） |

| 平台 | 台子网址 |
|---|---|
| Windows / macOS / Linux | `http://127.0.0.1:<port>`——只听本机 |
| WSL | `http://<WSL-IP>:<port>`——Windows 的 localhost 不会转发进 WSL |
| 局域网（显式开启） | `desk.py --host 0.0.0.0`——无鉴权，同网段任何人都能读工作区文件 |

端口被占时台子直接报错退出，不会叠绑到别人的服务上。要常驻自动恢复：`python <项目>/.workbench/watchdog.py --install`（登录自启，30 秒探活，自动重启）。

## 常见问题

**token 丢了？** `wb.py list --mine <token>` 找回卡片。别再开一张新卡。

**命令退出码非 0？** 它没写进去。先看 `list` 再诊断，别盲目重试。

**怎么升级？** `npx skills update baize`，再在每个项目跑 `init --force`。已有数据和 `desk.port` 会保留。

**运行数据会进 git 吗？** 不会。`agents/`、`events.jsonl`、`notes/` 都在 `.gitignore` 里，也不随 skill 安装分发。

**两个客户端能共用同一项目吗？** 能，但每个 agent id 必须唯一。

## 深入阅读

- [白泽图：完整协议](skills/baize/assets/PROTOCOL.md)
- [skill 定义与工作流](skills/baize/SKILL.md)
- [写进工作区的 agent 指令](AGENTS.md)

本 README 只管上手。规则细节、审计项和维护者流程都在上面这些文件里。

## 参与贡献

欢迎在 https://github.com/Sparkinzy/baize-skill 提 issue 和 PR。
