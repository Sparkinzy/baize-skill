"""白泽母本同步（维护者用，Python ≥3.8）。布局：skills/baize/ 是 skill（npx 装的就是它），仓库根放开发物。

默认            开发仓库 skills/baize → evals fixture（副本，评测沙箱自包含；跳过运行数据），并打印 sha8 核对
--from-project  项目 .workbench 的工具文件 → 开发仓库 skills/baize/assets（默认取兄弟目录 video-work/.workbench，可跟路径；先全量预检再写，避免半写）
--link-clients  给 skills CLI 不认的客户端建 junction → 安装副本 ~/.agents/skills/baize（npx 装出来的那份，不是开发仓库）

用法：python tools/sync_baize.py [--from-project [路径]] [--link-clients]
"""
import hashlib, os, pathlib, shutil, subprocess, sys
REPO = pathlib.Path(__file__).resolve().parent.parent
SKILL = REPO / "skills" / "baize"
ASSETS = SKILL / "assets"
FIXTURE = REPO / "evals" / "fixtures" / "cb-skills" / ".codebuddy" / "skills" / "baize"
INSTALLED = pathlib.Path.home() / ".agents" / "skills" / "baize"  # `npx skills add -g -a codex` 的全局路径
CLIENTS = {"workbuddy": pathlib.Path.home() / ".workbuddy" / "skills" / "baize"}  # skills CLI 不认、只读自有目录的客户端
FILES = ("wb.py", "PROTOCOL.md", "desk.py", "desk.html", "watchdog.py")
RUNTIME = ("events.jsonl", "desk.port", "desk.pid", "source.json", "*.lock", "watchdog.pid", "watchdog.log*", "__pycache__", "*.json", "*.tmp")
sha8 = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()[:8]
is_link = lambda p: p.is_symlink() or getattr(p, "is_junction", lambda: False)()  # is_junction 需 3.12+
args = sys.argv[1:]

if "--from-project" in args:
    i = args.index("--from-project")
    proj = pathlib.Path(args[i + 1]) if len(args) > i + 1 and not args[i + 1].startswith("--") else REPO.parent / "video-work" / ".workbench"
    hooks = sorted((proj / "hooks").glob("*.py")) if (proj / "hooks").is_dir() else []
    srcs = [proj / n for n in FILES] + hooks
    missing = [str(p) for p in srcs if not p.is_file()]
    if missing: sys.exit(f"--from-project 预检失败，一个文件都没写：缺 {', '.join(missing)}")
    for p in srcs:  # 全量预检通过后才写，避免评审 B3 的半写
        rel = p.relative_to(proj); dst = ASSETS / rel; old = sha8(dst) if dst.exists() else "--------"
        (dst.parent).mkdir(parents=True, exist_ok=True); shutil.copy(p, dst); print(f"project {rel.as_posix()} {sha8(p)} -> repo {old}")
    print(f"project -> repo synced ({proj})")

if "--link-clients" in args:
    if not (INSTALLED / "SKILL.md").exists(): sys.exit(f"安装副本不存在：{INSTALLED}；先 npx skills add Sparkinzy/baize-skill -g -a codex")
    for name, c in CLIENTS.items():
        if is_link(c):
            if (c / "SKILL.md").exists(): print(f"{name}: link ok -> {c.resolve()}")
            else: sys.exit(f"{name}: {c} 是悬空 junction（目标已不在，常见于 npx skills remove 后），先走回收站删掉它再重跑")
        elif c.exists(): sys.exit(f"{name}: {c} 已存在且不是链接，不覆盖；要换先走回收站")
        else:
            c.parent.mkdir(parents=True, exist_ok=True)
            subprocess.run(["cmd", "/c", "mklink", "/J", str(c), str(INSTALLED)], check=True, capture_output=True)
            print(f"{name}: junction created -> {INSTALLED}")

shutil.copy(SKILL / "SKILL.md", FIXTURE / "SKILL.md")
if (SKILL / ".skill-metadata.yaml").exists(): shutil.copy(SKILL / ".skill-metadata.yaml", FIXTURE / ".skill-metadata.yaml")
shutil.copytree(ASSETS, FIXTURE / "assets", dirs_exist_ok=True, ignore=shutil.ignore_patterns(*RUNTIME))  # 运行数据不进 fixture
a, b = sha8(ASSETS / "wb.py"), sha8(FIXTURE / "assets" / "wb.py")
print(f"fixture wb sha8: {a} {b} | match: {a == b}")
sys.exit(0 if a == b else 1)
