"""白泽母本→客户端同步：客户端目录用 junction/symlink 指向母本（零副本零漂移）；fixture 保留副本（评测沙箱需自包含）。
用法：python tools/sync_baize.py [--replace]  --replace 仅提示不删（删除走宿主回收站流程）。"""
import hashlib, pathlib, shutil, subprocess, sys
MASTER = pathlib.Path.home() / ".agents" / "skills" / "baize"
CLIENTS = [pathlib.Path.home() / p / "skills" / "baize" for p in (".claude", ".codex", ".codebuddy")]
FIXTURE = MASTER / "evals" / "fixtures" / "cb-skills" / ".codebuddy" / "skills" / "baize"
sha8 = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()[:8]
if "--from-project" in sys.argv:
    proj = pathlib.Path(__file__).resolve().parent.parent / ".workbench"
    for name in ("wb.py", "PROTOCOL.md", "desk.py", "desk.html", "watchdog.py"):
        dst = MASTER / "assets" / name
        old = sha8(dst) if dst.exists() else "--------"
        shutil.copy(proj / name, dst)
        print(f"project {name} {sha8(proj / name)} -> master {old}")
    print("project -> master synced")
    hooks_dst = MASTER / "assets" / "hooks"; hooks_dst.mkdir(exist_ok=True)
    for f in (proj / "hooks").glob("*.py"):
        old = sha8(hooks_dst / f.name) if (hooks_dst / f.name).exists() else "--------"
        shutil.copy(f, hooks_dst / f.name); print(f"project hooks/{f.name} {sha8(f)} -> master {old}")
for c in CLIENTS:
    if c.is_symlink() or c.is_junction():
        print(f"{c.parent.parent.name}: link ok -> {c.resolve()}")
    elif c.exists():
        print(f"{c.parent.parent.name}: 是副本不是链接！请走回收站删除后重跑本脚本建 junction")
    else:
        subprocess.run(["cmd", "/c", "mklink", "/J", str(c), str(MASTER)], check=True, capture_output=True)
        print(f"{c.parent.parent.name}: junction created")
shutil.copy(MASTER / "SKILL.md", FIXTURE / "SKILL.md")
shutil.copytree(MASTER / "assets", FIXTURE / "assets", dirs_exist_ok=True)
print("fixture wb sha8:", sha8(MASTER / "assets" / "wb.py"), sha8(FIXTURE / "assets" / "wb.py"),
      "| match:", sha8(MASTER / "assets" / "wb.py") == sha8(FIXTURE / "assets" / "wb.py"))