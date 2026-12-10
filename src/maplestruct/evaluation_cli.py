"""CLI for visual evaluation, subjective review records, HTML contract checks and iteration diagnosis (Phase 05).

  maplestruct design evaluate run <job.json> <out_dir> [--fail-on-blocking]
  maplestruct design evaluate compare <before/report.json> <after/report.json>
  maplestruct design evaluate review <report.json> --page P --dimension D --by NAME --method agent-visual-judgement|human --finding TEXT
                             [--severity minor] [--suggestion TEXT] [--evidence shots/x.png] [--rating 1-5]
  maplestruct design evaluate contract <before.html> <after.html>
  maplestruct design evaluate diagnose <report.json> --session DIR [--page-scope page=scope ...] [--mapping mapping.json] [--objective-only]

A job is {origin: "file://" | "http://127.0.0.1:<port>", pages: [{name, url | file + hash, anonymous?, waitFor?}],
viewports, keyboardWidths?, login?, exceptions?, target?}. For file:// jobs a page may give `file` relative to the job file.
The full controlled iteration needs host-specific evaluate/verify hooks; see evals/visual_iteration_demo.py.
"""
import json
from pathlib import Path

from . import htmlcontract, integration, iteration, session, visual_eval as V


def register(sub):
    ev = sub.add_parser("evaluate", help="visual evaluation: run | compare | review | contract | diagnose")
    c = ev.add_subparsers(dest="stage", required=True)
    r = c.add_parser("run"); r.add_argument("job", type=Path); r.add_argument("out", type=Path)
    r.add_argument("--fail-on-blocking", action="store_true", help="exit 3 when measured/axe critical or serious issues remain")
    cp = c.add_parser("compare"); cp.add_argument("before", type=Path); cp.add_argument("after", type=Path)
    rv = c.add_parser("review"); rv.add_argument("report", type=Path)
    for name in ("page", "dimension", "by", "finding"):
        rv.add_argument("--" + name, required=True)
    rv.add_argument("--method", required=True, choices=["agent-visual-judgement", "human"])
    rv.add_argument("--severity", default="minor", choices=list(V.SEVERITIES))
    rv.add_argument("--suggestion", default=""); rv.add_argument("--evidence", default=""); rv.add_argument("--rating", type=int)
    ct = c.add_parser("contract"); ct.add_argument("before", type=Path); ct.add_argument("after", type=Path)
    dg = c.add_parser("diagnose"); dg.add_argument("report", type=Path); dg.add_argument("--session", type=Path, required=True)
    dg.add_argument("--page-scope", action="append", default=[], help="page=scope, e.g. dashboard=page:dashboard")
    dg.add_argument("--mapping", type=Path, help="target mapping with scopeOperations (delivered design operations per scope)")
    dg.add_argument("--objective-only", action="store_true")


def _job(path: Path) -> dict:
    job = json.loads(path.read_text(encoding="utf-8"))
    if job.get("origin") == "file://":
        for p in job["pages"]:
            if "file" in p:
                p["url"] = (path.parent / p.pop("file")).resolve().as_uri() + p.pop("hash", "")
    return job


def run(args):
    try:
        if args.stage == "run":
            rep = V.run(_job(args.job), args.out)
            print(json.dumps({"summary": rep["summary"], "report": str(args.out / "REPORT.md")}, indent=2, ensure_ascii=False))
            return 3 if args.fail_on_blocking and rep["summary"]["objectiveBlocking"] else 0
        if args.stage == "compare":
            read = lambda p: json.loads(p.read_text(encoding="utf-8"))
            result = V.compare(read(args.before), read(args.after))
        elif args.stage == "review":
            result = V.record_review(args.report, args.page, args.dimension, args.by, args.method, args.finding,
                                     severity=args.severity, suggestion=args.suggestion, evidence=args.evidence, rating=args.rating)
        elif args.stage == "contract":
            result = htmlcontract.check(args.before.read_text(encoding="utf-8"), args.after.read_text(encoding="utf-8"))
            print(json.dumps(result, indent=2, ensure_ascii=False))
            return 0 if result["ok"] else 2
        else:
            st = session.load(args.session)
            m = integration.mapping(args.mapping) if args.mapping else {}
            locked = {lk["param"] for lk in st["locks"] + st.get("brandLocks", [])}
            fixes, tasks = iteration.diagnose(json.loads(args.report.read_text(encoding="utf-8")), config=session.head_config(st),
                                              page_scopes=dict(p.split("=", 1) for p in args.page_scope),
                                              scope_ops=m.get("scopeOperations"), locked=locked,
                                              objective_only=session.confirmation(st, st["head"])["userConfirmed"] or args.objective_only)
            result = {"lockedParams": sorted(locked), "fixes": fixes, "tasks": tasks}
    except (ValueError, OSError, KeyError, RuntimeError, session.SessionError) as err:
        print(json.dumps({"refused": str(err)}, ensure_ascii=False))
        return 3 if type(err).__name__ == "ToolUnavailable" else 2
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0
