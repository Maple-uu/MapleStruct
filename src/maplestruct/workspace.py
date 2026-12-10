"""Workspace launcher (Phase 08.1): one GUI server per design session, reused across Agent calls.

``ensure`` checks the runtime file + a ping that must answer with this session's id; only if no live server exists
does it start one (a detached `maplestruct design workspace serve` process). The browser window is opened only when a server
is started (or when asked with ``focus``), so repeated Skill calls never pile up windows. Modes: auto (start + open),
manual (start, print the link), headless (start, never open a browser). Install, uninstall, version and other
background commands never call this.
"""
from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys
import time
import urllib.request

from . import workspace_server as WS

MAPLESTRUCT_PY = pathlib.Path(__file__).resolve().parents[2] / "scripts" / "maplestruct.py"
MODES = ("auto", "manual", "headless")
_DETACHED = []  # the server outlives this call by design; keeping the handle avoids a ResourceWarning


def runtime(sdir) -> dict | None:
    try:
        return json.loads(WS.runtime_path(sdir).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def alive(info, sdir) -> bool:
    if not info or not isinstance(info.get("port"), int):
        return False
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(
                f"http://127.0.0.1:{info['port']}/api/ping", timeout=1.5) as r:
            d = json.loads(r.read())
        return d.get("app") == "ade-workspace" and d.get("session") == WS.session_id(sdir)
    except (OSError, ValueError):
        return False


def login_url(info) -> str:
    return f"http://127.0.0.1:{info['port']}/?t={info['token']}"


def open_window(url, browser=None) -> str:
    """App-style window in Edge/Chrome when available (no tabs or address bar), else the default browser."""
    from . import capture
    exe = browser or capture.find_browser()
    if exe:
        subprocess.Popen([exe, f"--app={url}", "--new-window"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         close_fds=True)
        return "app-window"
    import webbrowser
    webbrowser.open(url)
    return "default-browser"


def launcher(sdir) -> pathlib.Path:
    """One-click fallback next to the session: double-click to (re)open the workspace."""
    sdir = pathlib.Path(sdir).resolve()
    w = sdir / "workspace"
    w.mkdir(parents=True, exist_ok=True)
    if os.name == "nt":
        p = w / "Open MapleStruct.cmd"
        p.write_text(f'@echo off\r\n"{sys.executable}" "{MAPLESTRUCT_PY}" design workspace open "{sdir}" --focus\r\n', encoding="utf-8")
    else:
        p = w / "open-ade-workspace.sh"
        p.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{MAPLESTRUCT_PY}" design workspace open "{sdir}" --focus\n', encoding="utf-8")
        p.chmod(0o755)
    return p


def ensure(sdir, mode="auto", focus=False, idle=3600, timeout=15.0) -> dict:
    sdir = pathlib.Path(sdir).resolve()
    if mode not in MODES:
        raise ValueError(f"mode must be one of {MODES}")
    if not (sdir / "session.json").is_file():
        raise FileNotFoundError(f"{sdir} is not a design session (no session.json)")
    info = runtime(sdir)
    started = False
    if not alive(info, sdir):
        log = sdir / "workspace" / "server.log"
        log.parent.mkdir(parents=True, exist_ok=True)
        stale = WS.runtime_path(sdir)
        stale.unlink(missing_ok=True)
        flags = 0
        if os.name == "nt":
            flags = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS | subprocess.CREATE_NO_WINDOW
        with open(log, "ab") as fh:
            _DETACHED.append(subprocess.Popen([sys.executable, str(MAPLESTRUCT_PY), "design", "workspace", "serve", str(sdir), "--idle", str(idle)],
                             stdout=fh, stderr=fh, stdin=subprocess.DEVNULL, creationflags=flags, close_fds=True,
                             start_new_session=os.name != "nt", cwd=str(sdir)))
        t0 = time.time()
        while time.time() - t0 < timeout:
            info = runtime(sdir)
            if alive(info, sdir):
                break
            time.sleep(0.15)
        else:
            tail = log.read_text(encoding="utf-8", errors="replace")[-1500:] if log.is_file() else ""
            raise RuntimeError(f"the workspace server did not start within {timeout:.0f}s. Log: {tail}")
        started = True
    url = login_url(info)
    opened = None
    if mode == "auto" and (started or focus):
        opened = open_window(url)
    return {"status": "started" if started else "reused", "mode": mode, "url": url, "port": info["port"], "pid": info["pid"],
            "window": opened or ("not opened (headless)" if mode == "headless" else "not opened: already running (use --focus to open it again)"
                                 if not started and mode == "auto" else "open the url"),
            "launcher": str(launcher(sdir)), "refresh": "the open window refreshes itself when the design changes"}


def stop(sdir) -> dict:
    sdir = pathlib.Path(sdir).resolve()
    info = runtime(sdir)
    if not alive(info, sdir):
        WS.runtime_path(sdir).unlink(missing_ok=True)
        return {"status": "not running"}
    req = urllib.request.Request(f"http://127.0.0.1:{info['port']}/api/shutdown", data=b"{}", method="POST",
                                 headers={"X-ADE-Token": info["token"], "Content-Type": "application/json"})
    urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=3).read()
    for _ in range(40):
        if not alive(info, sdir):
            return {"status": "stopped", "port": info["port"]}
        time.sleep(0.1)
    return {"status": "stop requested", "port": info["port"]}


def status(sdir) -> dict:
    info = runtime(sdir)
    ok = alive(info, sdir)
    return {"running": ok, **({"url": login_url(info), "port": info["port"], "pid": info["pid"], "startedAt": info.get("startedAt")} if ok else {})}
