"""白泽台 · 便携只读工作台（stdlib，无依赖）。只读 .workbench/，唯一写入是首次启动落 desk.port。
用法：python .workbench/desk.py [--port N]  →  端口按工作区：--port > .workbench/desk.port > 路径哈希（8788–8887）
端口被别的进程占着直接报错退出，绝不叠绑。通用件：不绑定任何项目。项目增强见 PROJECT.md 与项目自有面板。"""
import argparse, hashlib, json, os, socket, sys, time
from datetime import datetime
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs, unquote

ROOT = Path(__file__).resolve().parent.parent   # 兜底：脚本所在工作区
WB = ROOT / ".workbench"
HERE = Path(__file__).resolve().parent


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
    allow_reuse_address = False  # 同地址不叠绑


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
            s.bind((host, port))
        except OSError:
            return True
        finally:
            s.close()
    return False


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
            "protocol": (WB / "PROTOCOL.md").exists(),
            "counts": {"working": sum(1 for a in agents if a.get("status") in ("working", "thinking") and not a.get("stale_level") and not (a.get("handoff") or a.get("orphan"))),
                       "blocked": sum(1 for a in agents if a.get("status") == "blocked" and not (a.get("handoff") or a.get("orphan"))),
                       "waiting": sum(1 for a in agents if a.get("status") == "waiting" or a.get("handoff") or a.get("orphan")),
                       "stale": sum(1 for a in agents if a.get("stale_level") == "warn"),
                       "dead": sum(1 for a in agents if a.get("stale_level") in ("dead", "skew"))}}


class H(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        u = urlparse(self.path)
        if u.path == "/api/state":
            b = json.dumps({"workbench": build(time.time())}, ensure_ascii=False).encode("utf-8")
            return self._send(200, b, "application/json; charset=utf-8")
        if u.path == "/file":
            rel = unquote(parse_qs(u.query).get("path", [""])[0])
            p = (ROOT / rel).resolve()
            if not str(p).startswith(str(ROOT)) or not p.is_file():
                return self._send(404, b"not found", "text/plain; charset=utf-8")
            ctype = {".md": "text/markdown; charset=utf-8", ".html": "text/html; charset=utf-8",
                     ".json": "application/json; charset=utf-8", ".png": "image/png", ".jpg": "image/jpeg"}.get(p.suffix, "application/octet-stream")
            return self._send(200, p.read_bytes(), ctype)
        if u.path in ("/", "/desk.html"):
            return self._send(200, (HERE / "desk.html").read_bytes(), "text/html; charset=utf-8")
        self._send(404, b"not found", "text/plain; charset=utf-8")

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    ap = argparse.ArgumentParser(prog="desk")
    ap.add_argument("--port", type=int, default=0, help="0 = 按工作区（desk.port，缺省路径哈希）")
    ap.add_argument("--workspace")
    a = ap.parse_args()
    ROOT = find_root(a.workspace); WB = ROOT / ".workbench"
    port = pick_port(WB, a.port or None)
    if not 1 <= port <= 65535:
        sys.exit(f"端口 {port} 超出 1–65535")
    if port_busy(port):
        sys.exit(f"端口 {port} 已被占用；换端口：desk.py --port <n>，或改 {WB / 'desk.port'}")
    try:
        desk = Desk(("0.0.0.0", port), H)
    except OSError as e:
        sys.exit(f"端口 {port} 已被占用（{e}）；换端口：desk.py --port <n>，或改 {WB / 'desk.port'}")
    print(f"白泽台 http://localhost:{port}  （只读 {WB}）", flush=True)
    desk.serve_forever()