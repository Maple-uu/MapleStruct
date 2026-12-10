"""`maplestruct design workspace …` (Phase 08.1): open / status / stop the interactive workspace, serve it, the Agent task queue,
and layout operations for agents and scripts (show / set / propose)."""
from __future__ import annotations

import json
import pathlib
import sys


def register(sub):
    w = sub.add_parser("workspace", help="interactive design workspace (GUI): open | status | stop | serve | tasks | layout")
    ws = w.add_subparsers(dest="action", required=True)
    o = ws.add_parser("open", help="start the workspace for a design session or reuse the running one")
    o.add_argument("session_dir"); o.add_argument("--mode", choices=["auto", "manual", "headless"])
    o.add_argument("--site", help="seed a new builder draft from a validated ade.site document before opening")
    o.add_argument("--focus", action="store_true", help="open the window again even if the workspace is already running")
    o.add_argument("--idle", type=int, default=3600, help="stop after this many seconds without the window (default 3600)")
    for name in ("status", "stop"):
        ws.add_parser(name).add_argument("session_dir")
    s = ws.add_parser("serve", help="run the server in the foreground (used by `open`)")
    s.add_argument("session_dir"); s.add_argument("--port", type=int, default=0); s.add_argument("--idle", type=int, default=3600)
    host = ws.add_parser("host", help="receive or answer the current project's GUI request")
    host.add_argument("session_dir")
    host.add_argument("op", choices=["next", "reply"])
    host.add_argument("--wait", type=int, default=0, help="wait up to 60 seconds for a request")
    host.add_argument("--job")
    host.add_argument("--result", help="structured answer JSON file")
    t = ws.add_parser("tasks", help="Agent task queue: list | show | claim | complete | fail | block")
    t.add_argument("session_dir"); t.add_argument("op", choices=["list", "show", "claim", "complete", "fail", "block"])
    t.add_argument("task", nargs="?"); t.add_argument("--by", default="agent"); t.add_argument("--result", help="JSON file with the result")
    t.add_argument("--reason", default="")
    ly = ws.add_parser("layout", help="layout of the approved head / draft: show | default | propose FILE")
    ly.add_argument("session_dir"); ly.add_argument("op", choices=["show", "default", "propose", "css"]); ly.add_argument("file", nargs="?")
    ly.add_argument("--note", default="")


def _out(obj, code=0):
    print(json.dumps(obj, indent=2, ensure_ascii=False))
    return code


def _gui_mode(x):
    if x.mode:
        return x.mode
    import os
    v = os.environ.get("MAPLESTRUCT_GUI", "").strip().lower()
    return v if v in ("auto", "manual", "headless") else "auto"


def _host_action(info, action, body):
    import hashlib
    import hmac
    import http.client

    token = info["token"]
    headers = {"X-ADE-Token": token, "Content-Type": "application/json",
               "X-ADE-CSRF": hmac.new(token.encode(), b"ade-workspace-csrf", hashlib.sha256).hexdigest()}
    conn = http.client.HTTPConnection("127.0.0.1", info["port"], timeout=10)
    try:
        conn.request("POST", "/api/" + action, json.dumps(body), headers)
        response = conn.getresponse()
        data = json.loads(response.read())
        if response.status != 200:
            raise ValueError(data.get("error", "workspace request failed"))
        return data
    finally:
        conn.close()


def run(x) -> int:
    from . import layout as LY
    from . import session
    from . import tasks as TQ
    from . import workspace as W
    sdir = pathlib.Path(x.session_dir)
    try:
        if x.action == "open":
            mode = _gui_mode(x)
            doc = None
            if x.site:
                from . import site as SITE
                doc = SITE.check(json.loads(pathlib.Path(x.site).read_text(encoding="utf-8-sig")))
            r = W.ensure(sdir, mode="manual" if doc and mode == "auto" else mode, focus=x.focus and not doc, idle=x.idle)
            if doc:
                _host_action(W.runtime(sdir), "seed-site", {"site": doc})
                r["mode"] = mode
                if mode == "auto" and (x.focus or r["status"] == "started"):
                    r["window"] = W.open_window(r["url"])
            return _out(r | {"note": "One workspace per design session; calling `open` again reuses it. If no window "
                                     "appeared (sandboxed host), open the url, or double-click the launcher file."})
        if x.action == "status":
            return _out(W.status(sdir))
        if x.action == "stop":
            return _out(W.stop(sdir))
        if x.action == "serve":
            from . import workspace_server as WS
            print(f"MapleStruct workspace serving {sdir.resolve()} on 127.0.0.1 (Ctrl+C to stop)", file=sys.stderr, flush=True)
            WS.serve(sdir, port=x.port, idle=x.idle)
            return 0
        if x.action == "host":
            import time
            info = W.runtime(sdir)
            if not W.alive(info, sdir):
                raise ValueError("Open this project's workspace first.")
            body = {}
            if x.op == "reply":
                if not x.job or not x.result:
                    raise ValueError("reply requires --job and --result")
                body = {"job": x.job, "result": json.loads(pathlib.Path(x.result).read_text(encoding="utf-8-sig"))}
            deadline = time.monotonic() + min(max(x.wait, 0), 60)
            while True:
                data = _host_action(info, "host-" + x.op, body)
                if x.op == "reply" or data.get("request") or time.monotonic() >= deadline:
                    return _out(data)
                time.sleep(0.5)
        if x.action == "tasks":
            if x.op == "list":
                return _out([{k: t.get(k) for k in ("taskId", "kind", "status", "page", "selection", "instruction", "sketch", "createdAt")}
                             for t in TQ.listing(sdir)])
            if not x.task:
                return _out({"error": "task id required"}, 2)
            if x.op == "show":
                t = TQ.load(sdir, x.task)
                if t.get("sketch"):
                    p = sdir / "workspace" / "sketches" / f"{t['sketch']}.json"
                    t["sketchData"] = json.loads(p.read_text(encoding="utf-8")) if p.is_file() else None
                return _out(t)
            if x.op == "claim":
                return _out(TQ.claim(sdir, x.task, x.by))
            if x.op == "complete":
                if not x.result:
                    return _out({"error": "--result FILE (JSON) required"}, 2)
                res = json.loads(pathlib.Path(x.result).read_text(encoding="utf-8"))
                t = TQ.complete(sdir, x.task, x.by, res)
                return _out({"taskId": t["taskId"], "status": t["status"], "candidates": len(t["result"]["candidates"]),
                             "next": "The workspace shows the result as a proposal; the user accepts or rejects it there."})
            if x.op in ("fail", "block"):
                return _out(TQ.fail(sdir, x.task, x.by, x.reason or "no reason given", blocked=x.op == "block"))
        if x.action == "layout":
            st = session.load(sdir)
            head = session.head_config(st) or {}
            if x.op == "show":
                return _out(head.get("layout") or {"layout": None, "note": "template composition applies (no layout yet)"})
            if x.op == "default":
                return _out(LY.default_layout())
            if x.op == "css":
                print(LY.css(head.get("layout")), end="")
                return 0
            if x.op == "propose":
                from . import cli
                lay = json.loads(pathlib.Path(x.file).read_text(encoding="utf-8"))
                before = st["head"]
                ch = session.propose_layout(st, lay, source="cli", note=x.note)
                cli._refresh(st, sdir, before)
                return _out({"pending": ch["changeId"], "diff": ch["diff"][:40],
                             "next": "Pending only. The user reviews it in the workspace and approves it there (or `session accept --by <user>`)."})
    except (session.SessionError, LY.LayoutError, TQ.TaskError, FileNotFoundError, RuntimeError, ValueError, OSError) as e:
        return _out({"error": str(e)}, 2)
    return 2
