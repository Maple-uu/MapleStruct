"""Explicit, scoped, revocable design preferences (deterministic rules; no learning model).

Event: {eventId, action: set|revoke, scope, key, value?, revokes?, lock?, source, reason}
Scope levels, lowest → highest precedence:
  user       {"user": u}                         personal long-term taste; follows only that user
  org        {"org": o}                          organisation brand; with "lock": true it constrains every design
  project    {"org": o, "project": p}            project design rules
  page       {"org": o, ["project": p], "page": x}
  component  {"org": o, ["project": p], "component": c}
Replay in order; a revoke removes exactly the event it names. Nothing is shared across users or organisations.
Accessibility minimums are applied by the generator AFTER preferences and cannot be lowered.
"""
from __future__ import annotations

from . import params as P

_PHASE02_KEYS = {"density": {"compact", "comfortable"}, "radius": {"none", "small", "medium"},
                 "motion": {"reduced", "standard"}, "accent_hex": None, "table_zebra": {True, False},
                 "summary_layout": {"horizontal", "vertical"}}


def known_keys() -> dict:
    """Phase 02 keys + every design parameter of the LIVE registry (Phase 03.2: computed, so extensions count)."""
    keys = dict(_PHASE02_KEYS)
    for k, spec in P.REGISTRY.items():
        keys[k] = None if spec[0] == "hex" else set(spec[0])
    return keys


KNOWN_KEYS = known_keys()  # import-time snapshot kept for backward compatibility; validate() uses known_keys()
LEVELS = ("user", "org", "project", "page", "component")


def level_of(scope: dict) -> str | None:
    if "user" in scope:
        return "user" if set(scope) == {"user"} else None
    if "org" not in scope:
        return None
    if "component" in scope:
        return "component"
    if "page" in scope:
        return "page"
    return "project" if "project" in scope else "org"


def validate(events: list[dict]) -> list[str]:
    p, ids, KNOWN_KEYS = [], set(), known_keys()
    for e in events:
        eid = e.get("eventId")
        if not eid or eid in ids:
            p.append(f"missing/duplicate eventId {eid!r}")
        ids.add(eid)
        if e.get("action") not in ("set", "revoke"):
            p.append(f"{eid}: bad action")
        if e.get("action") == "set":
            k = e.get("key")
            if k not in KNOWN_KEYS:
                p.append(f"{eid}: unknown key {k!r}")
            elif KNOWN_KEYS[k] is not None and e.get("value") not in KNOWN_KEYS[k]:
                p.append(f"{eid}: bad value {e.get('value')!r} for {k}")
            elif KNOWN_KEYS[k] is None and P.check_value("accent", e.get("value")):
                p.append(f"{eid}: bad colour {e.get('value')!r} for {k}")
            s = e.get("scope") or {}
            if not (s.get("org") or s.get("user")):
                p.append(f"{eid}: scope.org or scope.user required (no global preferences)")
            elif level_of(s) is None:
                p.append(f"{eid}: user-level preferences cannot also carry org/project/page scope")
            if e.get("lock") and level_of(s) != "org":
                p.append(f"{eid}: only organisation-level (brand) preferences can be locked")
        if e.get("action") == "revoke" and e.get("revokes") not in ids:
            p.append(f"{eid}: revokes unknown or later event {e.get('revokes')!r}")
    return p


def _matches(s: dict, lvl: str, org, page, user, project, component) -> bool:
    if lvl == "user":
        return user is not None and s["user"] == user
    if s.get("org") != org:
        return False
    if "project" in s and s["project"] != project:
        return False
    if lvl == "page":
        return s["page"] == page
    if lvl == "component":
        return s["component"] == component
    return True


def effective(events: list[dict], org: str, page: str | None = None, *, user: str | None = None,
              project: str | None = None, component: str | None = None) -> dict:
    """Effective preferences for a context. Higher levels override lower ones; unrelated users/orgs never match."""
    revoked = {e["revokes"] for e in events if e.get("action") == "revoke"}
    out, provenance = {}, {}
    for lvl in LEVELS:
        for e in events:
            if e.get("action") != "set" or e["eventId"] in revoked:
                continue
            s = e.get("scope") or {}
            if level_of(s) != lvl or not _matches(s, lvl, org, page, user, project, component):
                continue
            out[e["key"]] = e["value"]
            provenance[e["key"]] = e["eventId"]
    return {"values": out, "provenance": provenance}


def brand_events(events: list[dict], org: str) -> list[dict]:
    """Locked organisation-level preference events (brand constraints) for org, latest per key."""
    revoked = {e["revokes"] for e in events if e.get("action") == "revoke"}
    latest = {}
    for e in events:
        if (e.get("action") == "set" and e.get("lock") and e["eventId"] not in revoked
                and level_of(e.get("scope") or {}) == "org" and e["scope"]["org"] == org):
            latest[e["key"]] = e
    return list(latest.values())


def brand(events: list[dict], org: str) -> dict:
    return {e["key"]: e["value"] for e in brand_events(events, org)}


def events_for(ops: list[dict], level: str, ctx: dict, start: int, source: str, reason: str) -> list[dict]:
    """Turn accepted change operations into preference events at the requested persistence level."""
    out = []
    for i, op in enumerate(o for o in ops if o.get("value") is not None):
        scope_kind, _, name = op["scope"].partition(":")
        if level == "user":
            s = {"user": ctx["user"]}
        elif level == "org":
            s = {"org": ctx["org"]}
        else:
            s = {"org": ctx["org"], "project": ctx["project"]}
            if scope_kind in ("page", "component"):
                s[scope_kind] = name
        out.append({"eventId": f"P-{start + i:03d}", "action": "set", "scope": s, "key": op["param"], "value": op["value"],
                    "source": source, "reason": reason})
    return out
