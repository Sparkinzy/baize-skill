"""白泽台看门狗（stdlib）。台子没应答就拉起，每个工作区一个。
用法：python  .workbench/watchdog.py                      前台常驻：每 30s 探活，没应答每 5s 复查，连续 3 次没应答 → desk.py --restart（最长约 45s 恢复）
      pythonw .workbench/watchdog.py                      无窗常驻（--install 建的自启项就是这么跑）
      python  .workbench/watchdog.py --once               只查一轮就退出（排障用）
      python  .workbench/watchdog.py --install|--uninstall 登录自启开关：Windows 计划任务 baize-watchdog-<工作区名>-<hash>（要管理员），
                                                        被拒自动退回启动文件夹快捷方式（仅当前用户）
单实例：.workbench/watchdog.pid 活着（命令行含 watchdog.py）就退出。日志 .workbench/watchdog.log（>200KB 转 .1）。"""
import argparse, hashlib, os, subprocess, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from desk import alive, find_root, pick_port, pid_alive, bound_host  # noqa: E402

PYW = Path(sys.executable).with_name("pythonw.exe") if os.name == "nt" else Path(sys.executable)
DETACHED = (0x00000008 | 0x00000200) if os.name == "nt" else 0  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP；posix 忽略
RETRY = 5  # 没应答时的复查间隔（秒）


def log(msg, logf):
    if logf.exists() and logf.stat().st_size > 200_000:
        logf.replace(logf.with_suffix(".log.1"))
    with logf.open("a", encoding="utf-8") as f:
        f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} [{os.getpid()}] {msg}\n")


def watchdog_pid(pid):
    """这个 pid 是不是一个 watchdog.py 进程（pid 文件残留 + pid 复用时不误判）"""
    if not pid_alive(pid):
        return False
    if os.name != "nt":
        return True
    r = subprocess.run(["powershell", "-NoProfile", "-Command",
                        f"(Get-CimInstance Win32_Process -Filter 'ProcessId={pid}').CommandLine"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return "watchdog.py" in r.stdout


def run_desk(ws):
    """无窗、不等待地拉起 desk.py --restart（它就是台子本身，不会退出；DETACHED 下 stdout 为 None，必须给 DEVNULL）。
    保留上次绑定地址：对外台子重启后不能静默降回回环。"""
    args = [str(PYW), str(HERE / "desk.py"), "--restart", "--workspace", str(ws)]
    host = bound_host(ws / ".workbench")
    if host not in ("127.0.0.1", "localhost"):
        args += ["--host", host]
    p = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         cwd=str(ws), creationflags=DETACHED)
    return p.pid


def task(ws, action):
    """登录自启：优先 Windows 计划任务（要管理员），被拒就退回启动文件夹快捷方式（仅当前用户，无需管理员）"""
    name = f"baize-watchdog-{ws.name}-{hashlib.sha1(str(ws).encode()).hexdigest()[:4]}"
    args = f'"{HERE / "watchdog.py"}" --workspace "{ws}"'
    lnk = Path(os.environ.get("APPDATA", "")) / "Microsoft/Windows/Start Menu/Programs/Startup" / f"{name}.lnk"
    if action == "install":
        r = subprocess.run(["schtasks", "/Create", "/TN", name, "/SC", "ONLOGON", "/TR", f'"{PYW}" {args}', "/F"],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode == 0:
            print(f"计划任务 {name} 已建（ONLOGON）"); return 0
        denied = (r.stdout + r.stderr).strip()
        ps = (f"$s=(New-Object -ComObject WScript.Shell).CreateShortcut('{lnk}');$s.TargetPath='{PYW}';"
              f"$s.Arguments='{args}';$s.WorkingDirectory='{ws}';$s.WindowStyle=7;$s.Save()")
        r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True)
        ok = r.returncode == 0 and lnk.exists()
        print(f"计划任务被拒（{denied or '非管理员'}），已建启动文件夹快捷方式：{lnk}" if ok
              else f"计划任务与快捷方式都失败：{(r.stdout + r.stderr).strip()} rc={r.returncode}")
        print("本次没起看门狗：下次登录自动起；现在就要就跑 pythonw watchdog.py")
        return 0 if ok else 1
    subprocess.run(["schtasks", "/Delete", "/TN", name, "/F"], capture_output=True, text=True)
    had = lnk.exists(); lnk.unlink(missing_ok=True)
    print(f"已清：计划任务 {name}（有则删）+ 快捷方式 {lnk}（{'已删' if had else '本来就没有'}）")
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser(prog="watchdog")
    ap.add_argument("--workspace"); ap.add_argument("--interval", type=int, default=30)
    ap.add_argument("--fails", type=int, default=3)
    ap.add_argument("--once", action="store_true", help="只查一轮"); ap.add_argument("--install", action="store_true")
    ap.add_argument("--uninstall", action="store_true")
    a = ap.parse_args()
    ROOT = find_root(a.workspace); WB = ROOT / ".workbench"
    if (ROOT / ".workbench").resolve() != HERE:
        sys.exit(f"脚本在 {HERE}，但工作区解析成 {ROOT}；要管别的工作区请带 --workspace，且用那个工作区自己的 watchdog.py")
    if a.install: sys.exit(task(ROOT, "install"))
    if a.uninstall: sys.exit(task(ROOT, "uninstall"))
    if a.interval < 1 or a.fails < 1:
        sys.exit("--interval 与 --fails 至少为 1")
    port = pick_port(WB, None); pidf = WB / "watchdog.pid"; logf = WB / "watchdog.log"
    try:
        old = int(pidf.read_text(encoding="utf-8-sig").strip())
    except (OSError, ValueError):
        old = 0
    if old != os.getpid() and watchdog_pid(old):
        print(f"看门狗已在跑 pid={old}"); sys.exit(0)
    pidf.write_text(str(os.getpid()), encoding="utf-8")
    log(f"start interval={a.interval}s fails={a.fails} desk_port={port}", logf)
    try:
        while True:
            if not alive(port):
                for _ in range(a.fails - 1):
                    time.sleep(RETRY)
                    if alive(port): break
                else:
                    try:
                        pid = run_desk(ROOT)
                        time.sleep(3)
                        log(f"desk :{port} 没应答 x{a.fails} → restart pid={pid}" + ("" if alive(port) else "（3s 后仍没应答：端口被占？看 desk.port）"), logf)
                    except OSError as e:
                        log(f"desk :{port} 没应答 x{a.fails}，restart 失败：{e}", logf)
            if a.once: break
            time.sleep(a.interval)
    finally:
        pidf.unlink(missing_ok=True)
