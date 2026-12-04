"""白泽印 · 《白泽图》唯一写入工具（stdlib）。退出码：0 写了；2 内容校验不过；3 身份/生命周期不允许。
路径相对本文件所在目录。用法见 PROTOCOL.md。"""
import argparse, hashlib, json, os, re, secrets, sys, time
if os.name == "nt":
    import msvcrt
else:
    import fcntl
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
AGENTS, EVENTS, NOTES, PLANS = ROOT / "agents", ROOT / "events.jsonl", ROOT / "notes", ROOT / "plans"
PROTECTED_FILE = ROOT / "protected.json"
PROTECTED = ("AGENTS.md", "CLAUDE.md", ".workbench/PROTOCOL.md", ".workbench/wb.py",
             "skills/baize/SKILL.md", "skills/baize/assets/PROTOCOL.md", "skills/baize/assets/wb.py")
SUSPECT_NOPLAN_RE = re.compile(r"运维|返工|修正|提交前|沿用")
STATUSES = ("working", "blocked", "waiting", "done")
FIELDS = ("task", "progress", "next", "reason", "cwd", "title", "summary", "artifacts", "client", "role", "parent", "eta", "blocked_on", "question", "handoff")
START_ONLY = ("client", "role", "parent")
ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_\-/]{0,63}$")
PROGRESS_RE = re.compile(r"^\d+/\d+$|^P\d")
STEP_RE = re.compile(r"^###\s*(\d+(?:\.\d+)*)(?:\s+.*)?$", re.M)
ANY_HEAD_RE = re.compile(r"^###\s*(.*)$", re.M)

def die(msg, code=2): print(msg); sys.exit(code)
def now_iso(): return datetime.now(timezone.utc).astimezone().isoformat(timespec="milliseconds")
def age_of(iso):
    try: return (datetime.now(timezone.utc) - datetime.fromisoformat(iso).astimezone(timezone.utc)).total_seconds()
    except Exception: return None
def rel(p):
    try: return Path(p).resolve().relative_to(ROOT.parent).as_posix()
    except Exception: return str(Path(p).resolve())
def norm_step(v):
    """步号归一：新编号 1 / 1.1；旧卡 S1 读入时也归一，审计不炸历史。"""
    s = str(v); m = re.fullmatch(r"S?(\d+(?:\.\d+)*)", s)
    return m.group(1) if m else s

def step_ids(pl):
    ids = pl.get("ids")
    if isinstance(ids, list) and ids: return [norm_step(x) for x in ids]
    return [str(i) for i in range(1, pl.get("total", 0) + 1)]

def check_id(aid):
    if not ID_RE.match(aid) or "__" in aid or "//" in aid or aid.endswith("/") or ":" in aid:
        die(f"id 非法：{aid!r}（字母数字开头 A-Za-z0-9_-/ ≤64；禁 : __ // 尾/）")
    return aid
def need_token(a, d):
    if hashlib.sha256((getattr(a, "token", None) or "").encode()).hexdigest() != d.get("token_hash"):
        die(f"{a.id}: 须带匹配 --token（防冒名，PROTOCOL §2）", 3)
def load(aid):
    p = AGENTS / f"{aid.replace('/', '__')}.json"
    if not p.exists(): return {"id": aid}, p
    for _ in range(3):  # 读侧瞬时占用（面板轮询/杀软）重试，实测丢事件修复
        try:
            d = json.loads(p.read_text(encoding="utf-8-sig"))
            if "token" in d: d["token_hash"] = hashlib.sha256(d.pop("token").encode()).hexdigest()  # 旧明文幂等迁移
            return d, p
        except (OSError, ValueError): time.sleep(0.02)
    die(f"心跳 {p.name} 暂不可读，稍后重试；勿删", 3)
def atomic_write(path, text):
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp"); tmp.write_text(text, encoding="utf-8")
    for _ in range(10):  # 读者打开时 Windows 拒绝 replace；300ms 预算（实测修复）
        try: os.replace(tmp, path); return
        except PermissionError: time.sleep(0.03)
    die(f"{path.name} 被占用（草稿 {tmp.name}）", 3)
def save(p, d): d["proto"] = 2; atomic_write(p, json.dumps(d, ensure_ascii=False, indent=2))
def lock(path):
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_RDWR | os.O_CREAT | getattr(os, "O_BINARY", 0))
    if os.name != "nt":
        fcntl.flock(fd, fcntl.LOCK_EX); return fd
    t0 = time.time()
    while True:
        try: msvcrt.locking(fd, msvcrt.LK_NBLCK, 1); return fd
        except OSError:
            if time.time() - t0 > 10: os.close(fd); raise
            time.sleep(0.005)
def event(d, kind, **extra):
    row = {"t": now_iso(), "kind": kind, **{k: d.get(k) for k in ("id", "status", "task", "progress", "next", "reason", "summary", "artifacts", "parent", "eta")}, **extra}
    if EVENTS.exists() and EVENTS.stat().st_size > 5 * 1024 * 1024:  # 轮转：整卷改名归档，不截断（v2.4）
        EVENTS.rename(EVENTS.with_name(f"events-{datetime.now().strftime('%Y%m%d-%H%M%S')}.jsonl"))
    fd = lock(EVENTS)  # 无锁追加会静默丢行
    try:
        with os.fdopen(fd, "a", encoding="utf-8") as f: f.write(json.dumps(row, ensure_ascii=False) + "\n")
    except OSError: os.close(fd); raise
def stamp(d):
    d["updated_at"] = now_iso(); d.setdefault("started_at", d["updated_at"]); d.setdefault("cwd", os.getcwd())
def validate(sup, status, cur=None):
    cur = cur or {}
    if "eta" in sup:
        try: n = int(sup["eta"])
        except (ValueError, TypeError): die(f"--eta 须整数 1–240，收到 {sup['eta']!r}")
        if not 1 <= n <= 240: die(f"--eta 夹 1–240，收到 {n}")
        sup["eta"] = n
    if sup.get("progress") and not PROGRESS_RE.match(sup["progress"]): die(f"--progress 只收 N/N 或 P<n>，收到 {sup['progress']!r}")
    if status == "working" and sup.get("reason"): die("working 禁 --reason；等别人 blocked+--blocked-on，等人 waiting+--question")
    if status == "blocked" and not ((sup.get("reason") or cur.get("reason")) and (sup.get("blocked_on") or cur.get("blocked_on"))): die("blocked 必须 --reason + --blocked-on")
    if status == "waiting" and not ((sup.get("reason") or cur.get("reason")) and (sup.get("question") or cur.get("question"))): die("waiting 必须 --reason + --question")

# ---------- 单子 ----------
def parse_plan(path):
    txt = Path(path).read_text(encoding="utf-8-sig")
    mode = "spike" if "验证单" in txt.split("\n", 1)[0] else "build"
    all_heads = list(ANY_HEAD_RE.finditer(txt))
    bad_heads = [m.group(1).strip() for m in all_heads if not STEP_RE.match(m.group(0))]
    if bad_heads: die("步骤标题必须是数字编号（1 / 1.1 / 1.1.1 / 2.1），不用 S1 等字符前缀：" + ", ".join(bad_heads[:3]))
    heads = [STEP_RE.match(m.group(0)) for m in all_heads if STEP_RE.match(m.group(0))]
    raw_heads = [m for m in all_heads if STEP_RE.match(m.group(0))]
    steps = [(m.group(1), txt[raw_heads[i].start(): raw_heads[i + 1].start() if i + 1 < len(raw_heads) else len(txt)]) for i, m in enumerate(heads)]
    need = ("判据", "验收") if mode == "spike" else ("验收",)
    return mode, steps, [n for n, b in steps if not any(k in b for k in need)]
def brief_missing(txt, root):
    """施工单必须挂一份用户已确认的需求单（PROTOCOL §5）。返回空串=合规，否则返回原因"""
    m = re.findall(r"^-[ \t]*需求单[：:][ \t]*(\S.*)$", txt, re.M)
    if not m: return "施工单缺 `- 需求单：<相对路径>`"
    p = Path(m[-1].strip())
    if not p.is_absolute():
        cands = [root / p, root / ".workbench" / p]   # 写 plans/x.md 或 .workbench/plans/x.md 都认
        p = next((c for c in cands if c.is_file()), cands[0])
    if not p.is_file(): return f"需求单不存在或不是文件：{p}"
    try:
        bt = p.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as e:
        return f"需求单读不了：{p}（{e}）"
    if "需求单" not in bt.split("\n", 1)[0]: return f"{p} 首行不是需求单（要含 需求单）"
    if "## 用户确认" not in bt: return f"{p} 缺 `## 用户确认` 段"
    # 只取该段内、同一行内的原话；空行/换行不能顶替，下一个 `## ` 标题之后不算（评审 A：段外原话曾被取用）
    seg = bt.split("## 用户确认", 1)[1]
    end = re.search(r"^##[ \t]", seg, re.M)
    if end: seg = seg[:end.start()]
    for ln in seg.splitlines():
        if re.match(r"^-[ \t]*原话[：:]", ln):
            say = re.sub(r"^-[ \t]*原话[：:][ \t]*", "", ln).strip()
            if say and say.lower() not in ("无", "无。", "待填", "（待填）", "(待填)", "-", "—", "todo", "tbd") \
                    and not say.startswith("<") and "用户确认时的原话" not in say:
                return ""
            return f"{p} 的 `## 用户确认` 里 `- 原话：` 还是空的/占位符"
    return f"{p} 的 `## 用户确认` 段里没有 `- 原话：`"


def register_plan(d, path, nobrief=""):
    p = Path(path)
    if not p.exists(): die(f"单子不存在：{p}")
    mode, steps, missing = parse_plan(p)
    if not steps: die("单子没有数字编号步骤（要写 `### 1`，不是 `### S1`）")
    if missing: die(f"{', '.join(missing)} 缺" + ("判据/验收" if mode == "spike" else "验收命令"))
    txt = p.read_text(encoding="utf-8-sig")
    if mode == "spike" and "假设" not in txt.split("## ", 1)[0]: die("验证单开头必须 `- 假设：…`")
    if mode == "build":
        deps = re.findall(r"^-依据：(.+)$", txt, re.M) or re.findall(r"依据[：:]\s*(.+)", txt)
        if not deps or all(x.strip() in ("", "无", "-", "—") for x in deps): die("施工单必须 `- 依据：…`")
        why = "" if nobrief else brief_missing(txt, ROOT.parent)
        if why: die(why + "。先写需求单、列出疑问问用户、总结并经用户确认，再开施工单；接续历史单用 --nobrief \"<理由>\"（会记进卡）", 2)
        if nobrief: d["nobrief"] = nobrief
    d["plan"] = {"path": rel(p), "mode": mode, "total": len(steps), "ids": [norm_step(n) for n, _ in steps], "done": []}
    d["progress"] = f"步骤 0/{len(steps)}"
    print("提醒：第一性原理——代码极简、命名通俗、禁生僻词；只砍无实测证据的防御代码，门禁之魂一条不减（CHARTER §11）")
def record_step(d, n, evidence):
    pl = d.get("plan")
    if not pl: die("没有登记单子")
    ids = step_ids(pl); sid = norm_step(n)
    if sid not in ids: die(f"{sid} 不在步骤编号：{', '.join(ids)}")
    done = [norm_step(x) for x in pl["done"]]
    if sid in done: die(f"{sid} 已记录")
    if not evidence or len(evidence.strip()) < 4: die(f"{sid} 必须 --evidence（实际输出）")
    ev_hash = hashlib.sha256(evidence.strip().encode()).hexdigest()
    if ev_hash in pl.get("ev_hashes", []): d["touch_suspect"] = True  # 复用证据标疑，不拒写
    pl.setdefault("ev_hashes", []).append(ev_hash)
    pl["done"].append(sid)
    f = ROOT.parent / pl["path"]; lk = lock(f.with_name(f.name + ".lock"))
    try:
        txt = f.read_text(encoding="utf-8-sig")
        line = f"- {datetime.now().strftime('%H:%M')} {sid} ✓ {evidence.strip()}\n"; head = "## 执行记录"
        if head in txt:
            i = txt.index(head) + len(head); txt = txt[:i] + "\n" + line + txt[i:].lstrip("\n")
        else: txt = txt.rstrip("\n") + f"\n\n{head}（白泽印追加，执行者不手改）\n{line}"
        atomic_write(f, txt)
    finally: os.close(lk)
    d["progress"] = f"步骤 {len(pl['done'])}/{pl['total']}"
    nxt = ids[ids.index(sid) + 1] if ids.index(sid) + 1 < len(ids) else ""
    d["next"] = f"执行 {nxt}" if nxt else "总验收 → done"

# ---------- 子命令 ----------
def cmd_init(a):
    tgt = Path(a.target).resolve(); wbdir = tgt / ".workbench"
    if (wbdir / "wb.py").exists() and not a.force: die(f"已初始化：{wbdir}（覆盖加 --force）")
    for sd in ("agents", "notes", "plans"): (wbdir / sd).mkdir(parents=True, exist_ok=True)
    for name in ("wb.py", "PROTOCOL.md", "desk.py", "desk.html", "watchdog.py"):
        if (ROOT / name).exists(): (wbdir / name).write_bytes((ROOT / name).read_bytes())
    for tpl in (ROOT / "plans").glob("模板-*.md"): (wbdir / "plans" / tpl.name).write_bytes(tpl.read_bytes())
    if (ROOT / "hooks").is_dir():
        (wbdir / "hooks").mkdir(exist_ok=True)
        for h in (ROOT / "hooks").glob("*.py"): (wbdir / "hooks" / h.name).write_bytes(h.read_bytes())
    snippet = ("## 白泽 · 工作区 Agent 协议（所有客户端必须遵守）\n\n"
               "凡在本目录工作的 agent，开工先读 `.workbench/PROTOCOL.md`，并：\n"
               "1. 开工先对齐需求：写 `plans/<日期>-<短名>.md` 需求单（目标/约束/未知与结论），有疑问一次列 ≤5 条问用户（能自己查的不问），用人话总结并等用户明确确认（\"确认/可以/开始\"）；确认后才能开施工单——`wb.py` 会拒没有需求单的施工单，接续历史单用 `--nobrief \"<理由>\"`。然后登记：`python .workbench/wb.py start --id <client>-<role>-<短名> --task \"<动词+对象+验收>\" --plan <施工单.md>`；非开发任务 `--noplan \"<理由>\"`。记下 token=，压缩后 `list --mine <token>` 找回，不要再 start。\n"
               "2. 每步 `update --progress \"N/N\"`；等别人 `--status blocked --reason … --blocked-on <id>`；等人 `--status waiting --reason … --question …`。\n"
               "3. 结论立即 `note --title … --conclusion … --evidence …`；收尾 `done --summary \"<数字+对象+路径>\" --artifacts \"<相对路径>\"`。\n"
                "4. 实况：`python .workbench/desk.py`（无参，端口落 .workbench/desk.port，首启自动分配）。**起完台子第一条回复就把完整网址给用户**（`http://127.0.0.1:<desk.port>`；WSL 工作区报 `http://<WSL-IP>:<desk.port>`，Windows 用这个），不要只说“已启动”，更不要等用户问端口。心跳命令退出码 ≠0 = 没写。\n")
    ag = tgt / "AGENTS.md"
    if ag.exists():
        txt = ag.read_text(encoding="utf-8-sig")
        if "白泽" not in txt: ag.write_text(txt.rstrip() + "\n\n" + snippet, encoding="utf-8")
    else: ag.write_text(snippet, encoding="utf-8")
    if not (tgt / "CLAUDE.md").exists(): (tgt / "CLAUDE.md").write_text("先读 AGENTS.md，再读 .workbench/PROTOCOL.md，按协议登记心跳。\n", encoding="utf-8")
    (wbdir / "source.json").write_text(json.dumps({"master": str(ROOT), "wb_sha8": hashlib.sha256((ROOT / "wb.py").read_bytes()).hexdigest()[:8],
        "proto_sha8": hashlib.sha256((ROOT / "PROTOCOL.md").read_bytes()).hexdigest()[:8] if (ROOT / "PROTOCOL.md").exists() else "", "at": now_iso()}, ensure_ascii=False), encoding="utf-8")
    print(f"ok init {tgt}\n台子：python {wbdir / 'desk.py'}（无参，端口落 desk.port）——起来后把完整网址报给用户（原生 http://127.0.0.1:<端口>；WSL 用 http://<WSL-IP>:<端口>）\n自动登记+收尾守卫：python {wbdir / 'wb.py'} hooks --client workbuddy|dsh|claude-code")
def cmd_list(a):
    rows = []
    for p in sorted(AGENTS.glob("*.json")):
        try: rows.append(json.loads(p.read_text(encoding="utf-8-sig")))
        except Exception: pass
    if getattr(a, "mine", None):
        rows = [d for d in rows if d.get("token_hash") == hashlib.sha256(a.mine.encode()).hexdigest()]
        if not rows: die(f"没有 token={a.mine}；认不出就 start 新 id 写\"（接续 <旧 id>）\"", 3)
    for d in sorted(rows, key=lambda x: x.get("updated_at", ""), reverse=True):
        pl = d.get("plan"); plan_s = f"  施工单 {len(pl['done'])}/{pl['total']}" if pl else ""
        star = "★ " if getattr(a, "mine", None) else "  "
        print(f"{star}{d.get('id', '?'):32} {d.get('status', '?'):9} {d.get('updated_at', '')[11:16]}  {d.get('progress', '')}{plan_s}  {d.get('task', '')}")
def cmd_note(a):
    if not (a.title or "").strip(): die("note 必须 --title")
    if (a.conclusion or "").strip() in ("", "无") or len(a.conclusion.strip()) < 8: die("note 必须 --conclusion（≥8 字，'无'不算）")
    if (a.evidence or "").strip() in ("", "无"): die("note 必须 --evidence")
    d, p = load(a.id)
    if not p.exists(): die(f"{a.id} 还没 start", 3)
    need_token(a, d)
    lk = lock(p.with_name(p.stem + ".lock"))
    try:
        d, p = load(a.id)
        num = 1 + sum(len(re.findall(r"^## \d{3} · ", f.read_text(encoding="utf-8"), re.M)) for f in NOTES.glob(f"*/{a.id.replace('/', '__')}.md"))
        day = NOTES / datetime.now().strftime("%Y-%m-%d"); day.mkdir(parents=True, exist_ok=True)
        f = day / f"{a.id.replace('/', '__')}.md"
        block = f"## {num:03d} · {datetime.now().strftime('%H:%M')} {a.title.strip()}\n- 结论：{a.conclusion.strip()}\n- 依据：{a.evidence.strip()}\n"
        for k, lab in (("decision", "决策"), ("todo", "待办")):
            v = (getattr(a, k) or "").strip()
            if v and v != "无": block += f"- {lab}：{v}\n"
        old = f.read_text(encoding="utf-8") if f.exists() else f"# {a.id} · 结论笔记（最新在前，引用 {a.id}#NNN）\n\n"
        head, _, rest = old.partition("\n\n")
        atomic_write(f, head + "\n\n" + block + "\n" + rest)
        d["last_note"] = f"{a.title.strip()}：{a.conclusion.strip()}"[:160]; d["note_file"] = str(f); d["last_note_at"] = now_iso(); d["notes"] = num
        save(p, d); event({**d, "status": "note"}, "note", title=a.title.strip(), evidence=a.evidence.strip())  # 不 stamp
        print(f"ok note {a.id}@{f.parent.name}#{num:03d} {f}")
    finally: os.close(lk)
def children_of(aid):
    out = []
    for p in AGENTS.glob(f"{aid.replace('/', '__')}__*.json"):
        try:
            c = json.loads(p.read_text(encoding="utf-8-sig"))
            if c.get("id", "").startswith(aid + "/"): out.append((c, p))
        except Exception: pass
    return out
def ts(s):
    try: return datetime.fromisoformat(s).astimezone(timezone.utc)
    except Exception: return None
def num(v):  # 计数类字段只认 int（评审 A1/B1：null/字符串/列表不得让比对崩）
    return v if isinstance(v, int) and not isinstance(v, bool) else 0

def audit_hints(d, confirms):
    """审计提示：不判违规，只把历史可疑模式摆到台面。"""
    out = []
    reason = str(d.get("noplan") or "")
    if reason and SUSPECT_NOPLAN_RE.search(reason) and confirms:
        out.append(("noplan确认", f"noplan 理由含敏感词却 confirm 受保护文件 {len(confirms)} 次：{reason[:40]}"))
    if any(isinstance(c, dict) and c.get("was_dirty") for c in confirms):
        out.append(("先改后confirm", "confirm 事件标记快照 sha 与当前不同（先改后登记），需核对原话时点"))
    return out

def protected_snapshot():
    if PROTECTED_FILE.exists():
        try:
            d = json.loads(PROTECTED_FILE.read_text(encoding="utf-8-sig"))
            if isinstance(d, dict): return d
        except (OSError, ValueError): pass
    return {}

def file_sha(p):
    try: return hashlib.sha256(Path(p).read_bytes()).hexdigest()[:16]
    except OSError: return ""

def check_review_ready(d):  # 改受保护文件须有本施工单主题对应的评审齐备（PROTOCOL §11）
    miss = []
    pl = d.get("plan")
    if not isinstance(pl, dict) or not pl.get("path"):
        die(f"{d['id']} 改受保护文件须先有施工单+评审；缺：施工单", 3)
    f = ROOT.parent / pl["path"]
    if not f.is_file(): die(f"{d['id']} 施工单文件不存在：{pl['path']}", 3)
    txt = f.read_text(encoding="utf-8-sig")
    if not any("评审" in m.group(1) for m in ANY_HEAD_RE.finditer(txt)):
        miss.append("施工单评审步骤")
    stem = re.sub(r"^\d{4}-\d{2}-\d{2}-", "", f.stem)
    theme = re.sub(r"-(build|spike|work)$", "", stem)
    day = (re.match(r"(\d{4}-\d{2}-\d{2})-", f.name).group(1)
           if re.match(r"(\d{4}-\d{2}-\d{2})-", f.name) else now_iso()[:10])
    rv = ROOT / "review"; acc = rv / "accepted"
    verify = rv / f"VERIFY-{day}-{theme}.md"
    rA = acc / f"{day}-{theme}-rA.md"; rB = acc / f"{day}-{theme}-rB.md"
    if not verify.is_file(): miss.append(verify.name)
    if not rA.is_file(): miss.append(rA.name)
    if not rB.is_file(): miss.append(rB.name)
    for p in (verify, rA, rB):  # 防空壳：三份都要有实测命令与退出码
        if p.is_file():
            body = p.read_text(encoding="utf-8-sig")
            if "实测" not in body or "rc=" not in body: miss.append(f"{p.name} 缺实测")
    if miss: die(f"{d['id']} 改受保护文件须先有施工单+评审；缺：{', '.join(miss)}", 3)

def cmd_confirm(a):  # 登记"用户许可改某受保护文件"：写快照+事件；只记许可，不拦写入
    d, p = load(a.id)
    if not p.exists(): die(f"{a.id} 还没 start", 3)
    need_token(a, d)
    if d.get("status") == "done": die(f"{a.id} 已 done；新一轮用 start", 3)
    if d.get("noplan") and not d.get("plan"): die(f"{a.id} 是 noplan 卡；改受保护文件要开施工单", 3)
    rel = (a.file or "").replace("\\", "/")
    if rel not in PROTECTED: die(f"{rel} 不在受保护清单：{', '.join(PROTECTED)}")
    check_review_ready(d)
    target = ROOT.parent / rel
    if not target.exists(): die(f"受保护文件不存在：{rel}")
    if not (a.original or "").strip(): die("confirm 须 --original \"<用户许可原话>\"")
    if a.dry_run:
        print(f"dry-run ok {rel} 当前 sha={file_sha(target)} 原话={a.original.strip()}")
        return
    snap = protected_snapshot()
    old = snap.get(rel); was_dirty = isinstance(old, dict) and old.get("sha", "") != file_sha(target)
    snap[rel] = {"sha": file_sha(target), "original": a.original.strip(), "by": d["id"], "at": now_iso()}
    atomic_write(PROTECTED_FILE, json.dumps(snap, ensure_ascii=False, indent=2))
    event(d, "confirm", file=rel, original=a.original.strip(), was_dirty=was_dirty)
    print(f"ok confirm {d['id']} {rel} sha={snap[rel]['sha']}")

def audit_protected():  # 受保护文件改了但没 confirm → 报；只报不拦
    snap = protected_snapshot()
    out = []
    for rel in PROTECTED:
        f = ROOT.parent / rel
        if not f.exists(): continue
        now = file_sha(f); rec = snap.get(rel)
        if not isinstance(rec, dict) or not rec.get("sha"):
            out.append((rel, "未登记许可", "无 confirm 快照，改过也无法证明问过用户"))
        elif rec["sha"] != now:
            out.append((rel, "未确认改动", f"快照 {rec['sha']} → 当前 {now}；原话={str(rec.get('original',''))[:40]}"))
    return out

def cmd_audit(a):  # 合规审计：只报不拦（V3–V9 见 review/2026-12-02-compliance-audit.md）
    evs, first_ev, confirms = {}, None, {}
    if EVENTS.exists():
        for ln in EVENTS.read_text(encoding="utf-8-sig", errors="replace").split("\n"):  # 不用 splitlines：U+2028 会拆坏行（评审 A5）
            try: r = json.loads(ln)
            except ValueError: continue
            if not isinstance(r, dict) or not isinstance(r.get("t"), str): continue
            if isinstance(r.get("id"), str):
                evs[r["id"]] = r["t"]
                if r.get("kind") == "confirm": confirms.setdefault(r["id"], []).append(r)
            first_ev = min(first_ev or r["t"], r["t"])
    found = 0
    for p in sorted(AGENTS.glob("*.json")):
        try: d = json.loads(p.read_text(encoding="utf-8-sig"))
        except ValueError: print(f"{p.stem:34} 坏文件    JSON 解析失败"); found += 1; continue
        if not isinstance(d, dict): print(f"{p.stem:34} 坏文件    顶层不是对象"); found += 1; continue
        aid = str(d.get("id", p.stem)); issues = []
        try:
            if "token" in d and isinstance(d.get("id"), str):
                if a.fix:  # 原样重写本文件：不走 load()（它会用明文覆盖 token_hash，评审 A3）、不按 id 找文件（评审 A2）
                    lk = lock(p.with_name(p.stem + ".lock"))
                    try:
                        tok = d.pop("token")
                        if not d.get("token_hash") and isinstance(tok, str): d["token_hash"] = hashlib.sha256(tok.encode()).hexdigest()  # 旧卡迁移
                        save(p, d); event(d, "audit_fix", field="token")
                    finally: os.close(lk)
                    print(f"{aid:34} 已修      去掉明文 token")
                else: issues.append(("明文token", "卡 JSON 含 token 字段（§12）"))
            upd = ts(d.get("updated_at", ""))
            if upd and first_ev and evs.get(aid):
                gap = (upd - ts(evs[aid])).total_seconds()
                if gap >= 2: issues.append(("直写嫌疑", f"updated_at 比最后事件晚 {gap:.0f}s（绕过 wb.py？）"))
            elif upd and first_ev and aid not in evs and upd > ts(first_ev): issues.append(("直写嫌疑", "本卷 events 无此卡任何事件"))
            if isinstance(d.get("history"), list) and len(d["history"]) >= 3: issues.append(("重开≥3", f"history={len(d['history'])}"))
            if num(d.get("force_count")) >= 2: issues.append(("force≥2", f"force_count={d['force_count']}"))
            if d.get("nobrief"): issues.append(("跳过需求单", f"nobrief={d['nobrief']}"))
            if num(d.get("beats")) >= 3: issues.append(("刷心跳", f"beats={d['beats']}"))
            if d.get("touch_suspect"): issues.append(("复用证据", "step evidence 哈希重复"))
            par = d.get("parent")
            if d.get("status") != "done" and isinstance(par, str):  # 看 parent 字段，不看 id 前缀（评审 A6：claim/resume 后前缀≠父）
                try: pd = json.loads((AGENTS / f"{par.replace('/', '__')}.json").read_text(encoding="utf-8-sig"))
                except (OSError, ValueError): pd = {}
                if isinstance(pd, dict) and pd.get("status") == "done": issues.append(("孤儿子卡", f"父 {par} 已 done，子仍 {d.get('status')}"))
            pl = d.get("plan")
            if isinstance(pl, dict) and isinstance(pl.get("path"), str) and isinstance(pl.get("done"), list) and (ROOT.parent / pl["path"]).exists():
                marks = {norm_step(n) for n in re.findall(r"^- \d{2}:\d{2} S?(\d+(?:\.\d+)*) ✓", (ROOT.parent / pl["path"]).read_text(encoding="utf-8-sig"), re.M)}
                done = {norm_step(x) for x in pl["done"]}
                if marks != done: issues.append(("单子✓不符", f"文件 ✓{sorted(marks)} vs 记录 {sorted(done)}"))
        except Exception as e: issues.append(("坏数据", f"字段类型异常，跳过剩余检查（{type(e).__name__}）"))
        for code, detail in issues: print(f"{aid:34} {code:8} {detail}"); found += 1
        for code, detail in audit_hints(d, confirms.get(aid, [])):
            print(f"{aid:34} 提示·{code} {detail}")
    for f in sorted((ROOT / "stopguard").glob("*.json")) if (ROOT / "stopguard").is_dir() else []:
        try:
            if json.loads(f.read_text(encoding="utf-8-sig")).get("gave_up"): print(f"{f.stem:34} 守卫放行  Stop 守卫放行后会话已结束，卡可能仍未收尾"); found += 1
        except (OSError, ValueError, AttributeError): pass
    for rel, code, detail in audit_protected():
        print(f"{rel:34} {code:8} {detail}"); found += 1
    print(f"audit {ROOT.parent.name}：{found} 条可疑" if found else f"audit {ROOT.parent.name}：干净"); sys.exit(1 if found else 0)
def cmd_hooks(a):  # 装客户端 hook：SessionStart 自动登记 + Stop 收尾守卫（幂等，先备份）
    hooks = ROOT / "hooks"
    if not (hooks / "stop_guard.py").exists(): die(f"缺 {hooks}/stop_guard.py（母本升级后 wb.py init --force 分发）")
    py = getattr(sys, "_base_executable", None) or sys.executable  # venv 里装也指向基础解释器（评审 B8）
    py = py.replace("\\", "/")
    mk = lambda name: f'"{py}" "{(hooks / name).as_posix()}" {a.client}'
    start, stop = mk("session_start.py"), mk("stop_guard.py")
    def group(cmd): return {"matcher": "", "hooks": [{"type": "command", "command": cmd, "timeout": 20}]}
    def read_cfg(f):
        if not f.exists(): return {}
        try: cfg = json.loads(f.read_text(encoding="utf-8-sig"))
        except ValueError: die(f"{f} 不是合法 JSON，不代写；手动把下面两段加进去或先修好它（--dry-run 看内容）")
        if not isinstance(cfg, dict) or not isinstance(cfg.get("hooks", {}), dict) or any(not isinstance(v, list) for v in cfg.get("hooks", {}).values()) or any(not isinstance(h, dict) for g in cfg.get("hooks", {}).values() for h in g):
            die(f"{f} 的 hooks 结构不是 Claude Code 格式（对象→事件→列表），不代写；先用 --dry-run 看要加的命令再手动合并")
        return cfg
    def patch(cfg):  # 已有同名脚本的 hook 不重复加（脚本按 cwd 自判工作区，别的工作区装的也能用）
        for ev, cmd in (("SessionStart", start), ("Stop", stop)):
            lst = cfg.setdefault("hooks", {}).setdefault(ev, [])
            if not any(cmd.rsplit("/", 1)[-1].split('"')[0] in h.get("command", "") for g in lst for h in g.get("hooks", [])): lst.append(group(cmd))
        return cfg
    def backup(f):
        bak = f.with_name(f.name + ".bak-" + datetime.now().strftime("%Y%m%d-%H%M%S")); bak.write_bytes(f.read_bytes()); print(f"备份 {bak}")
    if a.client == "dsh":  # 进程级只认一个 configPath；用户层 cordis.patch.yml 不代写，只给片段
        out = hooks / "dsh-hooks.json"; cfg = read_cfg(out); new = patch(json.loads(json.dumps(cfg)))
        if new == cfg: print(f"已是最新：{out}"); return
        if a.dry_run: print(f"将写 {out}（SessionStart + Stop）" + ("（先备份 .bak-<ts>）" if out.exists() else "")); return
        if out.exists(): backup(out)
        out.write_text(json.dumps(new, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"ok hooks dsh → {out}\n挂进 ~/.dsh/profiles/web/cordis.patch.yml 的 insert 列表（脚本按 cwd 找工作区，任一项目的这份都服务全部项目）：\n"
              f"    - id: baize-hooks\n      name: '@deepseek-ai/dsh-hooks-claude-code'\n      config:\n        configPath: {out.as_posix()}"); return
    tgt = Path.home() / ".workbuddy" / "settings.json" if a.client == "workbuddy" else ROOT.parent / ".claude" / "settings.json"
    cfg = read_cfg(tgt); new = patch(json.loads(json.dumps(cfg)))
    if new == cfg: print(f"已是最新：{tgt}"); return
    if a.dry_run: print(f"将写 {tgt}" + ("（先备份 .bak-<ts>）" if tgt.exists() else "") + f"\n+ hooks.SessionStart {start}\n+ hooks.Stop {stop}"); return
    if tgt.exists(): backup(tgt)
    tgt.parent.mkdir(parents=True, exist_ok=True); atomic_write(tgt, json.dumps(new, ensure_ascii=False, indent=2))
    print(f"ok hooks {a.client} → {tgt}（配置启动时快照：彻底退出客户端再开）")
def cmd_main(a):
    p0 = AGENTS / f"{a.id.replace('/', '__')}.json"
    lk = lock(p0.with_name(p0.stem + ".lock"))  # 同 id 写串行化（并发实测丢事件修复）
    try:
        return _cmd_main(a)
    finally:
        os.close(lk)


def _cmd_main(a):
    d, p = load(a.id); exists = p.exists()
    sup = {k: getattr(a, k, None) for k in FIELDS if getattr(a, k, None) not in (None, "")}
    if a.cmd == "start":
        check_id(a.id)
        stem = a.id.replace("/", "__")
        if any(q.stem != stem and q.stem.casefold() == stem.casefold() for q in AGENTS.glob("*.json")):
            die(f"{a.id} 与在册 id 仅大小写不同：NTFS 不区分大小写，会写进同一文件", 2)
        if not a.plan and not a.noplan: die("先开单：--plan <单子.md>；非开发 --noplan \"<理由>\"")
        if exists and d.get("status") != "done" and not a.force and (age_of(d.get("updated_at", "")) or 1e9) < 1800:
            die(f"{a.id} 30 分钟内活跃。接续 update；换任务先 done；新一轮 --force", 3)
        if a.force: d["force_count"] = d.get("force_count", 0) + 1
        if not (sup.get("task") or "").strip(): die("start 必须 --task")
        if a.adopt: a.resume = a.adopt
        if a.carry:  # 跨工作区接续：读外部旧卡，须旧卡 token（v2.4）
            od = json.loads(Path(a.carry).read_text(encoding="utf-8-sig"))
            need_token(a, od)
            d.setdefault("history", []).insert(0, {k: od.get(k) for k in ("task", "summary", "started_at", "ended_at") if od.get(k)})
            d["carried_from"] = {"id": od.get("id"), "cwd": od.get("cwd"), "at": now_iso()}
        if a.resume:
            od, op = load(a.resume)
            if not op.exists(): die(f"resume 目标 {a.resume} 不存在", 3)
            need_token(a, od)
            od["status"] = "done"; od["summary"] = f"被 {a.id} 接续"; od["aborted"] = "adopt" if a.adopt else "resume"; od["ended_at"] = now_iso()
            save(op, od); event(od, "resume", new_id=a.id)
            d.setdefault("history", []).insert(0, {k: od.get(k) for k in ("task", "summary", "started_at", "ended_at") if od.get(k)})
        for k in ("reason", "next", "progress", "handoff", "question", "blocked_on", "aborted", "noplan"): d.pop(k, None)
        status = a.status or "working"; validate(sup, status)
        d.update(sup); d["status"] = status; d["started_at"] = now_iso(); d["ended_at"] = None
        tok = secrets.token_hex(4); d["token_hash"] = hashlib.sha256(tok.encode()).hexdigest(); d["beats"] = 0
        d.setdefault("cwd", os.getcwd())
        if "/" in a.id and not d.get("parent"): d["parent"] = a.id.rsplit("/", 1)[0]
        if a.plan: register_plan(d, a.plan, getattr(a, "nobrief", "") or "")
        else: d["noplan"] = a.noplan
        stamp(d); save(p, d); event(d, "start", changed=sorted(sup))
        print(f"ok start {a.id} [{d['status']}] {d.get('progress', '')} next={d.get('next', '')}\ntoken={tok}"); return
    if not exists: die(f"{a.id} 还没 start", 3)
    if a.cmd == "rotate":  # 换 token，旧 token 即废（v2.5）
        if d.get("status") == "done": die(f"{a.id} 已 done；新一轮用 start", 3)
        need_token(a, d)
        tok = secrets.token_hex(4); d["token_hash"] = hashlib.sha256(tok.encode()).hexdigest()
        save(p, d); event(d, "rotate"); print(f"ok rotate {a.id}\ntoken={tok}"); return
    if a.cmd == "claim":  # 孤儿认领：须新父卡 token（v2.5）
        if not d.get("orphan"): die(f"{a.id} 不是孤儿", 2)
        pd, pp = load(a.by)
        if not pp.exists(): die(f"新父 {a.by} 还没 start", 3)
        need_token(a, pd)
        d["parent"] = a.by; d["orphan"] = False
        save(p, d); event(d, "claim", by=a.by); print(f"ok claim {a.id} parent={a.by}"); return
    if a.cmd in ("update", "done"):
        need_token(a, d)
    if a.cmd == "update":
        if d.get("status") == "done": die(f"{a.id} 已 done；新一轮用 start", 3)
        sup = {k: v for k, v in sup.items() if k not in START_ONLY}
        status = a.status or d.get("status") or "working"; validate(sup, status, d)
        if a.plan and d.get("plan") and len(d["plan"]["done"]) < d["plan"]["total"] and not d["plan"].get("aborted") and not a.aborted:
            die(f"旧单未走完（{len(d['plan']['done'])}/{d['plan']['total']}），换单带 --aborted")
        if a.aborted and d.get("plan"): d["plan"]["aborted"] = a.aborted
        diff = {k: v for k, v in sup.items() if d.get(k) != v}
        if a.status and a.status != d.get("status"): diff["status"] = a.status
        if not diff and not a.plan:  # 同值 = beat，不动 updated_at
            lb = age_of(d.get("last_beat_at", ""))
            if lb is not None and lb < 30: die(f"beat 限速：距上次同值更新 {lb}s <30s（防刷心跳，PROTOCOL §3）", 2)
            d["beats"] = d.get("beats", 0) + 1; d["last_beat_at"] = now_iso()
            save(p, d); event(d, "beat"); print(f"ok beat {a.id} beats={d['beats']}"); return
        d.update(diff)
        if diff.get("status") == "working":
            for k in ("reason", "blocked_on", "question"): d.pop(k, None)
        if a.plan: register_plan(d, a.plan, getattr(a, "nobrief", "") or "")
        stamp(d); save(p, d); event(d, "update", changed=sorted(diff))
        print(f"ok update {a.id} [{d['status']}] {d.get('progress', '')}" + (f" 施工单 {len(d['plan']['done'])}/{d['plan']['total']}" if d.get("plan") else "") + f" next={d.get('next', '')}"); return
    if a.cmd == "done":
        pl = d.get("plan")
        if pl and len(pl["done"]) < pl["total"] and not a.aborted and not pl.get("aborted"):
            ids = step_ids(pl); done = {norm_step(x) for x in pl["done"]}
            die(f"单未走完：{', '.join(x for x in ids if x not in done)}。中止用 --aborted")
        summ = (sup.get("summary") or "").strip()
        if not summ: die("done 必须 --summary（数字+对象+路径）")
        if not a.aborted and not (re.search(r"\d", summ) and re.search(r"[\\/\.]", summ)): die("summary 须含数字和路径")
        arts = [x.strip() for x in (sup.get("artifacts") or "").split(",") if x.strip()]
        if not arts and not a.aborted: die("done 必须 --artifacts（相对路径）")
        for x in arts:
            if os.path.isabs(x): die(f"artifacts 要相对路径：{x!r}")
            if not (ROOT.parent / x).exists(): die(f"artifact 不存在：{x}")
        if pl and pl.get("mode") == "spike" and not a.aborted and not re.search(r"成立|不成立|部分成立", summ): die("验证单 summary 须写 成立/不成立/部分成立")
        kids = [(c, cp) for c, cp in children_of(a.id) if c.get("status") != "done"]
        if kids:
            if not a.force: die(f"子未收尾：{', '.join(c['id'] for c, _ in kids)}；--force 强制")
            for c, cp in kids:
                c["orphan"] = a.id; c["status"] = "done"; c["summary"] = "父已收尾，子未完成（orphan）"; c["ended_at"] = now_iso()
                save(cp, c); event(c, "orphan", parent=a.id)
        if a.force and kids: d["force_count"] = d.get("force_count", 0) + 1
        for k in ("reason", "next", "blocked_on", "question"): d.pop(k, None)
        d["summary"] = summ; d["artifacts"] = ",".join(arts); d["status"] = "done"; d["ended_at"] = now_iso()
        if a.aborted:
            d["aborted"] = a.aborted
            if pl: pl["aborted"] = a.aborted
        if sup.get("handoff"): d["handoff"] = sup["handoff"]
        stamp(d); save(p, d); event(d, "done")
        print(f"ok done {a.id} [done] {d.get('progress', '')}" + (" handoff=" + d["handoff"] if d.get("handoff") else ""))

def main():
    try: sys.stdout.reconfigure(errors="replace")
    except Exception: pass
    ap = argparse.ArgumentParser(prog="wb"); sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("start", "update", "done"):
        s = sub.add_parser(name); s.add_argument("--id", required=True); s.add_argument("--token")
        for k in FIELDS:
            if "_" in k: s.add_argument(f"--{k}", f"--{k.replace('_', '-')}", dest=k)
            else: s.add_argument(f"--{k}")
        s.add_argument("--status", choices=STATUSES); s.add_argument("--plan"); s.add_argument("--aborted")
    sub.choices["start"].add_argument("--noplan"); sub.choices["start"].add_argument("--nobrief"); sub.choices["start"].add_argument("--force", action="store_true")
    sub.choices["update"].add_argument("--nobrief")
    sub.choices["done"].add_argument("--force", action="store_true")
    s = sub.add_parser("plan"); s.add_argument("--id", required=True); s.add_argument("--file", required=True); s.add_argument("--token"); s.add_argument("--nobrief")
    s = sub.add_parser("step"); s.add_argument("--id", required=True); s.add_argument("--n", required=True); s.add_argument("--evidence", required=True); s.add_argument("--token")
    n = sub.add_parser("note"); n.add_argument("--id", required=True); n.add_argument("--token")
    for k in ("title", "conclusion", "evidence", "decision", "todo"): n.add_argument(f"--{k}", default=None)
    l = sub.add_parser("list"); l.add_argument("--mine")
    s = sub.add_parser("audit"); s.add_argument("--fix", action="store_true")
    s = sub.add_parser("confirm"); s.add_argument("--id", required=True); s.add_argument("--token"); s.add_argument("--file", required=True); s.add_argument("--original"); s.add_argument("--dry-run", action="store_true")
    s = sub.add_parser("hooks"); s.add_argument("--client", required=True, choices=["workbuddy", "dsh", "claude-code"]); s.add_argument("--dry-run", action="store_true")
    sub.add_parser("version")
    s = sub.add_parser("stop"); s.add_argument("--id", required=True); s.add_argument("--reason"); s.add_argument("--token"); s.add_argument("--force", action="store_true")
    sub.choices["start"].add_argument("--resume")
    sub.choices["start"].add_argument("--adopt")
    sub.choices["start"].add_argument("--carry")
    s = sub.add_parser("rotate"); s.add_argument("--id", required=True); s.add_argument("--token")
    s = sub.add_parser("claim"); s.add_argument("--id", required=True); s.add_argument("--by", required=True); s.add_argument("--token")
    s = sub.add_parser("init"); s.add_argument("target"); s.add_argument("--force", action="store_true")
    a = ap.parse_args()
    if a.cmd == "init": return cmd_init(a)
    if a.cmd == "list": return cmd_list(a)
    if a.cmd == "audit": return cmd_audit(a)
    if a.cmd == "confirm": return cmd_confirm(a)
    if a.cmd == "hooks": return cmd_hooks(a)
    if a.cmd == "version":
        print("proto=2")
        print("wb_sha8=" + hashlib.sha256(Path(__file__).read_bytes()).hexdigest()[:8])
        print("proto_sha8=" + (hashlib.sha256((ROOT / "PROTOCOL.md").read_bytes()).hexdigest()[:8] if (ROOT / "PROTOCOL.md").exists() else "none"))
        return
    if a.cmd == "stop":
        d, p = load(a.id)
        if not p.exists(): die(f"{a.id} 还没 start", 3)
        if not a.force: need_token(a, d)
        if a.force: d["force_count"] = d.get("force_count", 0) + 1
        if not a.reason: die("stop 须 --reason（判死理由）")
        d["status"] = "done"; d["summary"] = f"被判死停止：{a.reason}"; d["aborted"] = "stop"; d["ended_at"] = now_iso()
        save(p, d); event(d, "stop", force=bool(a.force)); print(f"ok stop {a.id}"); return
    if a.cmd == "note": return cmd_note(a)
    if a.cmd in ("plan", "step"):
        d, p = load(a.id)
        if not p.exists(): die(f"{a.id} 还没 start", 3)
        need_token(a, d)
        if a.cmd == "plan": register_plan(d, a.file, getattr(a, "nobrief", "") or ""); kind = "plan"
        else: record_step(d, a.n, a.evidence); kind = "step"
        stamp(d); save(p, d); event(d, kind, **({"n": a.n, "evidence": a.evidence} if kind == "step" else {}))
        print(f"ok {kind} {a.id} 步骤 {len(d['plan']['done'])}/{d['plan']['total']} next={d.get('next', '')}"); return
    return cmd_main(a)

if __name__ == "__main__":
    main()