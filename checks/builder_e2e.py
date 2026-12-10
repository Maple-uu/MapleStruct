"""End-to-end check: run the system builder in real Edge against a sandbox copy of the demo session.

  python checks/builder_e2e.py [--out checks/results/builder-e2e]

Copies examples/admin-demo + templates to .sandbox/builder-e2e (git-ignored), starts the workspace headless, runs
tools/js/site_builder_e2e.mjs (scenarios A, B, C, E plus grid dragging, try mode, crash recovery, 409, propose/approve
and a 100-element drag) with real mouse and keyboard events, stops the server and writes a summary. The real demo
session is never modified; the test approval happens only in the sandbox.
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import shutil
import struct
import subprocess
import sys
import tempfile
import zlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from maplestruct import capture, workspace as W  # noqa: E402


def png(path: pathlib.Path, w=96, h=64):
    """A small synthetic PNG (a blue-to-green gradient) for the upload test."""
    rows = b"".join(b"\x00" + b"".join(bytes((40, 90 + y * 2, 200 - x)) for x in range(w)) for y in range(h))

    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "checks" / "results" / "builder-e2e"))
    ap.add_argument("--env-key", action="store_true", help="test the environment-variable credential path with a synthetic key")
    x = ap.parse_args(argv)
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="ade-p082-"))
    os.environ["MAPLESTRUCT_CONFIG_HOME"], os.environ["MAPLESTRUCT_DATA_DIR"] = str(tmp / "cfg"), str(tmp / "data")
    os.environ["MAPLESTRUCT_AI_CLI"] = str(ROOT / "tests" / "fixtures" / "fake_claude_cli.py")  # AI assistant steps use a local stand-in: no network, no cost
    os.environ["MAPLESTRUCT_CODEX_CLI"] = str(ROOT / "tests" / "fixtures" / "fake_codex_cli.py")
    sys.path.insert(0, str(ROOT / "tests" / "fixtures"))
    import fake_model_server as FMS  # a local OpenAI-compatible stand-in for the “any model” steps (127.0.0.1, no cost)
    if x.env_key:
        os.environ["MAPLESTRUCT_FIXTURE_KEY"] = FMS.KEY
    model_srv, model_url = FMS.start()
    sb = ROOT / ".sandbox" / "builder-e2e"
    if sb.exists():
        shutil.rmtree(sb)
    shutil.copytree(ROOT / "examples" / "admin-demo", sb / "examples" / "admin-demo", ignore=shutil.ignore_patterns("workspace", "*.png"))
    shutil.copytree(ROOT / "templates", sb / "templates")
    sdir = sb / "examples" / "admin-demo" / "design-session"
    out = pathlib.Path(x.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    node, edge = capture.find_node(), capture.find_browser()
    if not node or not edge or not (ROOT / "tools" / "js" / "node_modules" / "playwright-core").is_dir():
        print(json.dumps({"status": "Blocked", "reason": "needs Node, Edge/Chrome and tools/js/node_modules"}))
        return 3
    (out / "e2e.json").unlink(missing_ok=True)  # never report a previous run's result
    pic = tmp / "picture.png"
    png(pic)
    a = W.ensure(sdir, mode="headless", idle=900)
    try:
        p = subprocess.run([node, str(ROOT / "tools" / "js" / "site_builder_e2e.mjs"), edge, a["url"], str(out), str(pic), model_url, FMS.KEY, "env" if x.env_key else "typed"],
                           cwd=str(ROOT / "tools" / "js"), capture_output=True, text=True, encoding="utf-8", timeout=900)
    finally:
        W.stop(sdir)
        model_srv.shutdown()
        model_srv.server_close()
    res = json.loads((out / "e2e.json").read_text(encoding="utf-8")) if (out / "e2e.json").is_file() else {"steps": [], "errors": [p.stderr[-2000:]]}
    steps = res["steps"]
    summary = {"passed": sum(s["status"] == "Passed" for s in steps), "failed": sum(s["status"] == "Failed" for s in steps), "steps": steps,
               "consoleErrors": res.get("errors", []), "metrics": res.get("metrics", {}), "browser": edge, "sandbox": str(sb.relative_to(ROOT))}
    (out / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    shutil.rmtree(tmp, ignore_errors=True)
    print(json.dumps({k: v for k, v in summary.items() if k != "steps"} | {"failedSteps": [s for s in steps if s["status"] != "Passed"]}, indent=2, ensure_ascii=False))
    return 0 if summary["failed"] == 0 and not summary["consoleErrors"] else 1


if __name__ == "__main__":
    sys.exit(main())
