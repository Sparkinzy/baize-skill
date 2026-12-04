"""SessionStart hook：在有 .workbench 的会话里自动 wb.py start，并把 id/token 注入会话上下文。

用法：python session_start.py <client>      # client = workbuddy | dsh；stdin 为 hook payload JSON
fail-open：任何情况 exit 0，不阻塞会话；stdout 只在登记成功时输出 Claude Code SessionStart JSON。
"""
import json
import os
import pathlib
import re
import subprocess
import sys


def find_wb(cwd):
    p = os.path.abspath(cwd)
    while True:
        wb = os.path.join(p, ".workbench", "wb.py")
        if os.path.isfile(wb):
            return wb
        parent = os.path.dirname(p)
        if parent == p:
            return None
        p = parent


def emit(context=None):
    if context:
        body = {"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": context}}
        sys.stdout.buffer.write(json.dumps(body, ensure_ascii=False).encode("utf-8"))
    sys.exit(0)


def main():
    client = sys.argv[1] if len(sys.argv) > 1 else "unknown"
    try:
        payload = json.load(sys.stdin)
    except Exception:
        payload = {}

    wb = find_wb(payload.get("cwd") or os.getcwd())
    if not wb:
        emit()  # 非白泽工作区：静默
    if payload.get("source") == "compact":
        emit()  # dsh 压缩也走 agent/created（SessionStartSource 含 compact），不能把卡重置

    sid = re.sub(r"[^0-9A-Za-z]", "", str(payload.get("session_id") or ""))[:8].lower()
    if not sid:
        emit()  # 没有 session_id 就没有稳定 id，不登记
    aid = f"{client}-hook-{sid}"
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    cmd = [sys.executable, wb, "start", "--id", aid, "--client", client, "--role", "hook",
           "--task", "开局自动登记：待 agent 首步 update 填写真实任务",
           "--noplan", "SessionStart hook 自动登记；任务由 agent 首步 update 填写",
           "--next", "首步 update --task 填写任务"]
    r = subprocess.run(cmd, capture_output=True, env=env)
    if r.returncode == 3:  # 同 id 仍活跃（恢复会话/重复触发）→ 重开一轮，旧轮进 history
        r = subprocess.run(cmd + ["--force"], capture_output=True, env=env)
    m = re.search(rb"token=([0-9a-f]{8})", r.stdout + r.stderr)
    if r.returncode != 0 or not m:
        emit()  # 登记失败不阻塞会话；agent 按 AGENTS.md Session Startup 手动 start

    token = m.group(1).decode()
    py = sys.executable.replace("\\", "/")
    wb_fwd = wb.replace("\\", "/")
    port_file = os.path.join(os.path.dirname(wb), "desk.port")  # 本工作区台子端口（无则不写死）
    desk = "台子地址见 AGENTS.md"
    if os.path.isfile(port_file):
        n = open(port_file, encoding="utf-8-sig").read().strip()
        if n.isdigit():
            url, note, running = f"http://127.0.0.1:{n}", "", True
            try:  # WSL 工作区宿主机只认 WSL IP（localhost 不转发到 WSL），复用 desk.py 的判定
                sys.path.insert(0, os.path.dirname(wb))  # .workbench 目录，desk.py 在那儿
                import desk as _desk
                running = _desk.alive(int(n))
                wbdir = pathlib.Path(wb).parent
                if _desk.bound_host(wbdir) not in _desk.LOOPBACK:
                    ip = _desk.wsl_ip() or "<LAN-IP>"
                    url, note = _desk.url_with_token(f"http://{ip}:{n}", wbdir), "（对外台子：带只读口令）"
                elif _desk.IS_WSL:
                    ip = _desk.windows_reachable(int(n))
                    if ip:
                        url, note = f"http://{ip}:{n}", "（WSL：Windows 用这个）"
                    elif not _desk.wsl_ip():
                        note = "（取不到 WSL IP：在 WSL 里跑 ip -4 addr show eth0 查）"
                    else:
                        note = "（WSL 里绑的回环，宿主机打不开）"
            except Exception:
                pass
            desk = f"台子：{url}{note}" if running else "台子没在跑（先起 desk.py，起完把网址报给用户）"
    emit(
        f"[白泽 SessionStart hook] 本会话已自动登记到白泽台：id={aid} token={token}（client={client}）。\n"
        f"在开始任何正文工作之前，第一步必须补全任务（不要再 start）：\n"
        f'{py} {wb_fwd} update --id {aid} --token {token} --task "<动词+对象+验收>" --next "<下一步>" --progress "1/N"\n'
        f"改代码/证实想法时再加 --plan <施工单>。之后按 .workbench/PROTOCOL.md 心跳（update/note/step），收尾 done。{desk}"
    )


if __name__ == "__main__":
    try:
        main()
    except Exception:
        emit()
