# -*- coding: utf-8 -*-
"""白泽门禁电池：skill-up script judge 调用。组：lifecycle / note-plan / concurrency / behavior。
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
    plan = T / ".workbench" / "plans" / "p1.md"
    plan.write_text("# 施工单 · 测试\n\n- 依据：门禁电池\n\n### S1 做事\n验收命令：echo ok\n期望输出：ok\n", encoding="utf-8")
    plan2 = T / ".workbench" / "plans" / "p2.md"
    plan2.write_text("# 施工单 · 测试2\n\n- 依据：门禁电池\n\n### S1 做事\n验收命令：echo ok\n期望输出：ok\n", encoding="utf-8")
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

print(f"\n{GROUP}: {sum(results)}/{len(results)} PASS")
sys.exit(0 if all(results) else 1)