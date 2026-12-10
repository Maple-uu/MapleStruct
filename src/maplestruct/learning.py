"""Preference learning and resolution (Phase 06, D-068): deterministic, explainable, revocable. No model training.

INPUT   eligible events of ONE feedback store (one user, one data class; see feedback.py governance).
OUTPUT  ade.preference-profile/1 — items {param, scope, kind explicit|inferred, polarity like|dislike, value, confidence,
        status, support, events, lastUpdated} + template signals + excluded events (audit) + suggestions.

Rules (all constants below are reported in the profile so the numbers can be checked):
 1. Explicit statements (preference-stated / -corrected) are taken as said: confidence 1, latest wins per scope+parameter.
 2. Observed evidence (eligible events only), weight w per (scope, parameter, value):
      proposal-accepted (aesthetic, user-confirmed design)           +1.0 per changed parameter
      template-selected, reasons given ("I chose it for its layout")  +1.0 per reason parameter, nothing for the others
                                                                      (the user said what mattered)
      template-selected, no reason                                    +0.5 × d per structural parameter, d = share of the
                                                                      compared alternatives that differ (0 if none shown)
      template-favorited                                              0.6 × the selected weights
      template-rejected / proposal-rejected with reasons              −1.0 per reason parameter (on the rejected value)
      rejections without reasons                                      no parameter evidence (template-level signal only)
    Only parameters with visual weight ≥ 1 (composition, theme, navigation, containers, headings, buttons, type, radius…)
    receive "no reason" evidence: an overall choice says little about accent hue or icon stroke.
 3. Recency: w × 0.5^(age_days / 180).
 4. Per scope+parameter: pos(v), neg(v); best like = argmax pos−neg > 0.
      confidence = agreement × (1 − e^(−pos/2)),  agreement = pos(best) / (Σ pos + neg(best))
    status: weak < 0.40 ≤ tentative < 0.70 ≤ established; tentative needs ≥ 2 supporting events, established ≥ 3
    (otherwise capped just below the threshold). Weak items are reported but never used. One choice is therefore never
    more than weak. Dislikes use the same formula on the negative mass.
 5. Revocation: refs.revokes drops one event; refs.item drops all evidence and statements for that scope+parameter up to
    the revocation (later feedback counts again). Deleted events are gone from the store.
Resolution for a context (effective):
    explicit beats inferred at every level; among explicit values the most specific scope wins
    (user < context < organisation default < project < page/component; a personal statement wins a tie with an
    organisation default); inferred values (tentative+) fill only parameters nobody stated, most specific first;
    organisation brand locks and Design Locks override everything and are reported as conflicts;
    accessibility minimums are enforced later by the generator and cannot be lowered by any preference.
Isolation: inferred items are bound to the organisation they were observed in (unless the profile's crossOrg setting
is on); project/page/component items apply only there; the profile never contains other users' events.
"""
from __future__ import annotations

import datetime
import json
import math

from . import params as P
from . import preferences

SCHEMA = "ade.preference-profile/1"
HALF_LIFE_DAYS = 180.0
MASS_SCALE = 2.0
TENTATIVE, ESTABLISHED = 0.40, 0.70
MIN_SUPPORT = {"tentative": 2, "established": 3}
WEIGHTS = {"accepted": 1.0, "reason": 1.0, "distinct": 0.5, "favorite": 0.6, "rejected-reason": -1.0}
STRUCTURAL = tuple(k for k in P.REGISTRY if P.VISUAL_WEIGHT.get(k, 0) >= 1)
RANK = {"user": 0, "context": 1, "org": 2, "project": 3, "page": 4, "component": 4}


def _dt(s):
    return datetime.datetime.fromisoformat(s)


def _scope(level, subject, *, explicit):
    s = {"level": level}
    if level == "context":
        s["context"] = subject["context"]
    if level in ("project", "page", "component"):
        s |= {"org": subject["org"], "project": subject["project"]}
    if level in ("page", "component"):
        s[level] = subject[level]
    if not explicit and level in ("user", "context"):
        s["org"] = subject["org"]                     # observed taste is bound to the organisation it was seen in
    return s


def _key(scope, param):
    return json.dumps([scope, param], sort_keys=True)


def _op_scope(op, subject, default_scope):
    kind, _, name = (op.get("scope") or "global").partition(":")
    if kind in ("page", "component") and subject.get("project"):
        return _scope(kind, subject | {kind: name}, explicit=False)
    return default_scope


def _evidence(e, library):
    """[(scope, param, value, weight)] and template signals for one eligible observed event."""
    t, tg, subj = e["type"], e.get("target") or {}, e["subject"]
    scope = _scope(e["appliesTo"], subj, explicit=False)
    out, signals = [], []
    if t == "proposal-accepted" and e.get("param"):
        out.append((_op_scope({"scope": e.get("opScope")}, subj, scope), e["param"], e.get("value"), WEIGHTS["accepted"]))
    elif t in ("template-selected", "template-favorited", "template-rejected"):
        tpl = library.get(tg["templateId"])
        if tpl is None:
            return out, [(scope, tg["templateId"], "unknown-template")]
        mine = P.normalize(tpl)
        reasons = set(e.get("reasonParams") or [])
        if t == "template-rejected":
            out += [(scope, k, mine[k], WEIGHTS["rejected-reason"]) for k in sorted(reasons)]
            signals.append((scope, tg["templateId"], "dislike"))
        else:
            factor = WEIGHTS["favorite"] if t == "template-favorited" else 1.0
            alts = [P.normalize(library[c]) for c in tg.get("compared") or [] if c in library and c != tg["templateId"]]
            for k in STRUCTURAL:
                if k in reasons:
                    w = WEIGHTS["reason"]
                elif reasons:
                    w = 0.0                     # reasons given: other parameters were not what the user chose it for
                elif alts:
                    w = WEIGHTS["distinct"] * sum(a[k] != mine[k] for a in alts) / len(alts)
                else:
                    w = 0.0
                if w > 0:
                    out.append((scope, k, mine[k], factor * w))
            for k in sorted(reasons - set(STRUCTURAL)):
                out.append((scope, k, mine[k], factor * WEIGHTS["reason"]))
            if t == "template-favorited":
                signals.append((scope, tg["templateId"], "favorite"))
    elif t == "proposal-rejected" and e.get("reasonParams") and e.get("param"):
        out += [(scope, e["param"], e.get("value"), WEIGHTS["rejected-reason"])]
    return out, signals


def _status(conf, support):
    if conf >= ESTABLISHED and support >= MIN_SUPPORT["established"]:
        return "established", conf
    if conf >= TENTATIVE and support >= MIN_SUPPORT["tentative"]:
        return "tentative", min(conf, ESTABLISHED - 0.01) if support < MIN_SUPPORT["established"] else conf
    return "weak", min(conf, TENTATIVE - 0.01)


def profile(store: dict, library: dict, *, now: str | None = None) -> dict:
    """library: templateId/candidateId → params (templates and session candidates the feedback refers to)."""
    now_dt = _dt(now) if now else datetime.datetime.now().replace(microsecond=0)
    events = sorted(store["events"], key=lambda e: (e["at"], e["eventId"]))
    learning_on = store["settings"]["learning"] == "on"
    revoked_ids, item_cuts = set(), {}
    for e in events:
        if e["type"] in ("preference-revoked", "preference-corrected") and e["learning"]["eligible"]:
            refs = e.get("refs") or {}
            if refs.get("revokes"):
                revoked_ids.add(refs["revokes"])
            if refs.get("corrects"):
                revoked_ids.add(refs["corrects"])
            if refs.get("item"):
                item_cuts[_key(refs["item"]["scope"], refs["item"]["param"])] = e["at"]
    cut = lambda scope, param, at: at <= item_cuts.get(_key(scope, param), "")  # noqa: E731
    explicit, evidence, signals, excluded = {}, {}, {}, []
    for e in events:
        if not e["learning"]["eligible"]:
            excluded.append({"eventId": e["eventId"], "type": e["type"], "category": e["learning"]["category"], "rules": e["learning"]["rules"]})
            continue
        if e["eventId"] in revoked_ids or e["type"] == "preference-revoked":
            continue
        if e["type"] in ("preference-stated", "preference-corrected"):
            if e["type"] == "preference-corrected" and (e.get("refs") or {}).get("item"):
                scope = e["refs"]["item"]["scope"]
            else:
                scope = _scope(e["appliesTo"], e["subject"], explicit=True)
            k = _key(scope, e["param"])
            it = explicit.setdefault(k, {"param": e["param"], "scope": scope, "value": None, "avoid": [], "events": []})
            if e.get("polarity", "like") == "like":
                it["value"] = e["value"]
                it["avoid"] = [v for v in it["avoid"] if v != e["value"]]
            else:
                it["avoid"] = sorted(set(it["avoid"]) | {e["value"]}, key=str)
                it["value"] = None if it["value"] == e["value"] else it["value"]
            it["events"].append(e["eventId"])
            it["lastUpdated"] = e["at"]
            continue
        if not learning_on:
            continue
        ev, sig = _evidence(e, library)
        age = max(0.0, (now_dt - _dt(e["at"])).total_seconds() / 86400)
        decay = 0.5 ** (age / HALF_LIFE_DAYS)
        for scope, param, value, w in ev:
            if cut(scope, param, e["at"]):
                continue
            slot = evidence.setdefault(_key(scope, param), {"param": param, "scope": scope, "values": {}})
            v = slot["values"].setdefault(json.dumps(value), {"pos": 0.0, "neg": 0.0, "events": set(), "last": e["at"]})
            v["pos" if w > 0 else "neg"] += abs(w) * decay
            v["events"].add(e["eventId"])
            v["last"] = max(v["last"], e["at"])
        for scope, tid, kind in sig:
            signals.setdefault((json.dumps(scope, sort_keys=True), tid), []).append((kind, e["eventId"], e["at"]))
    items = []
    for it in explicit.values():
        if cut(it["scope"], it["param"], it["lastUpdated"]) and not any(it["lastUpdated"] > c for c in [item_cuts.get(_key(it["scope"], it["param"]), "")]):
            continue
        base = {"param": it["param"], "scope": it["scope"], "kind": "explicit", "confidence": 1.0, "status": "explicit",
                "support": len(it["events"]), "events": it["events"], "lastUpdated": it["lastUpdated"],
                "category": "explicit-preference", "contextual": it["scope"]["level"] != "user"}
        if it["value"] is not None:
            items.append(base | {"polarity": "like", "value": it["value"]})
        items += [base | {"polarity": "dislike", "value": v} for v in it["avoid"]]
    for slot in evidence.values():
        vals = {json.loads(k): v for k, v in slot["values"].items()}
        pos_total = sum(v["pos"] for v in vals.values())
        base = {"param": slot["param"], "scope": slot["scope"], "kind": "inferred", "category": "observed-preference",
                "contextual": slot["scope"]["level"] != "user"}
        best = max(vals, key=lambda x: (vals[x]["pos"] - vals[x]["neg"], str(x)), default=None)
        if best is not None and vals[best]["pos"] - vals[best]["neg"] > 0:
            v = vals[best]
            raw = v["pos"] / (pos_total + v["neg"]) * (1 - math.exp(-v["pos"] / MASS_SCALE))
            status, conf = _status(raw, len(v["events"]))
            items.append(base | {"polarity": "like", "value": best, "confidence": round(conf, 3), "rawConfidence": round(raw, 3),
                                 "status": status, "support": len(v["events"]), "mass": round(v["pos"], 3),
                                 "against": round(pos_total - v["pos"] + v["neg"], 3), "events": sorted(v["events"]), "lastUpdated": v["last"]})
        for value, v in vals.items():
            if v["neg"] > v["pos"]:
                raw = v["neg"] / (v["neg"] + v["pos"]) * (1 - math.exp(-v["neg"] / MASS_SCALE))
                status, conf = _status(raw, len(v["events"]))
                items.append(base | {"polarity": "dislike", "value": value, "confidence": round(conf, 3), "rawConfidence": round(raw, 3),
                                     "status": status, "support": len(v["events"]), "mass": round(v["neg"], 3),
                                     "events": sorted(v["events"]), "lastUpdated": v["last"]})
    tmpl = []
    for (scope, tid), sig in signals.items():
        kinds = [s[0] for s in sig]
        kind = kinds[-1]
        tmpl.append({"templateId": tid, "scope": json.loads(scope), "signal": kind, "events": [s[1] for s in sig],
                     "lastUpdated": max(s[2] for s in sig)})
    items.sort(key=lambda i: (RANK[i["scope"]["level"]], json.dumps(i["scope"], sort_keys=True), i["param"], i["polarity"]))
    return {"schema": SCHEMA, "owner": store["owner"]["user"], "dataClass": store["dataClass"], "asOf": now_dt.isoformat(),
            "settings": store["settings"], "items": items, "templates": tmpl, "excluded": excluded,
            "suggestions": _suggestions(items),
            "algorithm": {"halfLifeDays": HALF_LIFE_DAYS, "massScale": MASS_SCALE, "thresholds": {"tentative": TENTATIVE, "established": ESTABLISHED},
                          "minSupport": MIN_SUPPORT, "weights": WEIGHTS, "structuralParams": list(STRUCTURAL)},
            "note": ("synthetic demonstration profile — not a real user's preferences" if store["dataClass"] == "synthetic" else
                     "test profile" if store["dataClass"] == "test" else "real profile (local only)")}


def _suggestions(items):
    """Same inferred like in ≥ 2 projects of one organisation → suggest stating it more generally. Never applied
    automatically: project preferences do not travel to other projects without the user's confirmation."""
    groups = {}
    for i in items:
        if i["kind"] == "inferred" and i["polarity"] == "like" and i["status"] != "weak" and i["scope"]["level"] == "project":
            groups.setdefault((i["scope"]["org"], i["param"], json.dumps(i["value"])), set()).add(i["scope"]["project"])
    return [{"param": p, "value": json.loads(v), "org": o, "projects": sorted(ps), "action": "confirm as a general preference "
             "(feedback add … preference-stated appliesTo=user or context) — not applied automatically"}
            for (o, p, v), ps in sorted(groups.items()) if len(ps) >= 2]


# ------------------------------------------------------------------------------------------------ resolution
def _applies(scope, ctx, kind, cross_org):
    lvl = scope["level"]
    if kind == "inferred" and "org" in scope and scope["org"] != ctx.get("org") and not (cross_org and lvl in ("user", "context")):
        return False
    if lvl == "context" and scope["context"] != ctx.get("context"):
        return False
    if lvl in ("project", "page", "component") and (scope["org"], scope["project"]) != (ctx.get("org"), ctx.get("project")):
        return False
    if lvl in ("page", "component") and scope[lvl] != ctx.get(lvl):
        return False
    return True


def legacy_items(events, ctx) -> list[dict]:
    """Explicit organisation/project preferences from design/preferences.json (Phase 02/03 format), as profile-like items."""
    if not events:
        return []
    revoked = {e["revokes"] for e in events if e.get("action") == "revoke"}
    out = []
    for order, e in enumerate(events):
        if e.get("action") != "set" or e["eventId"] in revoked or e.get("lock"):
            continue
        s = e.get("scope") or {}
        lvl = preferences.level_of(s)
        if lvl is None or not preferences._matches(s, lvl, ctx.get("org"), ctx.get("page"), ctx.get("user"), ctx.get("project"), ctx.get("component")):
            continue
        param = P.LEGACY.get(e["key"], e["key"])
        if param not in P.REGISTRY:
            continue
        out.append({"param": param, "value": P.normalize({e["key"]: e["value"]})[param], "kind": "explicit", "confidence": 1.0,
                    "status": "explicit", "polarity": "like", "source": "organisation" if lvl != "user" else "user (legacy)",
                    "scope": {"level": "org" if lvl == "org" else lvl, **{k: v for k, v in s.items()}}, "events": [e["eventId"]],
                    "category": "organisation-default" if lvl != "user" else "explicit-preference", "order": order})
    return out


def effective(prof: dict | None, ctx: dict, *, legacy_events=None, brand=None, locks=None) -> dict:
    """Effective preferences for ctx = {user, org, project?, page?, component?, context?}.
    brand: {param: value} (locked organisation rules); locks: [{lockId, scope, param, value}] (Design Locks, global)."""
    cross = bool(prof and prof["settings"].get("crossOrg"))
    learning_on = not prof or prof["settings"]["learning"] == "on"
    personal = [i for i in (prof or {}).get("items", []) if _applies(i["scope"], ctx, i["kind"], cross)]
    legacy = legacy_items(legacy_events, ctx)
    values, avoid, not_used = {}, {}, []
    exp = sorted([(RANK[i["scope"]["level"]], 0, i.get("order", 0), i) for i in legacy if i["polarity"] == "like"] +
                 [(RANK[i["scope"]["level"]], 1, i["lastUpdated"], i) for i in personal if i["kind"] == "explicit" and i["polarity"] == "like"],
                 key=lambda x: x[:3])
    for _, _, _, i in exp:
        values[i["param"]] = _entry(i, "explicit" if i.get("source") is None else i["source"])
    for i in sorted([i for i in personal if i["kind"] == "inferred"], key=lambda i: (RANK[i["scope"]["level"]], i["confidence"])):
        if i["status"] == "weak" or not learning_on:
            not_used.append({k: i[k] for k in ("param", "value", "polarity", "confidence", "support", "scope")} |
                            {"reason": "learning is off" if not learning_on else
                             f"confidence {i['confidence']} below {TENTATIVE} or fewer than {MIN_SUPPORT['tentative']} supporting events"})
            continue
        if i["polarity"] == "like" and (i["param"] not in values or values[i["param"]]["kind"] == "inferred"):
            values[i["param"]] = _entry(i, "inferred")
        elif i["polarity"] == "like":
            not_used.append({k: i[k] for k in ("param", "value", "polarity", "confidence", "support", "scope")} |
                            {"reason": f"explicit preference {values[i['param']]['value']!r} takes precedence"})
    for i in personal:
        if i["polarity"] == "dislike" and (i["kind"] == "explicit" or (i["status"] != "weak" and learning_on)):
            avoid.setdefault(i["param"], []).append(_entry(i, "explicit" if i["kind"] == "explicit" else "inferred"))
    conflicts = []
    enforced = {**{k: (v, "brand", f"BRAND-{k}") for k, v in (brand or {}).items()},
                **{lk["param"]: (lk["value"], "design-lock", lk["lockId"]) for lk in (locks or []) if lk.get("scope", "global") == "global"}}
    for param, (val, kind, ref) in enforced.items():
        param = P.LEGACY.get(param, param)
        if param not in P.REGISTRY:
            continue
        val = P.normalize({param: val})[param]
        pref = values.get(param)
        if pref and pref["value"] != val:
            conflicts.append({"param": param, "preferred": pref["value"], "preferenceSource": pref["kind"], "enforced": val,
                              "by": ref, "kind": kind, "resolution": f"{kind} wins; the preference is kept but not applied here"})
        for a in avoid.get(param, []):
            if a["value"] == val:
                conflicts.append({"param": param, "disliked": val, "enforced": val, "by": ref, "kind": kind,
                                  "resolution": f"{kind} requires the value you dislike; the {kind} wins"})
        values[param] = {"value": val, "kind": kind, "confidence": 1.0, "level": "org" if kind == "brand" else "project", "ref": ref,
                         "events": []}
    tsig = {"favorite": [], "dislike": []}
    for s in (prof or {}).get("templates", []):
        if s["signal"] in tsig and _applies(s["scope"], ctx, "inferred", cross):
            tsig[s["signal"]].append(s["templateId"])
    return {"context": ctx, "values": values, "avoid": avoid, "templates": tsig, "conflicts": conflicts, "notUsed": not_used,
            "learning": "on" if learning_on else "off", "dataClass": (prof or {}).get("dataClass"),
            "personal": bool(personal) or any(tsig.values())}


def _entry(i, kind):
    return {"value": i["value"], "kind": kind, "confidence": i["confidence"], "status": i["status"], "level": i["scope"]["level"],
            "scope": i["scope"], "support": i.get("support", 1), "events": i.get("events", [])}
