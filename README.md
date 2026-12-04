# Baize

[简体中文](README-zh.md) · English

**See what your AI coding agents are doing — without reading their conversations.**

Baize is a zero-dependency local layer that gives every AI coding agent a shared, durable work log. Agents write down who they are, what they are doing, where they stopped, what blocks them, and what they decided into a small `.workbench/` directory. One browser page — the Baize desk — turns that log into a live view of the workspace.

It works with Claude Code, Codex, WorkBuddy, QwenWork, DeepSeek Harness (dsh), and other clients sharing the same project.

```mermaid
flowchart LR
    A["Agent<br/>(any client)"] -->|"start / update / note / done"| B["wb.py"]
    B --> C[".workbench/<br/>agents · events · notes · plans"]
    C --> D["desk.py<br/>(read-only)"]
    D --> E["You, in a browser"]
```

## Why Baize

- **Conversation history is temporary.** Context compaction and new sessions erase what happened. Baize keeps progress, blockers and decisions on disk.
- **Multiple agents do not share memory.** Without a common log, each client re-derives the state of the work from scratch.
- **You should not have to read transcripts to manage work.** The desk groups cards into working / blocked / waiting on you / stale.
- **"I did it" is not evidence.** Every step records the command output that accepted it; conclusions record their source.

Not for you if you run one short session, never return to it, and no other agent touches the project. The protocol adds ceremony; it pays off when work spans steps, agents, or days.

## Quick start

### 1 · Install the skill (once per machine)

```bash
npx skills add Sparkinzy/baize-skill -g -y
```

Add `-a claude-code -a codex -a codebuddy -a trae` to target specific clients. `-a codex` installs to `~/.agents/skills/`, which dsh and QwenWork also read. Upgrade later with `npx skills update baize`.

WorkBuddy only scans `~/.workbuddy/skills`, so link the installed copy once:

```bash
cmd /c mklink /J "%USERPROFILE%\.workbuddy\skills\baize" "%USERPROFILE%\.agents\skills\baize"
```

`npx skills remove` does not remove this junction; delete it manually if needed.

### 2 · Initialize a project

```bash
python ~/.agents/skills/baize/assets/wb.py init /path/to/project
python /path/to/project/.workbench/wb.py list    # exit 0 = ready
```

`init` creates `.workbench/`, appends a section to `AGENTS.md`, and writes a `CLAUDE.md` pointer. Run it once per project. To upgrade the tools later, use `init --force`: it overwrites tools and templates only, leaving agents, notes, plans and the desk port intact.

### 3 · Open the desk

```bash
python /path/to/project/.workbench/desk.py
```

It prints the URL — `http://127.0.0.1:<port>` on a native system, `http://<WSL-IP>:<port>` on WSL. Open it. **You are set when you see the agent cards.** The desk is read-only and each workspace has its own port, stored in `.workbench/desk.port`.

### 4 · Let agents register themselves (recommended)

```bash
python /path/to/project/.workbench/wb.py hooks --client claude-code   # or workbuddy | dsh
```

SessionStart registers the agent automatically; Stop reminds it to close its card before the session ends. Hooks are idempotent and back up the client config first. Restart the client after installing.

## What you get

| | |
|---|---|
| **Live desk** | Who is working, stuck, waiting on you, or stale — one page, no transcript scrolling. |
| **Durable work log** | Start, progress, decisions and blockers live in `.workbench/`; they survive compaction and new sessions. |
| **Plans and evidence** | Work is tied to a plan; each step records its actual acceptance output. |
| **Compliance audit** | `wb.py audit` flags forged heartbeats, bare finishes, unfinished plans, direct writes and reused evidence. |
| **Self-registering agents** | Hooks remove the "agent forgot to log" failure mode; a watchdog can keep the desk alive. |
| **Local and dependency-free** | Python standard library only. Runtime data is gitignored and never shipped with the skill. |

## Daily commands

| Command | Use it when |
|---|---|
| `wb.py start …` | Starting work; it prints a token that proves your identity |
| `wb.py update …` | A verifiable step finished, or you are blocked / waiting on the user |
| `wb.py note …` | A conclusion is reached — record it with its evidence |
| `wb.py done …` | Work is finished; the summary must contain a number and a path |
| `wb.py audit` | You want to check whether agents followed the rules |

`list --mine <token>` finds your card after context compaction. An exit code other than 0 means **nothing was written** — check `list` before retrying.

## Clients and platforms

| Client | Setup |
|---|---|
| Claude Code, Codex, CodeBuddy, Trae | `npx skills add Sparkinzy/baize-skill -g -a claude-code -a codex -a codebuddy -a trae -y` |
| DeepSeek Harness (dsh), QwenWork | Read `~/.agents/skills/`, the same path as the `-a codex` global install |
| WorkBuddy | Junction from `~/.workbuddy/skills/baize` (see step 1) |

| Platform | Desk URL |
|---|---|
| Windows / macOS / Linux | `http://127.0.0.1:<port>` — loopback only, no token needed |
| WSL | `http://<WSL-IP>:<port>/?token=...` — Windows localhost does not forward into WSL |
| LAN, explicitly | `desk.py --host 0.0.0.0` — non-loopback requests require the read-only token in `?token=...` (or `X-Baize-Token`); no token returns HTTP 401 |

The token is a random 32-hex value in `.workbench/desk.token`; delete that file to rotate it. If the port is occupied, the desk refuses to start instead of stacking onto another server. To keep it up automatically: `python <project>/.workbench/watchdog.py --install` (login startup, 30-second probes, auto-restart). After every start, the next reply must include the full URL — never just "started".

## FAQ

**Lost the token?** `wb.py list --mine <token>` finds the card. Do not start a second one.

**A command exited non-zero?** It did not write. Check `list` and diagnose; never retry blindly.

**How do I upgrade?** `npx skills update baize`, then `init --force` in each project. Existing data and `desk.port` are preserved.

**Is runtime data committed?** No. `agents/`, `events.jsonl` and `notes/` are gitignored and are not part of the installed skill.

**Can two clients share one project?** Yes, but each agent id must be unique.

## Go deeper

- [Protocol — the full rules](skills/baize/assets/PROTOCOL.md)
- [Skill definition and workflows](skills/baize/SKILL.md)
- [Instructions injected into a workspace](AGENTS.md)

This README covers getting started. Rules, audit details and maintainer workflows live in those files.

## Contributing

Issues and pull requests are welcome at https://github.com/Sparkinzy/baize-skill.
