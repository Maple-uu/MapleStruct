"""Design feedback events, per-user feedback stores and learning governance (Phase 06, D-066/D-067).

Event (ade.feedback-event/1) — only design facts; free text is limited to a short reason; no conversations, no personal data:
  eventId, at, type, subject {user, org?, project?, page?, component?, context?}, appliesTo, target {templateId?, candidateId?,
  designVersion?, designConfirmed?, proposalId?, proposalKind?, approvalKind?, compared?}, param?, previous?, value?,
  polarity? (like|dislike), reasonParams?, reason?, source, dataClass, explicit, persistence, refs? {revokes?, corrects?, item?},
  learning {eligible, category, evidence, rules} (computed here — never supplied by the caller)

Store (ade.feedback-store/1): one file per user and data class ({owner, dataClass, settings, events, tombstones, log}).
A store never mixes classes: real feedback, synthetic demo data and test data live in different files, and only a
`real` store can produce a real profile. The default location for real stores is <dataDir>/profiles/ (see config.py; outside the skill installation).

Governance: every event is classified when recorded, with the rule ids that decided it (see RULES). Only eligible events
are evidence for learning; ineligible ones are kept for audit (they say what happened, not what the user likes).
"""
from __future__ import annotations

import copy
import datetime
import json
import os
import pathlib
import tempfile

from . import params as P

EVENT_SCHEMA, STORE_SCHEMA, DRAFT_SCHEMA = "ade.feedback-event/1", "ade.feedback-store/1", "ade.feedback-draft/1"
TYPES = ("template-selected", "template-rejected", "template-favorited", "templates-compared", "parameter-changed",
         "proposal-accepted", "proposal-rejected", "element-locked", "preference-stated", "preference-corrected", "preference-revoked")
EXPLICIT_TYPES = ("preference-stated", "preference-corrected", "preference-revoked")
SOURCES = ("user", "agent", "automation", "test", "import", "benchmark")
DATA_CLASSES = ("real", "synthetic", "test")
LEVELS = ("user", "context", "project", "page", "component")        # where a piece of feedback applies (low → high)
PROPOSAL_KINDS = ("aesthetic", "technical-fix", "accessibility-fix", "test")
PERSISTENCE = ("long-term", "temporary", "unspecified")
REASON_MAX = 300
DEFAULT_SETTINGS = {"learning": "on", "crossOrg": False}

FIELDS = {"schema", "eventId", "at", "type", "subject", "appliesTo", "target", "param", "previous", "value", "polarity",
          "reasonParams", "reason", "source", "dataClass", "explicit", "persistence", "refs", "learning"}
SUBJECT = {"user", "org", "project", "page", "component", "context"}
TARGET = {"templateId", "candidateId", "designVersion", "designConfirmed", "proposalId", "proposalKind", "approvalKind", "compared"}

# Governance rules (id → meaning). An event is eligible only if no blocking rule fires.
RULES = {
    "G-CLASS": "data class is not 'real' (synthetic/test data never trains a real profile; a synthetic profile is labelled synthetic)",
    "G-TEST": "test data or a test proposal/template — never preference evidence",
    "G-SOURCE": "not the user's own action (agent, automation, imported history, benchmark)",
    "G-SYNTHETIC-APPROVAL": "made under a synthetic or automated approval",
    "G-UNCONFIRMED": "concerns a design version the user has not confirmed (e.g. the v1 working baseline)",
    "G-EXCLUDED": "the user excluded this proposal/candidate from learning (e.g. C-002)",
    "G-TECHNICAL": "technical or accessibility fix: accepting it says nothing about visual taste",
    "G-TEMPORARY": "temporary choice or mere exposure (slider move, comparison, 'just this once')",
    "G-LOCK": "a design lock is a project constraint handled by the design session, not taste",
    "G-NO-REASON": "rejection without a stated reason: kept as a template-level signal only, no parameter evidence",
    "G-LEARNING-OFF": "automatic learning is switched off: observed feedback is not used",
}
BLOCKING = set(RULES) - {"G-NO-REASON", "G-CLASS"}


class FeedbackError(ValueError):
    pass


def _now() -> str:
    return datetime.datetime.now().replace(microsecond=0).isoformat()


# ------------------------------------------------------------------------------------------------ validation
def validate(e: dict) -> list[str]:
    p = []
    extra = set(e) - FIELDS
    if extra:
        p.append(f"unknown fields {sorted(extra)} (only design feedback is stored)")
    t = e.get("type")
    if t not in TYPES:
        p.append(f"unknown type {t!r}")
    s = e.get("subject") or {}
    if set(s) - SUBJECT:
        p.append(f"unknown subject fields {sorted(set(s) - SUBJECT)}")
    if not s.get("user"):
        p.append("subject.user required")
    lvl = e.get("appliesTo")
    if lvl not in LEVELS:
        p.append(f"appliesTo must be one of {LEVELS}")
    else:
        need = {"context": ["context"], "project": ["org", "project"], "page": ["org", "project", "page"],
                "component": ["org", "project", "component"]}.get(lvl, [])
        missing = [k for k in need if not s.get(k)]
        if missing:
            p.append(f"appliesTo={lvl} needs subject {missing}")
    if t not in EXPLICIT_TYPES and not s.get("org"):
        p.append("observed feedback needs subject.org (inferred preferences are bound to an organisation)")
    tg = e.get("target") or {}
    if set(tg) - TARGET:
        p.append(f"unknown target fields {sorted(set(tg) - TARGET)}")
    if tg.get("proposalKind") not in (None, *PROPOSAL_KINDS):
        p.append(f"proposalKind must be one of {PROPOSAL_KINDS}")
    for pk in [e.get("param")] + list(e.get("reasonParams") or []):
        if pk is not None and pk not in P.REGISTRY:
            p.append(f"unknown design parameter {pk!r}")
    if t in ("preference-stated", "preference-corrected", "parameter-changed") and not e.get("param"):
        p.append(f"{t} needs param")
    if t in ("preference-stated", "preference-corrected") and e.get("param") in P.REGISTRY:
        bad = P.check_value(e["param"], e.get("value"))
        if bad:
            p.append(bad)
    if e.get("polarity") not in (None, "like", "dislike"):
        p.append("polarity must be like or dislike")
    if t in ("template-selected", "template-rejected", "template-favorited") and not tg.get("templateId"):
        p.append(f"{t} needs target.templateId")
    if t in ("proposal-accepted", "proposal-rejected") and not tg.get("proposalId"):
        p.append(f"{t} needs target.proposalId")
    if t == "preference-revoked" and not (e.get("refs") or {}).get("revokes") and not (e.get("refs") or {}).get("item"):
        p.append("preference-revoked needs refs.revokes (event id) or refs.item (learned item)")
    if e.get("source") not in SOURCES:
        p.append(f"source must be one of {SOURCES}")
    if e.get("dataClass") not in DATA_CLASSES:
        p.append(f"dataClass must be one of {DATA_CLASSES}")
    if not isinstance(e.get("explicit"), bool):
        p.append("explicit must be true or false")
    if e.get("persistence", "unspecified") not in PERSISTENCE:
        p.append(f"persistence must be one of {PERSISTENCE}")
    if len(str(e.get("reason", ""))) > REASON_MAX:
        p.append(f"reason longer than {REASON_MAX} characters (store a short design reason, not a conversation)")
    return p


# ------------------------------------------------------------------------------------------------ governance
def classify(e: dict, store_class: str, *, excluded=frozenset(), settings=None) -> dict:
    """Learning eligibility of one event, with the rules that decided it."""
    settings = {**DEFAULT_SETTINGS, **(settings or {})}
    t, tg, rules = e["type"], e.get("target") or {}, []
    if e["dataClass"] == "test" or tg.get("proposalKind") == "test":
        rules.append("G-TEST")
    if e["source"] != "user":
        rules.append("G-SOURCE")
    if tg.get("approvalKind") in ("synthetic", "automated", "agent"):
        rules.append("G-SYNTHETIC-APPROVAL")
    if tg.get("designConfirmed") is False and t in ("proposal-accepted", "template-selected", "proposal-rejected"):
        rules.append("G-UNCONFIRMED")
    if {tg.get("proposalId"), tg.get("candidateId"), tg.get("templateId")} & set(excluded):
        rules.append("G-EXCLUDED")
    if tg.get("proposalKind") in ("technical-fix", "accessibility-fix"):
        rules.append("G-TECHNICAL")
    if t in ("parameter-changed", "templates-compared") or e.get("persistence") == "temporary":
        rules.append("G-TEMPORARY")
    if t == "element-locked":
        rules.append("G-LOCK")
    if t not in EXPLICIT_TYPES and settings["learning"] == "off":
        rules.append("G-LEARNING-OFF")
    if t in ("proposal-rejected", "template-rejected") and not e.get("reasonParams"):
        rules.append("G-NO-REASON")
    if e["dataClass"] != "real":
        rules.append("G-CLASS")
    eligible = not (set(rules) & BLOCKING) and e["dataClass"] == store_class
    if t == "proposal-rejected" and "G-NO-REASON" in rules:
        eligible = False                                        # nothing to learn from an unexplained proposal rejection
    category = ("explicit" if t in EXPLICIT_TYPES else "technical-constraint" if "G-TECHNICAL" in rules else
                "locked-design" if t == "element-locked" else "temporary-choice" if "G-TEMPORARY" in rules else "observed")
    evidence = ("none" if not eligible else "template-only" if "G-NO-REASON" in rules else
                "explicit" if t in EXPLICIT_TYPES else "parameters")
    return {"eligible": eligible, "category": category, "evidence": evidence, "dataClass": e["dataClass"],
            "rules": rules, "why": [RULES[r] for r in rules]}


# ------------------------------------------------------------------------------------------------ store
def new_store(user: str, data_class: str, note: str = "") -> dict:
    if data_class not in DATA_CLASSES:
        raise FeedbackError(f"data class must be one of {DATA_CLASSES}")
    return {"schema": STORE_SCHEMA, "owner": {"user": user}, "dataClass": data_class, "note": note,
            "settings": dict(DEFAULT_SETTINGS), "events": [], "tombstones": [], "log": [{"at": _now(), "action": "created"}]}


def load(path) -> dict:
    s = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    if s.get("schema") != STORE_SCHEMA:
        raise FeedbackError("not a MapleStruct feedback store")
    return s


def save(store: dict, path) -> None:
    """Atomic write (temp file + replace) so an interrupted save never leaves a half-written store."""
    path = pathlib.Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".store-", suffix=".tmp")
    with os.fdopen(fd, "wb") as f:
        f.write((json.dumps(store, indent=1, ensure_ascii=False) + "\n").encode("utf-8"))
    os.replace(tmp, path)


def default_path(user: str) -> pathlib.Path:
    """<dataDir>/profiles/<user>.json from the runtime configuration (Phase 07): outside the skill installation, so
    updating or removing the skill never touches it. The id is checked (it becomes a file name)."""
    from . import config
    return config.profile_store(config.resolve(), user)


def _next_id(store) -> str:
    used = [int(e["eventId"][2:]) for e in store["events"]] + [int(t["eventId"][2:]) for t in store["tombstones"]]
    return f"F-{max(used, default=0) + 1:05d}"


def record(store: dict, event: dict, *, excluded=frozenset(), at: str | None = None) -> dict:
    """Validate, classify and append one event. Refuses other users, mixed data classes and — with learning off —
    observed feedback (it is not stored at all). Returns the stored event."""
    e = copy.deepcopy(event)
    e.pop("learning", None)
    e.setdefault("schema", EVENT_SCHEMA)
    e.setdefault("persistence", "unspecified")
    e.setdefault("dataClass", store["dataClass"])
    probs = validate(e)
    if probs:
        raise FeedbackError("; ".join(probs))
    if e["subject"]["user"] != store["owner"]["user"]:
        raise FeedbackError("feedback of another user cannot be written to this profile (user isolation)")
    if e["dataClass"] != store["dataClass"]:
        raise FeedbackError(f"{e['dataClass']} feedback cannot be stored in a {store['dataClass']} store (data classes are kept apart)")
    if e["type"] not in EXPLICIT_TYPES and store["settings"]["learning"] == "off":
        raise FeedbackError("automatic preference learning is off: observed feedback is not recorded (explicit statements still are)")
    refs = e.get("refs") or {}
    for k in ("revokes", "corrects"):
        if refs.get(k) and refs[k] not in {x["eventId"] for x in store["events"]}:
            raise FeedbackError(f"refs.{k}: unknown or deleted event {refs[k]!r}")
    if e["type"] == "preference-corrected" and not refs.get("corrects") and not refs.get("item"):
        raise FeedbackError("preference-corrected needs refs.corrects (event id) or refs.item (learned item)")
    e["eventId"] = _next_id(store)
    # Real events carry the recording time (or the time of the session/export they come from); demo data may set it.
    e["at"] = (at or _now()) if store["dataClass"] == "real" else (at or e.get("at") or _now())
    e["learning"] = classify(e, store["dataClass"], excluded=excluded, settings=store["settings"])
    store["events"].append(e)
    return e


def delete(store: dict, event_ids) -> list[str]:
    """Remove events completely (content gone; a tombstone keeps only the id and time so ids are never reused)."""
    ids, gone = set(event_ids), []
    for e in list(store["events"]):
        if e["eventId"] in ids:
            store["events"].remove(e)
            store["tombstones"].append({"eventId": e["eventId"], "deletedAt": _now()})
            gone.append(e["eventId"])
    missing = ids - set(gone)
    if missing:
        raise FeedbackError(f"unknown events {sorted(missing)}")
    store["log"].append({"at": _now(), "action": "delete", "events": gone})
    return gone


def reset(store: dict, confirm: bool = False) -> int:
    """Delete every event and restore default settings (the personal design profile starts over)."""
    if not confirm:
        raise FeedbackError("reset deletes all feedback of this profile; repeat with confirmation")
    n = len(store["events"])
    if n:
        delete(store, [e["eventId"] for e in store["events"]])
    store["settings"] = dict(DEFAULT_SETTINGS)
    store["log"].append({"at": _now(), "action": "reset", "deleted": n})
    return n


def set_learning(store: dict, on: bool) -> dict:
    store["settings"]["learning"] = "on" if on else "off"
    store["log"].append({"at": _now(), "action": "learning-" + store["settings"]["learning"]})
    return store["settings"]


def export(store: dict) -> dict:
    return {"schema": "ade.feedback-export/1", "exportedAt": _now(), "owner": store["owner"], "dataClass": store["dataClass"],
            "settings": store["settings"], "events": copy.deepcopy(store["events"])}


def import_events(store: dict, data: dict, *, excluded=frozenset()) -> dict:
    """Import an export of the SAME user and data class. Ids are re-assigned; an event already present (same type,
    time, subject, target, param and value) is skipped, so importing twice changes nothing."""
    if data.get("owner", {}).get("user") != store["owner"]["user"]:
        raise FeedbackError("export belongs to another user (user isolation)")
    if data.get("dataClass") != store["dataClass"]:
        raise FeedbackError("export has another data class")
    key = lambda e: json.dumps([e["type"], e["at"], e["subject"], e.get("target"), e.get("param"), e.get("value"), e.get("reason")],  # noqa: E731
                               sort_keys=True)
    have, mapping, added = {key(e) for e in store["events"]}, {}, []
    for e in data["events"]:
        if key(e) in have:
            continue
        x = copy.deepcopy(e)
        old = x.pop("eventId")
        refs = x.get("refs") or {}
        for k in ("revokes", "corrects"):
            if refs.get(k):
                refs[k] = mapping.get(refs[k], refs[k])
        stored = record(store, x, excluded=excluded, at=x["at"])
        mapping[old] = stored["eventId"]
        added.append(stored["eventId"])
    store["log"].append({"at": _now(), "action": "import", "events": added})
    return {"imported": added, "skipped": len(data["events"]) - len(added)}


def from_draft(draft: dict, store: dict) -> list[dict]:
    """Events from a Gallery/Studio draft (ade.feedback-draft/1). The page cannot write files; the user downloads the
    draft and adds it with the CLI, which is the confirmation step. Draft events are the user's own actions."""
    if draft.get("schema") != DRAFT_SCHEMA:
        raise FeedbackError("not a MapleStruct feedback draft")
    out = []
    for e in draft.get("events", []):
        e = {k: v for k, v in e.items() if k != "learning"}
        e.setdefault("source", "user")
        e.setdefault("dataClass", store["dataClass"])
        out.append(e)
    return out


# ------------------------------------------------------------------------------------------------ design sessions
def excluded_ids(st: dict) -> set[str]:
    """Proposals the user excluded from learning in a design session (e.g. C-002)."""
    return {r["changeId"] for r in st.get("rejected", []) if r.get("excludeFromLearning")}


def from_session(store: dict, st: dict, *, session_name: str) -> list[dict]:
    """Derive feedback events from a design session's history (selections, accepted and rejected changes). Who approved
    and whether the user confirmed the version are taken from the session; the governance rules then decide eligibility.
    Idempotent: an origin already imported is skipped."""
    from . import session as S
    ctx = st["context"]
    subject = {"user": ctx["user"], "org": ctx["org"], "project": ctx["project"]}
    seen = {e.get("reason", "") for e in store["events"]}
    out, excluded = [], excluded_ids(st)
    for v in st["versions"]:
        origin = f"session {session_name} {v['versionId']} ({v['changeId']})"
        if origin in seen:
            continue
        conf = S.confirmation(st, v["versionId"])["userConfirmed"]
        base = {"subject": subject, "appliesTo": "project", "source": "user" if conf else "automation", "explicit": False,
                "reason": origin, "dataClass": store["dataClass"]}
        if v["kind"] == "select":
            tid = v["config"]["template"].split("+")[0]
            out.append(record(store, base | {"type": "template-selected", "target": {"templateId": tid, "designVersion": v["versionId"],
                                                                                      "designConfirmed": conf}}, excluded=excluded, at=v["approvedAt"]))
        else:
            for op in [o for o in v["ops"] if o.get("param")]:
                out.append(record(store, base | {"type": "proposal-accepted", "param": op["param"], "value": op.get("value"),
                                                 "target": {"proposalId": v["changeId"], "designVersion": v["versionId"],
                                                            "designConfirmed": conf, "proposalKind": "aesthetic"}},
                                  excluded=excluded, at=v["approvedAt"]))
    for r in st.get("rejected", []):
        origin = f"session {session_name} rejected {r['changeId']}"
        if origin in seen:
            continue
        out.append(record(store, {"type": "proposal-rejected", "subject": subject, "appliesTo": "project", "source": "user",
                                  "explicit": False, "reason": origin, "dataClass": store["dataClass"],
                                  "target": {"proposalId": r["changeId"], "proposalKind": "aesthetic"}},
                          excluded=excluded, at=r.get("rejectedAt")))
    return out
