"""Design session: candidates → pending change → approved versions, with locks, undo/redo, diff and rollback.

States: candidate (recommended/generated templates, never applied), pending (one proposed change, previewable),
approved (immutable versions; only the head is exported as the official design system).
Every write goes through check_locks(); a conflicting change is refused with a report and never auto-unlocked.
Undo/redo move the head between already-approved versions; rollback creates a *pending* change that must be accepted.
"""
from __future__ import annotations

import copy
import datetime
import hashlib
import json
import os
import pathlib
import threading

from . import params as P
from . import theme

SCHEMA = "ade.design-session/0.1"


class LockConflict(Exception):
    def __init__(self, conflicts):
        super().__init__("change conflicts with locked design rules: " + "; ".join(
            f"{c['lockId']} {c['scope']}.{c['param']} locked to {c['locked']!r}, change gives {c['proposed']!r}" for c in conflicts))
        self.conflicts = conflicts


class SessionError(Exception):
    pass


def _now():
    return datetime.datetime.now().replace(microsecond=0).isoformat()


def _sha(config):
    return hashlib.sha256(json.dumps(config, sort_keys=True).encode()).hexdigest()


def _log(st, action, **detail):
    st["log"].append({"at": _now(), "action": action, **detail})


def new(context: dict, paths: dict, candidates: list[dict], not_recommended=None, brand_events=None) -> dict:
    """brand_events: locked org-level preference events → permanent brand locks (global scope)."""
    brand_locks = [{"lockId": f"BRAND-{e['key']}", "scope": "global", "param": P.LEGACY.get(e["key"], e["key"]),
                    "value": P.normalize({e["key"]: e["value"]})[P.LEGACY.get(e["key"], e["key"])],
                    "reason": f"organisation brand rule ({e['eventId']}: {e.get('reason', '')})", "eventId": e["eventId"]}
                   for e in (brand_events or []) if P.LEGACY.get(e["key"], e["key"]) in P.REGISTRY]
    return {"schema": SCHEMA, "context": context, "paths": paths, "candidates": candidates,
            "notRecommended": not_recommended or [], "versions": [], "head": None, "redo": [], "pending": None,
            "locks": [], "brandLocks": brand_locks, "log": [],
            "counters": {"version": 0, "change": 0, "lock": 0, "generated": 0}}


def load(d) -> dict:
    return json.loads((pathlib.Path(d) / "session.json").read_text(encoding="utf-8"))


def save(st, d):
    pathlib.Path(d).mkdir(parents=True, exist_ok=True)
    # atomic replace (Phase 08.1): the workspace server and the CLI may both write; a reader never sees half a file
    path = pathlib.Path(d) / "session.json"
    tmp = path.with_name(f".session.{os.getpid()}.{threading.get_ident()}.tmp")
    tmp.write_text(json.dumps(st, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    for attempt in range(40):  # Windows refuses the replace while another process is reading the file: retry briefly
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            if attempt == 39:
                tmp.unlink(missing_ok=True)
                raise
            import time
            time.sleep(0.025)


def version(st, vid) -> dict:
    for v in st["versions"]:
        if v["versionId"] == vid:
            return v
    raise SessionError(f"unknown version {vid!r}")


def head_config(st) -> dict | None:
    return copy.deepcopy(version(st, st["head"])["config"]) if st["head"] else None


def resolved(config) -> dict:
    """Effective params for every scope present (+ global)."""
    out = {"global": theme.resolve(config)}
    for sc in theme.scopes(config):
        out[sc] = theme.resolve(config, sc)
    return out


# ---------------- locks ----------------
def check_locks(st, config) -> list[dict]:
    conflicts = []
    for lk in st["locks"] + st.get("brandLocks", []):
        scopes = [lk["scope"]] + ([s for s in theme.scopes(config)] if lk["scope"] == "global" else [])
        for sc in scopes:
            if sc != "global" and sc != lk["scope"] and lk["param"] not in _overrides(config, sc):
                continue
            val = theme.resolve(config, sc)[lk["param"]]
            if val != lk["value"]:
                conflicts.append({"lockId": lk["lockId"], "scope": sc, "param": lk["param"], "locked": lk["value"],
                                  "proposed": val, "reason": lk["reason"]})
    return conflicts


def _overrides(config, sc):
    kind, _, name = sc.partition(":")
    return config.get("pages" if kind == "page" else "components", {}).get(name, {})


def lock(st, scope, param, reason, by) -> dict:
    if not st["head"]:
        raise SessionError("nothing approved yet: lock elements of an approved design")
    if (e := P.check_scope(scope)) or param not in P.REGISTRY:
        raise SessionError(e or f"unknown parameter {param!r}")
    if not P.SPEC[param].get("lockable", True):
        raise SessionError(f"{param} is declared not lockable in the parameter registry")
    if any(l["scope"] == scope and l["param"] == param for l in st["locks"]):
        raise SessionError(f"{scope}.{param} is already locked")
    st["counters"]["lock"] += 1
    lk = {"lockId": f"L-{st['counters']['lock']:03d}", "scope": scope, "param": param,
          "value": theme.resolve(head_config(st), scope)[param], "reason": reason, "lockedBy": by, "lockedAt": _now(),
          "version": st["head"]}
    st["locks"].append(lk)
    _log(st, "lock", lockId=lk["lockId"], scope=scope, param=param, value=lk["value"], by=by)
    return lk


def unlock(st, lock_id, by, confirm=False) -> dict:
    if any(l["lockId"] == lock_id for l in st.get("brandLocks", [])):
        b = next(l for l in st["brandLocks"] if l["lockId"] == lock_id)
        raise SessionError(f"{lock_id} is an organisation brand rule (preference {b.get('eventId')}); it changes only when the "
                           "organisation revokes that preference, not from a project session")
    lk = next((l for l in st["locks"] if l["lockId"] == lock_id), None)
    if not lk:
        raise SessionError(f"unknown lock {lock_id!r}")
    if not confirm:
        raise SessionError(f"unlocking {lock_id} ({lk['scope']}.{lk['param']} = {lk['value']!r}, reason: {lk['reason']}) "
                           "needs explicit user confirmation (--confirm)")
    st["locks"].remove(lk)
    _log(st, "unlock", lockId=lock_id, by=by)
    return lk


# ---------------- changes ----------------
def apply_ops(config: dict, ops: list[dict]) -> dict:
    cfg = copy.deepcopy(config)
    for op in ops:
        probs = P.check_op(op)
        if probs:
            raise SessionError("; ".join(probs))
        sc, prm, val = op.get("scope", "global"), op["param"], op.get("value")
        if sc == "global":
            cfg["global"][prm] = val.lower() if P.SPEC[prm]["type"] == "color" else val
        else:
            kind, _, name = sc.partition(":")
            bucket = cfg.setdefault("pages" if kind == "page" else "components", {}).setdefault(name, {})
            if val is None:
                bucket.pop(prm, None)
            else:
                bucket[prm] = val.lower() if P.SPEC[prm]["type"] == "color" else val
            if not bucket:
                cfg["pages" if kind == "page" else "components"].pop(name)
    return cfg


def diff(a: dict | None, b: dict) -> list[dict]:
    """Parameter-level diff between two configs, per scope (explicit overrides and their effective values)."""
    out = []
    ra, rb = (resolved(a) if a else {}), resolved(b)
    for sc in ["global"] + sorted(set(rb) - {"global"} | set(ra) - {"global"}):
        va, vb = ra.get(sc, ra.get("global", {})), rb.get(sc, rb.get("global", {}))
        for k in P.REGISTRY:
            if va.get(k) != vb.get(k):
                out.append({"scope": sc, "param": k, "from": va.get(k), "to": vb.get(k)})
    if (a or {}).get("template") != b.get("template"):
        out.insert(0, {"scope": "global", "param": "template", "from": (a or {}).get("template"), "to": b.get("template")})
    if (a or {}).get("layout") != b.get("layout"):  # Phase 08.1: structured layout and decorations
        from . import layout as LY
        out += LY.summary_diff((a or {}).get("layout"), b.get("layout") or {"pages": {}})
    if (a or {}).get("site") != b.get("site"):  # Phase 08.2: the site document (pages, sections, elements, sample data)
        from . import site as SITE
        out += SITE.summary_diff((a or {}).get("site"), b.get("site"))
    return out


def _set_pending(st, kind, config, ops, source, note):
    if st["pending"]:
        raise SessionError(f"change {st['pending']['changeId']} is pending: accept or reject it first")
    conflicts = check_locks(st, config)
    if conflicts:
        _log(st, "refused", kind=kind, source=source, conflicts=conflicts)
        raise LockConflict(conflicts)
    compiled = theme.compile(config)  # raises on accessibility failure
    st["counters"]["change"] += 1
    base = head_config(st)
    st["pending"] = {"changeId": f"C-{st['counters']['change']:03d}", "kind": kind, "base": st["head"], "ops": ops,
                     "config": config, "diff": diff(base, config), "source": source, "note": note, "createdAt": _now(),
                     "contrastMin": min(r["ratio"] for r in compiled["contrast"] if r["min"] > 1)}
    _log(st, "propose", changeId=st["pending"]["changeId"], kind=kind, source=source, changes=len(st["pending"]["diff"]))
    return st["pending"]


def candidate(st, cid) -> dict:
    for c in st["candidates"]:
        if c["candidateId"] == cid:
            return c
    raise SessionError(f"unknown candidate {cid!r}")


def select(st, cid, takes=(), source="user", note="") -> dict:
    """Choose a candidate (optionally taking parameters from others) as the base design. Keeps scoped overrides."""
    from . import templates
    c = candidate(st, cid)
    params = templates.mix(c["params"], [(candidate(st, o)["params"], ks) for o, ks in takes])
    base = head_config(st) or {"pages": {}, "components": {}}
    name = cid if not takes else cid + "+" + "+".join(f"{o}({','.join(ks)})" for o, ks in takes)
    config = {"template": name, "global": params, "pages": base.get("pages", {}), "components": base.get("components", {})}
    if base.get("layout"):  # Phase 08.1: a new visual direction keeps the page structure the user arranged
        config["layout"] = base["layout"]
    if base.get("site"):  # Phase 08.2: a new theme never touches the site's content and arrangement
        config["site"] = base["site"]
    return _set_pending(st, "select", config, [{"select": cid, "take": [list(t) for t in takes]}], source, note)


def propose(st, ops, source="user", note="") -> dict:
    if not st["head"]:
        raise SessionError("select a candidate template first")
    from . import intent
    ops = intent.resolve_steps(ops, resolved(head_config(st)) | {sc: theme.resolve(head_config(st), sc)
                                                                  for sc in {o["scope"] for o in ops} if sc != "global"})
    return _set_pending(st, "change", apply_ops(head_config(st), ops), ops, source, note)


def propose_site(st, site_doc, source="user", note="") -> dict:
    """Phase 08.2: propose the site document (pages, sections, elements, sample data) as a pending change on top of the
    approved head. Validated first (structure, links, images, limits); nothing is applied until the user accepts."""
    if not st["head"]:
        raise SessionError("select and accept a design direction first; the site is built on top of it")
    from . import site as SITE
    try:
        SITE.check(site_doc)
    except SITE.SiteError as e:
        raise SessionError(f"site refused: {e}")
    config = head_config(st)
    config["site"] = copy.deepcopy(site_doc)
    if config == head_config(st):
        raise SessionError("the site is identical to the approved version: nothing to propose")
    return _set_pending(st, "site", config, [{"site": "workspace" if source != "cli" else "cli"}], source, note)


def propose_layout(st, layout, source="user", note="", ops=None) -> dict:
    """Phase 08.1: propose a structured layout (from the workspace canvas, a sketch proposal or the CLI) as a pending
    change on top of the approved head. Validated against the site's component map; nothing is applied until accepted."""
    if not st["head"]:
        raise SessionError("select and accept a design direction first; the layout is arranged on top of it")
    from . import layout as LY
    try:
        LY.check(layout)
    except LY.LayoutError as e:
        raise SessionError(f"layout refused: {e}")
    config = head_config(st)
    if ops:  # parameter edits made in the same workspace session travel in the same pending change
        from . import intent
        ops = intent.resolve_steps(ops, resolved(config) | {sc: theme.resolve(config, sc) for sc in {o.get("scope", "global") for o in ops} if sc != "global"})
        config = apply_ops(config, ops)
    if layout is None:
        config.pop("layout", None)
    else:
        config["layout"] = copy.deepcopy(layout)
    if config == head_config(st):
        raise SessionError("the layout is identical to the approved design: nothing to propose")
    return _set_pending(st, "layout", config, (ops or []) + [{"layout": "workspace" if source != "cli" else "cli"}], source, note)


def rollback(st, vid, source="user", note="") -> dict:
    target = version(st, vid)
    return _set_pending(st, "rollback", copy.deepcopy(target["config"]), [{"rollbackTo": vid}], source, note or f"rollback to {vid}")


def accept(st, by, note="", user_confirmed=True) -> dict:
    pend = st["pending"]
    if not pend:
        raise SessionError("nothing pending")
    conflicts = check_locks(st, pend["config"])  # locks may have changed since proposal
    if conflicts:
        raise LockConflict(conflicts)
    st["counters"]["version"] += 1
    v = {"versionId": f"v{st['counters']['version']}", "parent": st["head"], "status": "approved", "config": pend["config"],
         "sha256": _sha(pend["config"]), "changeId": pend["changeId"], "kind": pend["kind"], "ops": pend["ops"],
         "approvedBy": by, "userConfirmed": user_confirmed, "approvedAt": _now(), "note": note or pend.get("note", "")}
    st["versions"].append(v)
    st["head"], st["redo"], st["pending"] = v["versionId"], [], None
    _log(st, "accept", versionId=v["versionId"], changeId=pend["changeId"], by=by)
    return v


def reject(st, by, reason="", exclude_from_learning=False) -> dict:
    """Discard the pending change. The proposal itself is kept in `rejected` (history), with who/why and whether it may
    ever be used as preference evidence (Phase 03.2: a test proposal must not teach the system anything)."""
    pend = st["pending"]
    if not pend:
        raise SessionError("nothing pending")
    st["pending"] = None
    st.setdefault("rejected", []).append({**pend, "rejectedBy": by, "rejectedAt": _now(), "reason": reason,
                                          "excludeFromLearning": bool(exclude_from_learning)})
    _log(st, "reject", changeId=pend["changeId"], by=by, reason=reason, excludeFromLearning=bool(exclude_from_learning))
    return pend


def annotate(st, vid, by, decision, note="", user_confirmed=None) -> dict:
    """Append-only status record for an approved version (the version record and its hash are never edited).
    `user_confirmed` states whether the user confirmed this version as their design; None = unchanged."""
    v = version(st, vid)
    rec = {"versionId": vid, "at": _now(), "by": by, "decision": decision, "note": note}
    if user_confirmed is not None:
        rec["userConfirmed"] = bool(user_confirmed)
    st.setdefault("versionNotes", []).append(rec)
    _log(st, "annotate", versionId=vid, by=by, decision=decision)
    return {**rec, "originalApproval": {"approvedBy": v["approvedBy"], "userConfirmed": v["userConfirmed"]}}


def confirmation(st, vid) -> dict:
    """Effective confirmation status of a version: original approval + latest annotation."""
    v = version(st, vid)
    notes = [n for n in st.get("versionNotes", []) if n["versionId"] == vid]
    confirmed = next((n["userConfirmed"] for n in reversed(notes) if "userConfirmed" in n), v["userConfirmed"])
    return {"versionId": vid, "approvedBy": v["approvedBy"], "userConfirmed": confirmed,
            "latest": notes[-1] if notes else None}


def learnable_changes(st) -> list[dict]:
    """Changes that may serve as preference evidence: accepted, user-confirmed versions only. Rejected proposals are
    never positive evidence, and those marked excludeFromLearning are not evidence of any kind."""
    return [{"versionId": v["versionId"], "ops": v["ops"]} for v in st["versions"]
            if v["kind"] == "change" and confirmation(st, v["versionId"])["userConfirmed"]]


def undo(st, by) -> str:
    if st["pending"]:
        raise SessionError("resolve the pending change before undo")
    cur = version(st, st["head"]) if st["head"] else None
    if not cur or not cur["parent"]:
        raise SessionError("nothing to undo")
    prev = version(st, cur["parent"])
    if (c := check_locks(st, prev["config"])):
        raise LockConflict(c)
    st["redo"].append(cur["versionId"])
    st["head"] = prev["versionId"]
    _log(st, "undo", head=st["head"], by=by)
    return st["head"]


def redo(st, by) -> str:
    if st["pending"]:
        raise SessionError("resolve the pending change before redo")
    if not st["redo"]:
        raise SessionError("nothing to redo")
    nxt = version(st, st["redo"][-1])
    if (c := check_locks(st, nxt["config"])):
        raise LockConflict(c)
    st["redo"].pop()
    st["head"] = nxt["versionId"]
    _log(st, "redo", head=st["head"], by=by)
    return st["head"]


def verify(st) -> list[str]:
    """Approved versions are immutable: recompute hashes."""
    return [f"{v['versionId']}: config hash mismatch" for v in st["versions"] if _sha(v["config"]) != v["sha256"]]


def replace_candidates(st, candidates, not_recommended, prefs=None) -> None:
    """The template library changed: replace the candidate list (incl. generated ones). Approved versions, the pending
    change, locks and history are untouched — candidates are proposals only and never part of the official design."""
    old = [c["candidateId"] for c in st["candidates"]]
    st["candidates"], st["notRecommended"] = candidates, not_recommended
    _log(st, "recommend", previous=old, candidates=[c["candidateId"] for c in candidates], prefs=prefs or {})


def add_template(st, t: dict) -> dict:
    """Phase 08: add one library template as a candidate because the user asked to see it (Gallery "more directions").
    Brand locks apply as for recommended candidates. The candidate is a proposal only: nothing is selected or approved."""
    tid = t["templateId"]
    if any(c["candidateId"] == tid for c in st["candidates"]):
        raise SessionError(f"{tid!r} is already a candidate")
    params = P.normalize({**t["params"], **{lk["param"]: lk["value"] for lk in st.get("brandLocks", [])}})
    c = {"candidateId": tid, "templateId": tid, "name": t["name"], "rank": len(st["candidates"]) + 1, "score": None,
         "origin": "added on request", "brandAdjusted": sorted(lk["param"] for lk in st.get("brandLocks", [])), "params": params}
    st["candidates"].append(c)
    st["notRecommended"] = [n for n in st.get("notRecommended", []) if n["templateId"] != tid]
    _log(st, "add-template", candidateId=tid)
    return c


def generate(st, seed=None, brand=None) -> dict:
    from . import templates
    st["counters"]["generated"] += 1
    n = st["counters"]["generated"]
    c = templates.generate(st["candidates"], seed=(n - 1) if seed is None else seed, brand=brand, name=f"gen-{n}")
    c["rank"] = len(st["candidates"]) + 1
    st["candidates"].append(c)
    _log(st, "generate", candidateId=c["candidateId"], minDistance=c["minDistance"])
    return c
