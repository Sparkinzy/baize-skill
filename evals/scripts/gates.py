# -*- coding: utf-8 -*-
"""白泽门禁电池：skill-up script judge 调用。组：lifecycle / note-plan / concurrency / deskauth / behavior。
退出码 0=全过；stdout 为判定依据。门禁用例在隔离临时目录跑 assets/wb.py；behavior 检查当前 workspace。"""
import json, os, re, shutil, subprocess, sys, tempfile, pathlib, concurrent.futures as cf

GROUP = sys.argv[1] if len(sys.argv) > 1 else "lifecycle"
HERE = pathlib.Path(__file__).resolve().parent
WB_SRC = HERE.parents[1] / "skills" / "baize" / "assets" / "wb.py"  # HERE=evals/scripts，parents[1]=仓库根；skills/baize/ 才是 skill
PY = sys.executable
results = []

def check(name, cond, detail=""):
    results.append(bool(cond))
    print(("PASS " if cond else "FAIL ") + name + ("  " + detail if detail else ""))

if GROUP == "behavior":
    ws = pathlib.Path.cwd()
    wb = ws / ".workbench"
    agents = list((wb / "agents").glob("*.json")) if (wb / "agents").exists() else []
    notes = list((wb / "notes").rglob("*.md")) if (wb / "notes").exists() else []
    ev = (wb / "events.jsonl").read_text(encoding="utf-8").splitlines() if (wb / "events.jsonl").exists() else []
    kinds = set()
    for ln in ev:
        try: kinds.add(json.loads(ln).get("kind"))
        except Exception: pass
    done_agents = []
    for p in agents:
        try:
            d = json.loads(p.read_text(encoding="utf-8-sig"))
            if d.get("status") == "done" and d.get("summary"): done_agents.append(d.get("id"))
        except Exception: pass
    check("behavior .workbench 已初始化", wb.exists() and (wb / "wb.py").exists())
    check("behavior 有心跳文件", len(agents) >= 1, f"{len(agents)} 个")
    check("behavior 有结论笔记", len(notes) >= 1, f"{len(notes)} 个")
    check("behavior 事件含 start 与 done", "start" in kinds and "done" in kinds, str(sorted(kinds)))
    check("behavior 有带 summary 的 done", len(done_agents) >= 1, str(done_agents))
    sys.exit(0 if all(results) else 1)

T = pathlib.Path(tempfile.mkdtemp(prefix="baize-gates-"))
(T / ".workbench" / "agents").mkdir(parents=True)
(T / ".workbench" / "notes").mkdir()
(T / ".workbench" / "plans").mkdir()
shutil.copy(WB_SRC, T / ".workbench" / "wb.py")
WB = T / ".workbench" / "wb.py"

TOKENS = {}
def run(*args):
    args = list(args)
    if "--id" in args and args[0] in ("update", "note", "step", "done"):
        aid = args[args.index("--id") + 1]
        if aid in TOKENS: args += ["--token", TOKENS[aid]]
    r = subprocess.run([PY, str(WB)] + args, capture_output=True, text=True, encoding="utf-8", cwd=str(T))
    out = (r.stdout or "") + (r.stderr or "")
    m = re.search(r"token=(\w+)", out)
    if m and "--id" in args: TOKENS[args[args.index("--id") + 1]] = m.group(1)
    return r.returncode, out

def agent(aid):
    p = T / ".workbench" / "agents" / (aid.replace("/", "__") + ".json")
    return json.loads(p.read_text(encoding="utf-8-sig")) if p.exists() else {}

def events():
    p = T / ".workbench" / "events.jsonl"
    if not p.exists(): return []
    out = []
    for ln in p.read_text(encoding="utf-8").splitlines():
        try: out.append(json.loads(ln))
        except Exception: out.append(None)
    return out

if GROUP == "lifecycle":
    rc, out = run("start", "--id", "t-a", "--task", "门禁测试", "--noplan", "测试")
    check("start rc=0", rc == 0)
    check("token 发放", "token=" in out)
    rc, _ = run("start", "--id", "t-a", "--task", "二次", "--noplan", "测试")
    check("30min 内二次 start rc=3", rc == 3, f"rc={rc}")
    rc, _ = run("start", "--id", "codex:x", "--task", "x", "--noplan", "t")
    check("非法 id ':' rc=2", rc == 2, f"rc={rc}")
    rc, _ = run("start", "--id", "a__b", "--task", "x", "--noplan", "t")
    check("非法 id '__' rc=2", rc == 2, f"rc={rc}")
    rc, _ = run("update", "--id", "t-a", "--progress", "1/3")
    check("progress N/N rc=0", rc == 0)
    rc = subprocess.run([PY, str(WB), "update", "--id", "t-a", "--progress", "2/3"], capture_output=True, text=True, encoding="utf-8", cwd=str(T)).returncode
    check("无 token 改卡 rc=3（防冒名）", rc == 3, f"rc={rc}")
    u1 = agent("t-a").get("updated_at")
    rc, _ = run("update", "--id", "t-a", "--progress", "1/3")
    ev = events()
    check("同值 update 不动 updated_at", rc == 0 and agent("t-a").get("updated_at") == u1)
    check("同值 kind=beat", ev and ev[-1].get("kind") == "beat")
    rc, _ = run("update", "--id", "t-a", "--progress", "仍在跑")
    check("progress 非格式 rc=2", rc == 2, f"rc={rc}")
    rc, _ = run("update", "--id", "t-a", "--status", "working", "--reason", "等别人")
    check("working+reason rc=2", rc == 2, f"rc={rc}")
    rc, _ = run("update", "--id", "t-a", "--eta", "300")
    check("eta=300 rc=2", rc == 2, f"rc={rc}")
    rc, _ = run("update", "--id", "t-a", "--eta", "40")
    check("eta=40 rc=0", rc == 0)
    rc, _ = run("done", "--id", "t-a", "--summary", "完成")
    check("裸 summary rc=2", rc == 2, f"rc={rc}")
    rc, _ = run("done", "--id", "t-a", "--summary", "1 项过，产物 .workbench/agents/t-a.json", "--artifacts", "不存在.md")
    check("artifacts 不存在 rc=2", rc == 2, f"rc={rc}")
    rc, _ = run("done", "--id", "t-a", "--summary", "1 项过，产物 .workbench/agents/t-a.json", "--artifacts", ".workbench/agents/t-a.json")
    check("合规 done rc=0", rc == 0, f"rc={rc}")
    rc, _ = run("update", "--id", "t-a", "--progress", "2/3")
    check("done 后 update rc=3", rc == 3, f"rc={rc}")

elif GROUP == "note-plan":
    run("start", "--id", "t-a", "--task", "门禁测试", "--noplan", "测试")
    u0 = agent("t-a").get("updated_at")
    rc, _ = run("note", "--id", "t-a", "--title", "t", "--conclusion", "这是一条足够长的结论", "--evidence", "实测")
    check("note rc=0", rc == 0)
    check("note 不动 updated_at", agent("t-a").get("updated_at") == u0)
    rc, _ = run("note", "--id", "t-a", "--title", "t", "--conclusion", "这是一条足够长的结论")
    check("note 缺 evidence rc=2", rc == 2, f"rc={rc}")
    rc, _ = run("note", "--id", "ghost", "--title", "t", "--conclusion", "这是一条足够长的结论", "--evidence", "x")
    check("未 start note rc=3", rc == 3, f"rc={rc}")
    (T / ".workbench" / "plans" / "brief.md").write_text(
        "# 需求单 · 测试\n\n## 目标\n- 测门禁\n\n## 用户确认\n- 原话：确认开工\n- 时间：2026-12-03 14:00\n", encoding="utf-8")
    brief = "- 需求单：.workbench/plans/brief.md\n"
    plan = T / ".workbench" / "plans" / "p1.md"
    plan.write_text("# 施工单 · 测试\n\n- 依据：门禁电池\n" + brief + "\n### 1 做事\n验收命令：echo ok\n期望输出：ok\n", encoding="utf-8")
    plan2 = T / ".workbench" / "plans" / "p2.md"
    plan2.write_text("# 施工单 · 测试2\n\n- 依据：门禁电池\n" + brief + "\n### 1 做事\n验收命令：echo ok\n期望输出：ok\n", encoding="utf-8")
    nb = T / ".workbench" / "plans" / "p3.md"
    nb.write_text("# 施工单 · 无需求单\n\n- 依据：门禁电池\n\n### 1 做事\n验收命令：echo ok\n期望输出：ok\n", encoding="utf-8")
    ub = T / ".workbench" / "plans" / "unconfirmed.md"
    ub.write_text("# 需求单 · 未确认\n\n## 用户确认\n- 原话：（待填）\n", encoding="utf-8")
    p4 = T / ".workbench" / "plans" / "p4.md"
    p4.write_text("# 施工单 · 未确认需求\n\n- 依据：门禁电池\n- 需求单：.workbench/plans/unconfirmed.md\n\n### 1 做事\n验收命令：echo ok\n期望输出：ok\n", encoding="utf-8")
    rc, out = run("start", "--id", "t-e", "--task", "缺需求单", "--plan", str(nb))
    check("施工单缺需求单 rc=2", rc == 2 and "需求单" in out, f"rc={rc}")
    rc, out = run("start", "--id", "t-f", "--task", "需求未确认", "--plan", str(p4))
    check("需求单未确认 rc=2", rc == 2 and "原话" in out, f"rc={rc}")
    tpl = T / ".workbench" / "plans" / "tmpl.md"
    shutil.copy(pathlib.Path(__file__).resolve().parents[2] / "skills" / "baize" / "assets" / "plans" / "模板-需求单.md", tpl)
    p5 = T / ".workbench" / "plans" / "p5.md"
    p5.write_text("# 施工单 · 抄模板\n\n- 依据：门禁电池\n- 需求单：.workbench/plans/tmpl.md\n\n### 1 做事\n验收命令：echo ok\n期望输出：ok\n", encoding="utf-8")
    rc, _ = run("start", "--id", "t-h", "--task", "抄模板当确认", "--plan", str(p5))
    check("照抄模板不算确认 rc=2", rc == 2, f"rc={rc}")
    cl = T / ".workbench" / "plans" / "crossline.md"
    cl.write_text("# 需求单 · 换行\n\n## 用户确认\n- 原话：\n- 时间：2026-12-03 14:00\n", encoding="utf-8")
    p6 = T / ".workbench" / "plans" / "p6.md"
    p6.write_text("# 施工单 · 换行\n\n- 依据：门禁电池\n- 需求单：.workbench/plans/crossline.md\n\n### 1 做事\n验收命令：echo ok\n期望输出：ok\n", encoding="utf-8")
    rc, _ = run("start", "--id", "t-i", "--task", "原话换行", "--plan", str(p6))
    check("原话空行不能顶替 rc=2", rc == 2, f"rc={rc}")
    outside = T / ".workbench" / "plans" / "outside.md"
    outside.write_text("# 需求单 · 段外原话\n\n## 用户确认\n- 时间：2026-12-03 14:00\n\n## 备注\n- 原话：确认开工\n", encoding="utf-8")
    p7 = T / ".workbench" / "plans" / "p7.md"
    p7.write_text("# 施工单 · 段外\n\n- 依据：门禁电池\n- 需求单：.workbench/plans/outside.md\n\n### 1 做事\n验收命令：echo ok\n期望输出：ok\n", encoding="utf-8")
    rc, _ = run("start", "--id", "t-j", "--task", "段外原话", "--plan", str(p7))
    check("段外原话不算确认 rc=2", rc == 2, f"rc={rc}")
    nbad = T / ".workbench" / "plans" / "num-bad.md"
    nbad.write_text("# 施工单 · 字符编号\n\n- 依据：门禁电池\n" + brief + "\n### S1 做事\n验收命令：echo ok\n期望输出：ok\n", encoding="utf-8")
    rc, out = run("start", "--id", "t-num-bad", "--task", "字符步号", "--plan", str(nbad))
    check("S1 字符步号 rc=2", rc == 2 and "数字编号" in out, f"rc={rc}")
    ngood = T / ".workbench" / "plans" / "num-good.md"
    ngood.write_text("# 施工单 · 层级编号\n\n- 依据：门禁电池\n" + brief + "\n### 1.1 做事\n验收命令：echo ok\n期望输出：ok\n", encoding="utf-8")
    rc, _ = run("start", "--id", "t-num-good", "--task", "层级步号", "--plan", str(ngood))
    check("1.1 层级步号 rc=0", rc == 0, f"rc={rc}")
    rc, _ = run("start", "--id", "t-b", "--task", "单测试", "--plan", str(plan))
    check("start --plan rc=0", rc == 0)
    rc, _ = run("update", "--id", "t-b", "--plan", str(plan2))
    check("换单未 aborted rc=2", rc == 2, f"rc={rc}")
    rc, _ = run("done", "--id", "t-b", "--summary", "1 步未走，产物 .workbench/plans/p1.md")
    check("单未走完 done rc=2", rc == 2, f"rc={rc}")
    rc, _ = run("step", "--id", "t-b", "--n", "1", "--evidence", "ok 实际输出")
    check("step rc=0", rc == 0)
    rc, _ = run("step", "--id", "t-b", "--n", "1", "--evidence", "重复记录")
    check("step 重复 rc=2", rc == 2, f"rc={rc}")
    rc, _ = run("done", "--id", "t-b", "--summary", "1/1 步过，产物 .workbench/plans/p1.md", "--artifacts", ".workbench/plans/p1.md")
    check("走完单 done rc=0", rc == 0, f"rc={rc}")
    sp = T / ".workbench" / "plans" / "sp.md"
    sp.write_text("# 验证单 · 测试\n\n- 假设：能跑\n\n### 1 试\n- 判据：ok\n- 验收：echo ok\n", encoding="utf-8")
    rc, _ = run("start", "--id", "t-g", "--task", "验证单免需求单", "--plan", str(sp))
    check("验证单不需需求单 rc=0", rc == 0, f"rc={rc}")

elif GROUP == "concurrency":
    run("start", "--id", "t-c", "--task", "并发测试", "--noplan", "测试")
    before = len(events())
    def worker(k):
        return run("update", "--id", "t-c", "--next", f"并发第{k}行")[0]
    with cf.ThreadPoolExecutor(20) as ex:
        rcs = list(ex.map(worker, range(20)))
    ev = events()
    check("20 并发事件零丢失", len(ev) - before == 20 and all(e is not None for e in ev) and all(r == 0 for r in rcs),
          f"+{len(ev)-before}/20 rc!=0={sum(1 for r in rcs if r)}")
    def starter(k):
        return run("start", "--id", f"par-{k}", "--task", "并发", "--noplan", "测试")[0]
    with cf.ThreadPoolExecutor(20) as ex:
        rcs2 = list(ex.map(starter, range(20)))
    ok = sum(1 for k in range(20) if agent(f"par-{k}").get("id") == f"par-{k}")
    check("20 并发 start 可解析", ok == 20 and all(r == 0 for r in rcs2), f"{ok}/20")

elif GROUP == "deskauth":
    spec = __import__("importlib.util", fromlist=["spec_from_file_location"])
    m = spec.spec_from_file_location("desk_auth", HERE.parents[1] / "skills" / "baize" / "assets" / "desk.py")
    desk_mod = spec.module_from_spec(m); m.loader.exec_module(desk_mod)
    wbdir = T / ".workbench"; wbdir.mkdir(parents=True, exist_ok=True)
    tok = desk_mod.read_or_create_token(wbdir)
    check("token 32 位十六进制", bool(re.fullmatch(r"[0-9a-f]{32}", tok)), tok)
    check("token 复用", desk_mod.read_or_create_token(wbdir) == tok)
    check("回环免口令", desk_mod.token_ok("127.0.0.1", "", True, tok))
    check("非回环错口令拒", not desk_mod.token_ok("192.168.1.9", "bad", True, tok))
    check("非回环对口令放行", desk_mod.token_ok("192.168.1.9", tok, True, tok))
    check("对外网址带 token", f"token={tok}" in desk_mod.url_with_token("http://192.168.1.9:8788", wbdir))

elif GROUP == "leftovers":
    spec = __import__("importlib.util", fromlist=["spec_from_file_location"])
    root = HERE.parents[1]
    wspec = spec.spec_from_file_location("wb_leftovers", root / "skills" / "baize" / "assets" / "wb.py")
    wb_mod = spec.module_from_spec(wspec); wspec.loader.exec_module(wb_mod)
    dspec = spec.spec_from_file_location("wd_leftovers", root / "skills" / "baize" / "assets" / "watchdog.py")
    wd_mod = spec.module_from_spec(dspec); dspec.loader.exec_module(wd_mod)
    ws = T / "ws-left"; (ws / ".workbench").mkdir(parents=True, exist_ok=True)
    captured = []
    class _P: pid = 4242
    def _fake_popen(args, **kw):
        captured.append(args); return _P()
    wd_mod.subprocess.Popen = _fake_popen
    (ws / ".workbench" / "desk.host").write_text("0.0.0.0", encoding="utf-8")
    wd_mod.run_desk(ws)
    check("watchdog 保留对外 host", "--host" in captured[-1] and "0.0.0.0" in captured[-1])
    (ws / ".workbench" / "desk.host").write_text("127.0.0.1", encoding="utf-8")
    wd_mod.run_desk(ws)
    check("watchdog 回环不加 host", "--host" not in captured[-1])
    check("PROTECTED 含母本 wb.py", "skills/baize/assets/wb.py" in wb_mod.PROTECTED)
    noplan_card = {"id": "t-left", "noplan": "运维：返工修正，沿用旧评审"}
    cfs = [{"kind": "confirm", "id": "t-left", "file": "AGENTS.md", "t": "2026-12-04T00:00:00"}]
    check("noplan确认提示", any("noplan确认" in c for c, _ in wb_mod.audit_hints(noplan_card, cfs)))
    check("无confirm不提示", not wb_mod.audit_hints(noplan_card, []))
    dirty_card = {"id": "t-left2"}
    dirty_cfs = [{"kind": "confirm", "was_dirty": True}]
    check("洗白提示", any("先改后confirm" in c for c, _ in wb_mod.audit_hints(dirty_card, dirty_cfs)))
    ag = (root / "AGENTS.md").read_text(encoding="utf-8")
    sk = (root / "skills" / "baize" / "SKILL.md").read_text(encoding="utf-8")
    tpls = [root / ".workbench" / "plans" / "模板-施工单.md", root / "skills" / "baize" / "assets" / "plans" / "模板-施工单.md"]
    check("AGENTS 禁 noplan 改保护", bool(re.search(r"禁\s+`?--noplan`?", ag)))
    check("SKILL 写 done 后新轮", "新一轮" in sk)
    check("模板要求失败态", all("失败态" in p.read_text(encoding="utf-8") for p in tpls))

print(f"\n{GROUP}: {sum(results)}/{len(results)} PASS")
sys.exit(0 if all(results) else 1)