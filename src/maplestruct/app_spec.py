"""Application specification (ade.app-spec/1): everything a host AI needs to turn a confirmed design into the running
system without redesigning it. Built from the same document the builder edits and the exported application serves.

The design lock is the SHA-256 of private/design.json (the exact bytes the application renders). The renderer, themes
and layout rules are shared with the builder, so the pages, placements and styles are the design; business code goes into
functions.py and connectors, never into the layout.
"""
import hashlib
import json

from . import site
from .deployment import business, contract

SCHEMA = "ade.app-spec/1"
RULES = [
    "Do not change pages, sections, component placement, texts or styles of the confirmed design; they are rendered "
    "from private/design.json by the shared renderer. Propose visual changes in the builder instead.",
    "Implement only what a component's status asks for: needs-host → a handler in functions.py keyed by the component ID; "
    "needs-connection → bind or connect the data source with the user's authorization.",
    "Every permission is checked on the server: role visibility (roles), data changes (editRoles), workflow steps (step roles). "
    "Never rely on hiding a button.",
    "Never write passwords, API keys or connection strings into design.json, public/ files, logs or the export.",
    "Do not mark a component implemented until its acceptance criteria pass in a browser against the running application.",
]


def encoded(doc) -> bytes:
    """The exact bytes stored as private/design.json in an export (the design lock hashes these)."""
    return json.dumps(doc, ensure_ascii=False, indent=1).encode()


def design_hash(doc) -> str:
    return hashlib.sha256(encoded(doc)).hexdigest()


def _visible(o, role):
    return site.visible_to(o, role)


def permissions(doc, rep):
    """Per role: pages, components, tables read and written, workflow steps it may act on (all enforced by the server)."""
    by_id = {c["id"]: c for c in rep["components"]}
    out = {}
    for role in business.roles(doc):
        pages, comps, read, write, steps = [], [], set(), set(), []
        for p in doc.get("pages", []):
            if not _visible(p, role):
                continue
            pages.append(p["id"])
            for s in p.get("sections", []):
                if not _visible(s, role):
                    continue
                for b in s.get("blocks", []):
                    if not _visible(b, role):
                        continue
                    c = by_id[b["id"]]
                    comps.append(b["id"])
                    read.update(c["reads"])
                    if c["writes"] and business.may_edit(b.get("props", {}), {"role": role}):
                        write.update(c["writes"])
                    if b["type"] == "workflow":
                        try:
                            _, outs, info = business.graph(b["props"].get("edges", []), b["props"].get("nodes", []))
                        except ValueError:
                            continue
                        steps += [{"workflow": b["id"], "step": n, "kind": info[n]["kind"]} for n in outs  # split, merge and end run by themselves
                                  if info[n]["kind"] not in ("parallel", "merge", "end") and business.may_act(info[n], {"role": role})]
        out[role] = {"pages": pages, "components": comps, "read": sorted(read), "write": sorted(write), "workflowSteps": steps}
    return out


def workflows(doc):
    out = []
    for p, _, b in site.blocks(doc):
        if b["type"] != "workflow":
            continue
        item = {"id": b["id"], "page": p["id"], "title": b["props"].get("title", "")}
        try:
            start, outs, info = business.graph(b["props"].get("edges", []), b["props"].get("nodes", []))
            item.update(valid=True, start=start, steps=[
                {"name": n, "kind": info[n]["kind"], "assignee": info[n].get("assignee", ""), "roles": info[n].get("roles") or [],
                 "input": info[n].get("input", ""), "output": info[n].get("output", ""), "onError": info[n].get("onError", "stop"),
                 "next": [{"to": t, "label": info[n]["label"].get(t, "")} for t in outs[n]]} for n in outs],
                semantics={"task/human/agent/approval": "one exit continues; two exits = the person chooses",
                           "condition": "choose one of 2–4 labelled exits", "parallel": "all exits start together",
                           "merge": "waits until every incoming branch arrived", "agent": "completed by a person until a connector is authorized"})
        except ValueError as exc:
            item.update(valid=False, error=str(exc))
        out.append(item)
    return out


def build(doc) -> dict:
    site.check(doc)
    rep = contract.report(doc)
    by_id = {c["id"]: c for c in rep["components"]}
    tables = doc.get("data", {}).get("tables", {})
    pages = []
    for p in doc.get("pages", []):
        secs = []
        for s in p.get("sections", []):
            blocks = []
            for b in s.get("blocks", []):
                c = by_id[b["id"]]
                blocks.append({"id": b["id"], "type": b["type"], "name": b.get("name", ""), "place": b.get("place"),
                               "hiddenOn": b.get("hidden", []), "roles": b.get("roles") or [], "props": b.get("props", {}),
                               "status": c["status"], "reasons": c["reasons"], "reads": c["reads"], "writes": c["writes"],
                               "integrations": c["integrations"], "contract": contract.CONTRACTS.get(b["type"], {})})
            secs.append({"id": s["id"], "name": s.get("name", ""), "roles": s.get("roles") or [], "blocks": blocks})
        pages.append({"id": p["id"], "title": p.get("title", ""), "nav": p.get("nav", ""), "icon": p.get("icon", ""),
                      "roles": p.get("roles") or [], "hidden": bool(p.get("hidden")), "theme": p.get("theme") or doc.get("theme"),
                      "width": p.get("width", "standard"), "sections": secs})
    models = {}
    for tid, t in tables.items():
        origin = t.get("origin") or {"kind": "sample"}
        models[tid] = {"name": t.get("name", tid), "columns": t["columns"], "statuses": t.get("statuses", []), "origin": origin,
                       "designRows": len(t.get("rows", [])), "initialRows": len(t.get("rows", [])) if origin.get("seed") else 0,
                       "usedBy": sorted({c["id"] for c in rep["components"] if tid in c["reads"] or tid in c["writes"]})}
    integrations = [dict(i, component=c["id"]) for c in rep["components"] for i in c["integrations"]]
    if "usage" in tables:
        integrations.append({"kind": "usage-records", "status": "not-connected", "component": None,
                             "todo": "A metering source posts records with `python app.py usage-event` (cost_type, source, currency); "
                                     "until then usage shows nothing, never an estimate."})
    if "resources" in tables:
        integrations.append({"kind": "agent-status", "status": "not-connected", "component": None,
                             "todo": "An authorized connector reports availability with `python app.py agent-status NAME connected|error`."})
    return {
        "schema": SCHEMA, "name": doc.get("name", ""), "lang": doc.get("lang", "zh"),
        "designLock": {"sha256": design_hash(doc), "file": "private/design.json", "rules": RULES},
        "status": {"counts": rep["counts"], "legend": contract.STATUSES},
        "tokens": {"theme": doc.get("theme"), "pageThemes": {p["id"]: p["theme"] for p in doc.get("pages", []) if p.get("theme")},
                   "file": "public/themes.json", "grid": {"columns": site.COLUMNS, "rowPx": site.ROW_PX},
                   "breakpoints": site.BREAKPOINTS, "devices": list(site.DEVICES)},
        "roles": [{"id": r["id"], "name": r.get("name", ""), "home": r.get("home", "")} for r in doc.get("roles", [])],
        "permissions": permissions(doc, rep),
        "auth": {"accounts": "python app.py user NAME --role ROLE (or the first-run setup code for the administrator)",
                 "passwords": "PBKDF2-SHA256, 450 000 iterations, per-account salt",
                 "session": "HttpOnly SameSite=Strict cookie, 8 hours, Secure behind HTTPS (--origin)",
                 "serverChecks": ["role-scoped view of pages, sections, components, columns and fields",
                                  "editRoles on tables, forms and task lists", "workflow step roles", "own-records filter (ownRows)",
                                  "same-origin requests with X-App-Request header", "data revision check against concurrent edits"]},
        "pages": pages, "home": doc.get("home"),
        "data": {"store": "private/application.sqlite3 (records per table, JSON bodies)", "models": models},
        "workflows": workflows(doc),
        "integrations": integrations,
        "hostTasks": business.requirements(doc, strict=False),
    }
