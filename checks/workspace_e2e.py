"""End-to-end check: run the classic workspace GUI in real Edge against a sandbox copy of the demo session.

  python checks/workspace_e2e.py [--out checks/results/workspace-e2e]

Copies examples/admin-demo + templates to .sandbox/workspace-e2e (git-ignored), starts the workspace headless
(Case A: start + reuse), runs tools/js/workspace_e2e.mjs (cases B–E, G, H with real mouse/keyboard events),
stops the server and writes a summary. The real demo session is never modified. Test approvals happen only in
the sandbox, under the sandbox's test identity.
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from maplestruct import capture, workspace as W  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "checks" / "results" / "workspace-e2e"))
    x = ap.parse_args(argv)
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="ade-p081-"))
    os.environ["MAPLESTRUCT_CONFIG_HOME"], os.environ["MAPLESTRUCT_DATA_DIR"] = str(tmp / "cfg"), str(tmp / "data")
    sb = ROOT / ".sandbox" / "workspace-e2e"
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
    a = W.ensure(sdir, mode="headless", idle=600)
    b = W.ensure(sdir, mode="headless")
    case_a = {"first": a["status"], "second": b["status"], "samePid": a["pid"] == b["pid"], "launcher": pathlib.Path(a["launcher"]).name}
    try:
        p = subprocess.run([node, str(ROOT / "tools" / "js" / "workspace_e2e.mjs"), edge, a["url"], str(sdir), str(out), sys.executable,
                            str(ROOT / "scripts" / "maplestruct.py")], cwd=str(ROOT / "tools" / "js"), capture_output=True, text=True, encoding="utf-8", timeout=600)
    finally:
        stop = W.stop(sdir)
    res = json.loads((out / "e2e.json").read_text(encoding="utf-8")) if (out / "e2e.json").is_file() else {"steps": [], "errors": [p.stderr[-2000:]]}
    steps = [{"name": "A1 start then reuse (one server per session)", "status": "Passed" if case_a == {**case_a, "first": "started", "second": "reused", "samePid": True} else "Failed",
              "detail": case_a}] + res["steps"] + [{"name": "A2 stop", "status": "Passed" if stop["status"] == "stopped" else "Failed", "detail": stop}]
    summary = {"passed": sum(s["status"] == "Passed" for s in steps), "failed": sum(s["status"] == "Failed" for s in steps), "steps": steps,
               "consoleErrors": res.get("errors", []), "browser": edge, "sandbox": str(sb.relative_to(ROOT))}
    (out / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    shutil.rmtree(tmp, ignore_errors=True)
    print(json.dumps({k: v for k, v in summary.items() if k != "steps"} | {"failedSteps": [s for s in steps if s["status"] != "Passed"]}, indent=2, ensure_ascii=False))
    return 0 if summary["failed"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
