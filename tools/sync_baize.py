"""白泽母本同步（维护者用）。布局：skills/baize/ 是 skill（npx 装的就是它），仓库根放开发物。

默认            开发仓库 skills/baize → evals fixture（副本，评测沙箱自包含），并打印 sha8 核对
--from-project  项目 .workbench 的工具文件 → 开发仓库 skills/baize/assets（默认取兄弟目录 video-work/.workbench，可跟路径）
--link-clients  给 skills CLI 不认的客户端建 junction → 安装副本 ~/.agents/skills/baize（npx 装出来的那份，不是开发仓库）

用法：python tools/sync_baize.py [--from-project [路径]] [--link-clients]
"""
import hashlib, pathlib, shutil, subprocess, sys
REPO = pathlib.Path(__file__).resolve().parent.parent
SKILL = REPO / "skills" / "baize"
ASSETS = SKILL / "assets"
FIXTURE = REPO / "evals" / "fixtures" / "cb-skills" / ".codebuddy" / "skills" / "baize"
INSTALLED = pathlib.Path.home() / ".agents" / "skills" / "baize"  # `npx skills add -g -a codex` 的全局路径
CLIENTS = {"workbuddy": pathlib.Path.home() / ".workbuddy" / "skills" / "baize"}  # skills CLI 不认、只读自有目录的客户端
FILES = ("wb.py", "PROTOCOL.md", "desk.py", "desk.html", "watchdog.py")
sha8 = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()[:8]
args = sys.argv[1:]

if "--from-project" in args:
    i = args.index("--from-project")
    proj = pathlib.Path(args[i + 1]) if len(args) > i + 1 and not args[i + 1].startswith("--") else REPO.parent / "video-work" / ".workbench"
    for name in FILES:
        dst = ASSETS / name; old = sha8(dst) if dst.exists() else "--------"
        shutil.copy(proj / name, dst); print(f"project {name} {sha8(proj / name)} -> repo {old}")
    (ASSETS / "hooks").mkdir(exist_ok=True)
    for f in (proj / "hooks").glob("*.py"):
        dst = ASSETS / "hooks" / f.name; old = sha8(dst) if dst.exists() else "--------"
        shutil.copy(f, dst); print(f"project hooks/{f.name} {sha8(f)} -> repo {old}")
    print(f"project -> repo synced ({proj})")

if "--link-clients" in args:
    if not (INSTALLED / "SKILL.md").exists(): sys.exit(f"安装副本不存在：{INSTALLED}；先 npx skills add Sparkinzy/baize-skill -g -a codex")
    for name, c in CLIENTS.items():
        if c.is_symlink() or c.is_junction(): print(f"{name}: link ok -> {c.resolve()}")
        elif c.exists(): sys.exit(f"{name}: {c} 已存在且不是链接，不覆盖；要换先走回收站")
        else:
            c.parent.mkdir(parents=True, exist_ok=True)
            subprocess.run(["cmd", "/c", "mklink", "/J", str(c), str(INSTALLED)], check=True, capture_output=True)
            print(f"{name}: junction created -> {INSTALLED}")

shutil.copy(SKILL / "SKILL.md", FIXTURE / "SKILL.md")
if (SKILL / ".skill-metadata.yaml").exists(): shutil.copy(SKILL / ".skill-metadata.yaml", FIXTURE / ".skill-metadata.yaml")
shutil.copytree(ASSETS, FIXTURE / "assets", dirs_exist_ok=True)
a, b = sha8(ASSETS / "wb.py"), sha8(FIXTURE / "assets" / "wb.py")
print(f"fixture wb sha8: {a} {b} | match: {a == b}")
sys.exit(0 if a == b else 1)
