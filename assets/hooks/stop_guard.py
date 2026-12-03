"""Stop hook：会话要结束时，本会话的白泽卡仍 working → 阻止停止，把"先收尾"喂回模型。

用法：python stop_guard.py <client>      # stdin 为 hook payload JSON；client = workbuddy | dsh | claude-code
阻塞 = stdout JSON {"decision":"block"} + exit 2 + stderr 原因（Claude Code/WorkBuddy 认 exit 2，dsh 桥接两通道皆可）。
自限：dsh 的 stop_hook_active 恒为 false（桥接未做循环防护），故本地计数，最多阻塞 2 次，第 3 次放行并留 stopguard/<id>.json 供 audit 列出。
"""
import json
import os
import re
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


def allow(msg=None):
    if msg:
        sys.stderr.write(msg + "\n")
    sys.exit(0)


def main():
    client = sys.argv[1] if len(sys.argv) > 1 else "unknown"
    try:
        payload = json.load(sys.stdin)
    except Exception:
        payload = {}
    wb = find_wb(payload.get("cwd") or os.getcwd())
    if not wb:
        allow()  # 非白泽工作区
    sid = re.sub(r"[^0-9A-Za-z]", "", str(payload.get("session_id") or ""))[:8].lower()
    if not sid:
        allow()
    aid = f"{client}-hook-{sid}"
    root = os.path.dirname(wb)
    card = os.path.join(root, "agents", f"{aid}.json")
    if not os.path.isfile(card):
        allow()  # 本会话没登记卡：守卫只管 SessionStart hook 登记的那张
    try:
        raw = json.load(open(card, encoding="utf-8-sig"))
        status = raw.get("status")
    except (OSError, ValueError, AttributeError):
        allow()
    kids = []  # 子卡仍未收尾也算（父会话结束前须收齐，PROTOCOL §8 父子规则）
    for f in os.listdir(os.path.dirname(card)):
        if f.startswith(aid + "__") and f.endswith(".json") and not f.endswith(".lock"):
            try:
                if json.load(open(os.path.join(os.path.dirname(card), f), encoding="utf-8-sig")).get("status") in ("working", "thinking"):
                    kids.append(f[:-5].replace("__", "/"))
            except (OSError, ValueError, AttributeError):
                pass
    if status not in ("working", "thinking") and not kids:
        allow()  # done / blocked / waiting 都是合法收尾

    def save_cnt(c):
        try:
            os.makedirs(os.path.dirname(cnt_file), exist_ok=True)
            open(cnt_file, "w", encoding="utf-8").write(json.dumps(c))
            return True
        except OSError:
            return False
    cnt_file = os.path.join(root, "stopguard", f"{aid}.json")
    try:
        cnt = json.load(open(cnt_file, encoding="utf-8-sig")) if os.path.isfile(cnt_file) else {}
        if not isinstance(cnt, dict): cnt = {}
    except (OSError, ValueError):
        cnt = {}
    n = cnt.get("blocks")
    n = n if isinstance(n, int) and not isinstance(n, bool) else 0
    if cnt.get("started_at") != raw.get("started_at"):  # 卡重开（resume/新一轮）计数清零（评审 B4）
        n, cnt = 0, {"started_at": raw.get("started_at")}
    if payload.get("stop_hook_active") is True:  # Claude Code 自带循环防护：已因 Stop hook 续过一轮则放行留痕
        cnt.update(gave_up=True, by="stop_hook_active"); save_cnt(cnt)
        allow(f"[白泽 Stop 守卫] stop_hook_active=true，放行：{aid} 仍 {status}")
    if n >= 2:
        cnt.update(blocks=n, gave_up=True); save_cnt(cnt)
        allow(f"[白泽 Stop 守卫] 放行：{aid} 仍 {status}，已阻塞 2 次未收尾（audit 可见）")

    cnt["blocks"] = n + 1
    if not save_cnt(cnt):  # 计数写不进去就无法自限：放行，绝不让守卫拖死会话（评审 B1）
        allow(f"[白泽 Stop 守卫] 计数文件写不进 {cnt_file}，放行（无法自限则不阻塞）：{aid} 仍 {status}")
    who = aid + (f"（子卡仍 working：{', '.join(kids)}）" if kids else "")
    reason = (f"[白泽 Stop 守卫] 卡 {who} 还是 {status}，会话不能就这样结束。先收尾（第 {cnt['blocks']}/2 次提醒）：\n"
              f'  done：python "{wb}" done --id {aid} --token <token> --summary "<数字+对象+路径>" --artifacts "<相对路径>"\n'
              f'  或 等人：update --status waiting --reason "…" --question "…"\n'
              f'  或 等外部：update --status blocked --reason "…" --blocked-on <id>')
    sys.stdout.buffer.write(json.dumps({"decision": "block", "reason": reason}, ensure_ascii=False).encode("utf-8"))
    sys.stderr.write(reason + "\n")
    sys.exit(2)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        allow()  # 守卫自身出错绝不拖住会话
