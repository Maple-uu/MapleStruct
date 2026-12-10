"""Agent task queue (Phase 08.1): work the workspace GUI cannot do locally, handed to the host Agent.

There is no verified, supported way for a browser page to push a message into a running Claude Code or Codex CLI
session, so the GUI never pretends one exists. A task is a JSON file in ``<session>/workspace/tasks/``. The Agent
reads it when the user asks it to (``maplestruct design workspace tasks <session> list``), claims it, and completes it with
a result that MapleStruct validates (decorations / SVG / layout / implementation plan). The GUI only shows the real state:
pending (waiting for an Agent), processing (claimed), completed, failed or blocked.
"""
from __future__ import annotations

import datetime
import json
import os
import pathlib
import re

from . import layout as LY

SCHEMA = "ade.agent-task/0.1"
STATES = ("pending", "processing", "completed", "failed", "blocked")
KINDS = ("sketch-decoration", "sketch-component", "sketch-layout", "redesign", "instruction")
RESULT_KINDS = ("decorations", "svg", "layout", "plan")
TASK_RE = re.compile(r"^T-\d{3,6}$")


class TaskError(ValueError):
    pass


def _now():
    return datetime.datetime.now().replace(microsecond=0).isoformat()


def tdir(sdir) -> pathlib.Path:
    return pathlib.Path(sdir) / "workspace" / "tasks"


def _write(path: pathlib.Path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(f".{os.getpid()}.tmp")
    tmp.write_text(json.dumps(obj, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def load(sdir, tid) -> dict:
    if not TASK_RE.match(tid or ""):
        raise TaskError(f"task id {tid!r} must look like T-001")
    p = tdir(sdir) / f"{tid}.json"
    if not p.is_file():
        raise TaskError(f"unknown task {tid}")
    return json.loads(p.read_text(encoding="utf-8"))


def listing(sdir) -> list[dict]:
    d = tdir(sdir)
    out = []
    for p in sorted(d.glob("T-*.json")) if d.is_dir() else []:
        try:
            out.append(json.loads(p.read_text(encoding="utf-8")))
        except (OSError, json.JSONDecodeError):
            continue
    return out


def create(sdir, *, kind, project, page, selection, version, instruction, sketch=None, screenshot=None, protected=None,
           expected=None) -> dict:
    if kind not in KINDS:
        raise TaskError(f"kind must be one of {KINDS}")
    if not isinstance(instruction, str) or len(instruction) > 4000:
        raise TaskError("instruction: text up to 4000 characters")
    if not (isinstance(selection, list) and len(selection) <= 50 and all(isinstance(s, str) and LY.ID_RE.match(s) for s in selection)):
        raise TaskError("selection: up to 50 component ids")
    if sketch is not None and not re.match(r"^S-\d{3,6}$", sketch):
        raise TaskError("sketch must be a sketch id like S-001")
    existing = [int(p.stem[2:]) for p in tdir(sdir).glob("T-*.json")] if tdir(sdir).is_dir() else []
    tid = f"T-{(max(existing) + 1 if existing else 1):03d}"
    t = {"schema": SCHEMA, "taskId": tid, "kind": kind, "project": project, "page": page, "selection": selection,
         "designVersion": version, "instruction": instruction, "sketch": sketch, "screenshot": screenshot,
         "protected": protected or ["business content and data", "behaviour of controls", "approved versions (agents propose; the user approves)",
                                    "design locks"],
         "expectedOutput": expected or {"sketch-decoration": "decorations or svg (validated; becomes a proposal)",
                                        "sketch-layout": "layout for the page (validated; becomes a proposal)",
                                        "sketch-component": "plan (implementation proposal) and/or decorations",
                                        "redesign": "plan or layout", "instruction": "plan, layout or decorations"}[kind],
         "status": "pending", "createdAt": _now(), "history": [{"at": _now(), "status": "pending", "by": "workspace GUI"}],
         "claimedBy": None, "result": None, "error": None}
    _write(tdir(sdir) / f"{tid}.json", t)
    return t


def _set(sdir, tid, status, by, **extra) -> dict:
    t = load(sdir, tid)
    allowed = {"processing": ("pending", "blocked"), "completed": ("processing",), "failed": ("pending", "processing"),
               "blocked": ("pending", "processing"), "pending": ("failed", "blocked")}[status]
    if t["status"] not in allowed:
        raise TaskError(f"{tid} is {t['status']}; cannot move to {status}")
    t.update(extra)
    t["status"] = status
    t["history"].append({"at": _now(), "status": status, "by": by})
    _write(tdir(sdir) / f"{tid}.json", t)
    return t


def claim(sdir, tid, by):
    return _set(sdir, tid, "processing", by, claimedBy=by)


def fail(sdir, tid, by, reason, blocked=False):
    return _set(sdir, tid, "blocked" if blocked else "failed", by, error=str(reason)[:2000])


def check_result(task, result) -> dict:
    """Validate an Agent result and normalise it to {kind, candidates:[...], plan?}. Raises TaskError."""
    if not isinstance(result, dict) or result.get("kind") not in RESULT_KINDS:
        raise TaskError(f"result must be {{kind: {'|'.join(RESULT_KINDS)}, ...}}")
    k = result["kind"]
    out = {"kind": k, "summary": str(result.get("summary", ""))[:2000], "candidates": []}
    try:
        if k == "decorations":
            decs = result.get("decorations")
            if not isinstance(decs, list) or not 1 <= len(decs) <= 6:
                raise TaskError("decorations: 1…6 candidate decorations")
            for d in decs:
                probs = LY.validate_decoration(d)
                if probs:
                    raise TaskError("; ".join(probs[:4]))
                out["candidates"].append({"label": d.get("name", d["id"]), "decoration": d})
        elif k == "svg":
            svgs = result.get("svg")
            svgs = [svgs] if isinstance(svgs, str) else svgs
            if not isinstance(svgs, list) or not 1 <= len(svgs) <= 6:
                raise TaskError("svg: one SVG text or a list of up to 6")
            anchor = result.get("anchor") or (task.get("selection") or [None])[0]
            for i, s in enumerate(svgs):
                d = LY.sanitize_svg(s, dec_id=f"agent-{task['taskId'].lower()}-{i + 1}", anchor=anchor, box=result.get("box"))
                d["source"] = {"method": "agent", "taskId": task["taskId"], "sketchId": task.get("sketch")}
                out["candidates"].append({"label": f"Agent SVG {i + 1}", "decoration": d})
        elif k == "layout":
            lay = {"schema": LY.SCHEMA, "pages": {task["page"]: result.get("layout")}}
            LY.check(lay)
            out["candidates"].append({"label": result.get("label", "Agent layout"), "layout": result["layout"], "page": task["page"]})
        else:
            if not isinstance(result.get("plan"), str) or not result["plan"].strip() or len(result["plan"]) > 20000:
                raise TaskError("plan: non-empty text up to 20000 characters")
            out["plan"] = result["plan"]
    except LY.LayoutError as e:
        raise TaskError(str(e))
    return out


def complete(sdir, tid, by, result) -> dict:
    t = load(sdir, tid)
    norm = check_result(t, result)
    return _set(sdir, tid, "completed", by, result=norm)
