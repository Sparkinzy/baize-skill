"""白泽台 · 便携只读工作台（stdlib，无依赖）。只读工作区（台面数据取自 .workbench/，/file 可读工作区内任意文件），写入只有 desk.port（缺省时补）、desk.pid（运行中）、desk.host 与对外时的 desk.token。
用法：python .workbench/desk.py [--port N] [--host H]   端口按工作区：--port > .workbench/desk.port > 路径哈希（8788–8887）
      python .workbench/desk.py --status | --stop | --restart   探活(rc 0/1) | 按 desk.pid 停 | 停旧再起（v2.9）
      --host 默认 127.0.0.1（仅本机）；0.0.0.0 对外访问必须带只读口令（?token=... 或 X-Baize-Token）。WSL 里默认 0.0.0.0，否则 Windows 连不上；
      POSIX 上开 SO_REUSEADDR，TIME_WAIT 不会挡住 --restart。
端口被别的进程占着直接报错退出，绝不叠绑。常驻守护见 watchdog.py。通用件：不绑定任何项目。项目增强见 PROJECT.md 与项目自有面板。"""
import argparse, hashlib, hmac, json, os, re, secrets, signal, socket, subprocess, sys, time
from datetime import datetime
from pathlib import Path
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs, unquote
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent.parent   # 兜底：脚本所在工作区
WB = ROOT / ".workbench"
HERE = Path(__file__).resolve().parent
DEFAULT_HOST = "127.0.0.1"   # 只本机；对外要显式 --host 0.0.0.0
LOOPBACK = ("127.0.0.1", "localhost")


def is_wsl():
    """WSL 里必须绑 0.0.0.0 宿主机才连得上（本机实测 localhost 转发不可靠，绑回环则 Windows 完全够不到）。
    Docker 容器的 /proc/version 也带 microsoft，排除掉，免得把容器当 WSL 默认对外绑。"""
    try:
        if Path("/.dockerenv").exists():
            return False
        return "microsoft" in Path("/proc/version").read_text(encoding="utf-8", errors="replace").lower()
    except OSError:
        return False


IS_WSL = is_wsl()
TOKEN_RE = re.compile(r"^[0-9a-f]{32}$")
ACCESS_TOKEN = ""
NEED_TOKEN = False


def read_or_create_token(wb):
    """台子口令：.workbench/desk.token，32 位十六进制；已存在且合法就复用，删文件即轮换。"""
    f = wb / "desk.token"
    try:
        raw = f.read_text(encoding="utf-8-sig").strip()
    except (OSError, UnicodeDecodeError):
        raw = ""
    if TOKEN_RE.match(raw):
        return raw
    tok = secrets.token_hex(16)
    f.write_text(tok + "\n", encoding="utf-8")
    try: os.chmod(f, 0o600)   # POSIX 上只让本人读；Windows 忽略
    except OSError: pass
    return tok


def read_token(wb):
    try:
        raw = (wb / "desk.token").read_text(encoding="utf-8-sig").strip()
    except (OSError, UnicodeDecodeError):
        return ""
    return raw if TOKEN_RE.match(raw) else ""


def token_ok(client_ip, supplied, need=None, expected=None):
    """回环免口令；非回环要口令。用 compare_digest 防计时侧信道。"""
    if need is None: need = NEED_TOKEN
    if not need or client_ip in LOOPBACK or client_ip == "::1":
        return True
    expect = expected or ACCESS_TOKEN or read_token(WB)
    return bool(supplied and expect and hmac.compare_digest(str(supplied), expect))


def url_with_token(url, wb):
    tok = read_token(wb)
    if not tok:
        return url
    sep = "&" if "?" in url else "?"
    return f"{url}{sep}token={tok}"


def bound_host(wb):
    """台子上次绑定地址：写 desk.host（运行数据，随 .workbench 忽略）；读不到按本机。"""
    try:
        raw = (wb / "desk.host").read_text(encoding="utf-8-sig").strip()
    except (OSError, UnicodeDecodeError):
        return DEFAULT_HOST
    return raw if raw in LOOPBACK + ("0.0.0.0",) else DEFAULT_HOST


def wsl_ip():
    """WSL 虚拟网卡地址。先取 eth0（VPN 抢了默认路由时 UDP 法会拿到 tun 地址），再退回 UDP 法。
    rocky9 最小安装没有 hostname 命令，别用。"""
    try:
        out = subprocess.run(["ip", "-4", "-o", "addr", "show", "eth0"], capture_output=True, text=True, timeout=2).stdout
        parts = out.split()
        if "inet" in parts:
            return parts[parts.index("inet") + 1].split("/")[0]
    except (OSError, subprocess.SubprocessError):
        pass
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
        finally:
            s.close()
    except OSError:
        return ""


def windows_reachable(port):
    """台子若只绑回环，WSL IP:port 还能绑得上；绑了 0.0.0.0 则 EADDRINUSE。比连自己更确定（无超时/backlog 竞态）"""
    ip = wsl_ip()
    if not ip:
        return ""
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        if os.name != "nt":
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind((ip, port))
        except OSError:
            return ip      # 绑不上 = 有人绑在 0.0.0.0，宿主机可达
        return ""          # 绑得上 = 只绑了回环
    finally:
        s.close()


def find_root(explicit=None):
    """工作区定位：--workspace > BZ_WORKSPACE > 从 cwd 向上搜 .workbench > 脚本所在（v2.5）"""
    if explicit: return Path(explicit).resolve()
    env = os.environ.get("BZ_WORKSPACE")
    if env: return Path(env).resolve()
    p = Path.cwd().resolve()
    for q in [p, *p.parents]:
        if (q / ".workbench").is_dir(): return q
    return Path(__file__).resolve().parent.parent


def pick_port(wb, explicit):
    """端口按工作区：--port > desk.port > 工作区路径哈希落 8788–8887（首次写回 desk.port；哈希可能撞，撞了改 desk.port）"""
    if explicit:
        return explicit
    f = wb / "desk.port"
    if f.exists():
        try:
            raw = f.read_text(encoding="utf-8-sig").strip()
        except (OSError, UnicodeDecodeError):  # 如 PowerShell 存成 UTF-16
            raw = ""
        if not raw.isdigit() or not 1 <= int(raw) <= 65535:
            sys.exit(f"{f} 内容无效（{raw[:20]!r}），存成 UTF-8 纯数字 1–65535")
        return int(raw)
    port = 8788 + int(hashlib.sha1(str(wb.parent.resolve()).encode()).hexdigest(), 16) % 100
    try:
        f.write_text(f"{port}\n", encoding="utf-8")
    except OSError:
        pass  # 写不进去就用算出来的端口，不影响开台
    return port


class Desk(ThreadingHTTPServer):
    # POSIX 上 TIME_WAIT 会挡住重启（Windows 浏览器一访问，60s 内 --restart 必失败）；SO_REUSEADDR 只放行
    # TIME_WAIT，不允许多个 LISTEN 叠绑。Windows 保持 False：SO_REUSEADDR 在那边等于允许地址劫持。
    allow_reuse_address = os.name != "nt"


def port_busy(port):
    """回环上有人应答、或回环地址已被绑住，都算占着——两种都要查：
    wslrelay 占 8788 时试绑放行但连接被它接走；绑了没 listen 的半死口连接被拒但试绑会失败"""
    for host in ("127.0.0.1", "::1"):
        try:
            socket.create_connection((host, port), timeout=0.5).close()
            return True
        except OSError:
            pass
        try:
            s = socket.socket(socket.AF_INET6 if host == "::1" else socket.AF_INET)
        except OSError:
            continue  # 该地址族不可用
        try:
            if os.name != "nt":
                s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)  # 只放行 TIME_WAIT，挡住真 LISTEN
            s.bind((host, port))
        except OSError:
            return True
        finally:
            s.close()
    return False


def alive(port):
    """台子在不在：回环 GET /api/state 有 200 应答（对方回非 HTTP 时 http.client 抛的不是 OSError，一律算没在跑）"""
    try:
        with urlopen(f"http://127.0.0.1:{port}/api/state", timeout=2) as r:
            return r.status == 200
    except Exception:
        return False


def pid_alive(pid):
    """pid 还在且是个 python 进程（Windows 用 tasklist，避免 pid 复用误杀）"""
    if os.name == "nt":
        out = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/FO", "CSV", "/NH"],
                             capture_output=True, text=True, encoding="utf-8", errors="replace").stdout
        return f'"{pid}"' in out and "python" in out.lower()
    try:
        os.kill(pid, 0); return True
    except OSError:
        return False


def port_of(wb):
    """宽松读 desk.port（只给 --stop 报孤儿用）：没有/脏值返回 0，不退出"""
    try:
        raw = (wb / "desk.port").read_text(encoding="utf-8-sig").strip()
        return int(raw) if raw.isdigit() and 1 <= int(raw) <= 65535 else 0
    except (OSError, UnicodeDecodeError):
        return 0


def _age(s, now):
    try:
        return round(now - datetime.fromisoformat(s).timestamp())
    except Exception:
        return None


def build(now):
    agents = []
    for p in sorted(WB.glob("agents/*.json")) if WB.exists() else []:
        try:
            d = json.loads(p.read_text(encoding="utf-8-sig"))
        except Exception:
            continue
        if not d.get("proto"): d["unupgraded"] = True  # 旧 JSON 显式降级，不冒充新字段（v2.5）
        d["age"] = _age(d.get("updated_at", ""), now)
        d["since"] = _age(d.get("started_at", ""), now)
        st = d.get("status", "working")
        act = st in ("working", "thinking")
        age = d["age"]
        try:
            eta = max(1, min(240, int(d.get("eta") or 0)))
        except (TypeError, ValueError):
            eta = 0
        warn_t, dead_t = (max(600, eta * 90), max(1800, eta * 150)) if eta else (600, 1800)
        if age is not None and age < 0:
            d["stale_level"] = "skew"
        elif act and age is not None and age > dead_t:
            d["stale_level"] = "dead"
        elif act and age is not None and age > warn_t:
            d["stale_level"] = "warn"
        else:
            d["stale_level"] = ""
        d["stale"] = d["stale_level"] in ("warn", "dead")
        agents.append(d)
    byid = {a.get("id"): a for a in agents}
    for a in agents:
        if a.get("status") == "blocked":
            tgt = byid.get(a.get("blocked_on"))
            if tgt and tgt.get("stale_level") in ("warn", "dead", "skew"):
                a["stale_level"] = tgt["stale_level"]
            elif (a.get("age") or 0) > 1800:
                a["stale_level"] = "warn"
            a["stale"] = a["stale_level"] in ("warn", "dead")
    agents.sort(key=lambda a: ({"blocked": 0, "working": 1, "thinking": 1, "waiting": 2, "done": 3}.get(a.get("status"), 2), a.get("age") or 0))
    bycwd = {}
    for a in agents:
        if a.get("status") == "done":
            continue
        k = (a.get("cwd") or "?").replace("\\", "/").split("/")[-1] or "?"
        bycwd.setdefault(k, []).append(a["id"])
    events = []
    ev = WB / "events.jsonl"
    if ev.exists():
        for ln in reversed(ev.read_text(encoding="utf-8", errors="replace").splitlines()[-60:]):
            try:
                e = json.loads(ln)
                e["age"] = _age(e.get("t", ""), now)
                events.append(e)
            except Exception:
                pass
    notes = []
    nd = WB / "notes"
    if nd.exists():
        for f in sorted(nd.rglob("*.md"), key=lambda f: -f.stat().st_mtime)[:12]:
            txt = f.read_text(encoding="utf-8", errors="replace")
            first = next((ln for ln in txt.splitlines() if ln.startswith("- 结论：")), "")
            notes.append({"path": f.relative_to(ROOT).as_posix(), "agent": f.stem, "age": round(now - f.stat().st_mtime),
                          "title": next((ln[3:].strip() for ln in txt.splitlines() if ln.startswith("## ")), ""),
                          "conclusion": first[5:].strip()[:140]})
    return {"agents": agents, "bycwd": bycwd, "events": events[:40], "notes": notes,
            "workspace": {"name": ROOT.name or str(ROOT), "path": ROOT.as_posix()},
            "protocol": (WB / "PROTOCOL.md").exists(),
            "counts": {"working": sum(1 for a in agents if a.get("status") in ("working", "thinking") and not a.get("stale_level") and not (a.get("handoff") or a.get("orphan"))),
                       "blocked": sum(1 for a in agents if a.get("status") == "blocked" and not (a.get("handoff") or a.get("orphan"))),
                       "waiting": sum(1 for a in agents if a.get("status") == "waiting" or a.get("handoff") or a.get("orphan")),
                       "stale": sum(1 for a in agents if a.get("stale_level") == "warn"),
                       "dead": sum(1 for a in agents if a.get("stale_level") in ("dead", "skew"))}}


class H(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype, set_cookie=""):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        if set_cookie:
            self.send_header("Set-Cookie", f"baize_desk={set_cookie}; Path=/; SameSite=Lax; HttpOnly")
        self.end_headers()
        self.wfile.write(body)

    def _supplied_token(self, u):
        q = parse_qs(u.query)
        if q.get("token"):
            return q["token"][0]
        h = self.headers.get("X-Baize-Token", "").strip()
        if h:
            return h
        c = SimpleCookie()
        try:
            c.load(self.headers.get("Cookie", ""))
        except Exception:
            return ""
        return c["baize_desk"].value if "baize_desk" in c else ""

    def do_GET(self):
        u = urlparse(self.path)
        supplied = self._supplied_token(u)
        client = self.client_address[0] if self.client_address else ""
        if not token_ok(client, supplied):
            return self._send(401, b"token required", "text/plain; charset=utf-8")
        cookie = supplied if supplied and client not in LOOPBACK + ("::1",) else ""
        if u.path == "/api/state":
            b = json.dumps({"workbench": build(time.time())}, ensure_ascii=False).encode("utf-8")
            return self._send(200, b, "application/json; charset=utf-8", cookie)
        if u.path == "/file":
            rel = unquote(parse_qs(u.query).get("path", [""])[0])
            p = (ROOT / rel).resolve()
            try:
                p.relative_to(ROOT)   # 兄弟前缀（ROOT\..\w2\x）与 .. 穿越都拒；3.8 可用
            except ValueError:
                return self._send(404, b"not found", "text/plain; charset=utf-8", cookie)
            if not p.is_file():
                return self._send(404, b"not found", "text/plain; charset=utf-8", cookie)
            ctype = {".md": "text/markdown; charset=utf-8", ".html": "text/html; charset=utf-8",
                     ".json": "application/json; charset=utf-8", ".png": "image/png", ".jpg": "image/jpeg"}.get(p.suffix, "application/octet-stream")
            return self._send(200, p.read_bytes(), ctype, cookie)
        if u.path in ("/", "/desk.html"):
            return self._send(200, (HERE / "desk.html").read_bytes(), "text/html; charset=utf-8", cookie)
        self._send(404, b"not found", "text/plain; charset=utf-8", cookie)

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    ap = argparse.ArgumentParser(prog="desk")
    ap.add_argument("--port", type=int, default=0, help="0 = 按工作区（desk.port，缺省路径哈希）")
    ap.add_argument("--host", default=None, help=f"监听地址，默认 {DEFAULT_HOST}（仅本机）；0.0.0.0 = 对外，必须带只读口令；WSL 里默认 0.0.0.0（否则宿主机打不开）")
    ap.add_argument("--workspace")
    ap.add_argument("--status", action="store_true", help="只探活：在跑 rc0，否则 rc1")
    ap.add_argument("--stop", action="store_true", help="按 desk.pid 停台子")
    ap.add_argument("--restart", action="store_true", help="停旧的（没有不算错）再启动")
    a = ap.parse_args()
    ROOT = find_root(a.workspace); WB = ROOT / ".workbench"
    pidf = WB / "desk.pid"
    host = a.host or ("0.0.0.0" if IS_WSL else DEFAULT_HOST)
    if host not in LOOPBACK + ("0.0.0.0",):
        print("--host 只认 127.0.0.1（或 localhost，默认仅本机）与 0.0.0.0（对外）：指定具体网卡时 --status/watchdog 探不到台子，会被静默降级", file=sys.stderr)
        sys.exit(2)
    NEED_TOKEN = host not in LOOPBACK
    ACCESS_TOKEN = read_or_create_token(WB) if NEED_TOKEN else read_token(WB)

    def stop():
        """只按 desk.pid 杀；杀完看端口还有没有人应答（旧版起的台子没 pid 文件，不杀，但要说）"""
        try:
            pid = int(pidf.read_text(encoding="utf-8-sig").strip())
        except (OSError, ValueError):
            pid = 0
        if pid and pid_alive(pid):
            try:
                os.kill(pid, signal.SIGTERM)
            except OSError:
                pass
            for _ in range(30):
                if not pid_alive(pid): break
                time.sleep(0.1)
            else:
                print(f"pid {pid} 3 秒没退出，没杀掉", file=sys.stderr)
        pidf.unlink(missing_ok=True)
        port = a.port or port_of(WB)
        if port and alive(port):
            print(f"端口 {port} 还有台子在应答，但 {pidf} 不是它（旧版起的或别的工作区），不杀；要停它按端口找进程", file=sys.stderr)
            return 1
        return 0

    if a.status:
        port = pick_port(WB, a.port or None)
        ok = alive(port)
        pid = pidf.read_text(encoding="utf-8-sig").strip() if ok and pidf.exists() else "?"
        if IS_WSL:
            ip = windows_reachable(port)
            if not wsl_ip():
                url, note = f"http://127.0.0.1:{port}", "（取不到 WSL IP：在 WSL 里跑 ip -4 addr show eth0 查）"
            elif ip:
                url, note = f"http://{ip}:{port}", "（WSL：Windows 用这个网址）"
            else:
                url, note = f"http://127.0.0.1:{port}", "（WSL 里绑的回环，宿主机打不开）"
        else:
            url, note = f"http://127.0.0.1:{port}", ""
        if ok and bound_host(WB) not in LOOPBACK:
            ip = wsl_ip() or "<LAN-IP>"
            url = url_with_token(f"http://{ip}:{port}", WB)
            note += "（对外台子，网址带只读口令）"
        print((f"在跑 {url} pid={pid}{note}") if ok else f"没在跑（端口 {port} 未监听）")
        sys.exit(0 if ok else 1)
    if a.stop or a.restart:
        rc = stop()
        if a.stop: sys.exit(rc)
    port = pick_port(WB, a.port or None)
    if not 1 <= port <= 65535:
        sys.exit(f"端口 {port} 超出 1–65535")
    if port_busy(port):
        sys.exit(f"端口 {port} 已被占用（desk.pid 不存在或不是它，不杀）；换端口：desk.py --port <n>，或改 {WB / 'desk.port'}")
    try:
        desk = Desk((host, port), H)
    except OSError as e:
        sys.exit(f"端口 {port} 已被占用（{e}）；换端口：desk.py --port <n>，或改 {WB / 'desk.port'}")
    pidf.write_text(str(os.getpid()), encoding="utf-8")
    (WB / "desk.host").write_text(host, encoding="utf-8")
    bind = desk.server_address[0]
    if NEED_TOKEN:
        print(f"白泽台 http://{wsl_ip() or '<LAN-IP>'}:{port}/?token={ACCESS_TOKEN}  ← 非本机浏览器用这个（只读 {ROOT}）", flush=True)
        print(f"            http://127.0.0.1:{port}  ← 本机免口令", flush=True)
        print(f"注意：非本机访问必须带 ?token=...；不带口令返回 401。口令在 .workbench/desk.token，删文件即轮换；默认局域网访问不到（除非 portproxy/镜像网络）", flush=True)
        if IS_WSL and not wsl_ip():
            print("取不到 WSL IP：在 WSL 里跑 ip -4 addr show eth0 查地址", flush=True)
    else:
        print(f"白泽台 http://127.0.0.1:{port}  （只读 {ROOT}；监听 {bind}）", flush=True)
        if IS_WSL:
            print("注意：WSL 里绑回环，Windows 宿主机访问不到；要让宿主机看请用 --host 0.0.0.0（届时必须带口令）", flush=True)
    try:
        desk.serve_forever()
    finally:
        pidf.unlink(missing_ok=True)