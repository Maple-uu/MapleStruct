"""CLI for design feedback and preference profiles (Phase 06).

  maplestruct design feedback init <store> --user U --data-class real|synthetic|test [--note TEXT]
  maplestruct design feedback add <store> <file.json> [--session DIR]   event | [events] | Gallery/Studio draft (ade.feedback-draft/1)
  maplestruct design feedback list <store> [--eligible-only]
  maplestruct design feedback from-session <store> <session_dir>        derive events from a design session (governed)
  maplestruct design feedback delete <store> <eventId> [...]
  maplestruct design feedback reset <store> --confirm
  maplestruct design feedback learning <store> on|off
  maplestruct design feedback export <store> <out.json>
  maplestruct design feedback import <store> <export.json>
  maplestruct design profile show <store> [--templates DIR] [--session DIR] [--org O --project P --context C --page X --component Y]
                                  [--prefs design/preferences.json] [--now ISO]
  maplestruct design profile revoke <store> (--event ID | --param P --level L [context flags])
  maplestruct design profile correct <store> --param P --value V --level L [context flags] [--event ID]

Phase 07: <store> may be the word `default` = the configured profile store (<dataDir>/profiles/<profile>.json, outside
the skill installation; see `maplestruct design config show`). Agent-friendly flow without JSON:
  maplestruct design feedback params                                   parameter names, labels and allowed values
  maplestruct design feedback note --param P --value V --scope user|context|project|page:<p>|component:<c>
                           [--dislike] [--reason TEXT] [--session DIR] [--org O --project P --context C] [--store S] [--yes]
      without --yes: preview only (nothing written) — show it to the user and ask; with --yes (after the user said yes): save.
  maplestruct design feedback add <store> -                            read an event / Gallery-Studio draft from stdin
Nothing is uploaded; a profile id is a local label, not an authenticated identity.
"""
import copy
import json
import sys
from pathlib import Path

from . import config, feedback as F, learning as L, params as P, session as S, templates as T

ROOT = Path(__file__).resolve().parents[2]


def _ctx_flags(p):
    for k in ("org", "project", "context", "page", "component"):
        p.add_argument("--" + k)


def register(sub):
    fb = sub.add_parser("feedback", help="design feedback events: init | add | list | from-session | delete | reset | learning | export | import")
    c = fb.add_subparsers(dest="action", required=True)
    i = c.add_parser("init"); i.add_argument("store", type=Path); i.add_argument("--user")
    i.add_argument("--data-class", choices=F.DATA_CLASSES); i.add_argument("--note", default="")
    a = c.add_parser("add"); a.add_argument("store", type=Path); a.add_argument("file", type=Path); a.add_argument("--session", type=Path)
    a.add_argument("--dry-run", action="store_true", help="validate and classify only; nothing is written (show the user first)")
    ls = c.add_parser("list"); ls.add_argument("store", type=Path, nargs="?", default=Path("default"))
    ls.add_argument("--eligible-only", action="store_true")
    c.add_parser("params", help="parameters a preference can name (label, allowed values)")
    nt = c.add_parser("note", help="record one stated preference: preview without --yes, save with --yes")
    nt.add_argument("--store", type=Path, default=Path("default")); nt.add_argument("--param", required=True)
    nt.add_argument("--value", required=True); nt.add_argument("--dislike", action="store_true")
    nt.add_argument("--scope", required=True, help="user | context | project | page:<page> | component:<component>")
    nt.add_argument("--reason", default=""); nt.add_argument("--session", type=Path, help="take org/project from this session")
    nt.add_argument("--yes", action="store_true", help="the user confirmed: save"); _ctx_flags(nt)
    fs = c.add_parser("from-session"); fs.add_argument("store", type=Path); fs.add_argument("session", type=Path)
    d = c.add_parser("delete"); d.add_argument("store", type=Path); d.add_argument("ids", nargs="+")
    r = c.add_parser("reset"); r.add_argument("store", type=Path); r.add_argument("--confirm", action="store_true")
    lg = c.add_parser("learning"); lg.add_argument("store", type=Path); lg.add_argument("state", choices=["on", "off"])
    ex = c.add_parser("export"); ex.add_argument("store", type=Path); ex.add_argument("out", type=Path)
    im = c.add_parser("import"); im.add_argument("store", type=Path); im.add_argument("file", type=Path)
    pr = sub.add_parser("profile", help="preference profile: show | revoke | correct")
    pc = pr.add_subparsers(dest="action", required=True)
    sh = pc.add_parser("show"); sh.add_argument("store", type=Path, nargs="?", default=Path("default"))
    sh.add_argument("--templates", type=Path, default=ROOT / "templates")
    sh.add_argument("--session", type=Path); sh.add_argument("--prefs", type=Path); sh.add_argument("--now"); _ctx_flags(sh)
    rv = pc.add_parser("revoke"); rv.add_argument("store", type=Path); rv.add_argument("--event"); rv.add_argument("--param")
    rv.add_argument("--level", choices=F.LEVELS); _ctx_flags(rv)
    co = pc.add_parser("correct"); co.add_argument("store", type=Path); co.add_argument("--param", required=True)
    co.add_argument("--value", required=True); co.add_argument("--level", required=True, choices=F.LEVELS); co.add_argument("--event")
    co.add_argument("--polarity", choices=["like", "dislike"], default="like"); _ctx_flags(co)


def library(templates_dir=None, session_dir=None) -> dict:
    """templateId/candidateId → params for every template or session candidate feedback may refer to."""
    lib = {t["templateId"]: t["params"] for t in T.load(templates_dir or ROOT / "templates")}
    if session_dir:
        lib |= {c["candidateId"]: c["params"] for c in S.load(session_dir)["candidates"]}
    return lib


def _subject(store, x):
    return {"user": store["owner"]["user"]} | {k: getattr(x, k) for k in ("org", "project", "context", "page", "component") if getattr(x, k, None)}


def _value(raw: str):
    """CLI text → registry value (numbers such as font_size 14 are integers)."""
    return int(raw) if raw.lstrip("-").isdigit() else raw


def _cfg():
    from . import cli
    return cli.cfg()


def _resolve_store(p):
    return config.profile_store(_cfg()) if p is None or str(p) == "default" else Path(p)


def params_catalog():
    return [{"param": k, "label": spec[3], "values": list(spec[0]) if isinstance(spec[0], (tuple, list)) else spec[0],
             "pageOrComponentScope": bool(spec[2])} for k, spec in P.REGISTRY.items()]


def _scope_args(args, cfgv):
    kind, _, name = args.scope.partition(":")
    if kind not in ("user", "context", "project", "page", "component"):
        raise F.FeedbackError("--scope must be user, context, project, page:<page> or component:<component>")
    subj = {}
    if args.session:
        ctx = S.load(args.session)["context"]
        subj |= {"org": ctx["org"], "project": ctx["project"]}
    for k in ("org", "project", "context"):
        v = getattr(args, k) or subj.get(k) or cfgv.get(k)
        if v:
            subj[k] = v
    if kind in ("page", "component"):
        if not name:
            raise F.FeedbackError(f"--scope {kind}:<name> needs a name")
        subj[kind] = name
    if kind == "context" and not subj.get("context"):
        raise F.FeedbackError("--scope context needs --context (e.g. finance-backend)")
    if kind != "user" and kind != "context" and not (subj.get("org") and subj.get("project")):
        raise F.FeedbackError(f"--scope {kind} needs the organisation and project (--session DIR, or --org and --project)")
    if kind == "user":
        subj = {}
    elif kind == "context":
        subj = {"context": subj["context"]}
    return kind, subj


def _describe(ev):
    label = P.REGISTRY.get(ev["param"], (None, None, None, ev["param"]))[3]
    where = {"user": "everywhere (all your projects)", "context": f"sites of type '{ev['subject'].get('context')}'",
             "project": f"project {ev['subject'].get('project')} (org {ev['subject'].get('org')})",
             "page": f"page '{ev['subject'].get('page')}' of project {ev['subject'].get('project')}",
             "component": f"component '{ev['subject'].get('component')}' of project {ev['subject'].get('project')}"}[ev["appliesTo"]]
    verb = "Avoid" if ev["polarity"] == "dislike" else "Prefer"
    head = f"{verb} {label.lower()} = {ev['value']} — applies to {where}."
    if not ev["learning"]["eligible"]:
        return head + " It would be stored but NOT used for recommendations: " + "; ".join(ev["learning"]["why"])
    return (head + " An explicit long-term preference: used right away, outranks anything learned, never overrides brand "
            "rules, Design Locks or accessibility, and can be revoked.")


def note(args) -> int:
    cfgv = _cfg()["values"]
    path = _resolve_store(args.store)
    exists = path.exists()
    st = F.load(path) if exists else F.new_store(cfgv["profile"], cfgv["profileDataClass"], "created by `feedback note`")
    kind, subj = _scope_args(args, cfgv)
    ev = {"type": "preference-stated", "subject": {"user": st["owner"]["user"]} | subj, "appliesTo": kind, "param": args.param,
          "value": _value(args.value), "polarity": "dislike" if args.dislike else "like", "source": "user", "explicit": True,
          "persistence": "long-term"} | ({"reason": args.reason} if args.reason else {})
    trial = copy.deepcopy(st)
    rec = F.record(trial, copy.deepcopy(ev))                 # validates + classifies without touching the real store
    summary = _describe(rec)
    if not args.yes:
        return _out({"saved": False, "preview": summary, "event": rec, "store": str(path), "storeExists": exists,
                     "dataClass": st["dataClass"],
                     "ask": "Show this to the user. Save only if they confirm it is a lasting preference (not a one-off tweak); "
                            "then rerun with --yes. For a one-off change use `session propose` instead."})
    e = F.record(st, ev)
    F.save(st, path)
    return _out({"saved": True, "eventId": e["eventId"], "summary": summary, "store": str(path), "createdStore": not exists,
                 "dataClass": st["dataClass"], "eligible": e["learning"]["eligible"],
                 "undo": f"maplestruct design profile revoke default --event {e['eventId']}" if str(args.store) == "default" else
                         f"maplestruct design profile revoke {path} --event {e['eventId']}"})


def run(args):
    try:
        if args.cmd == "feedback" and args.action == "params":
            return _out({"params": params_catalog(), "scopes": ["user", "context", "project", "page:<page>", "component:<component>"],
                         "pages": list(P.PAGES), "components": list(P.COMPONENTS)})
        if args.cmd == "feedback" and args.action == "note":
            return note(args)
        if args.cmd == "feedback" and args.action == "init":
            cfgv = _cfg()["values"]
            args.store = _resolve_store(args.store)
            if args.store.exists():
                raise F.FeedbackError("store exists")
            user, cls = args.user or cfgv["profile"], args.data_class or cfgv["profileDataClass"]
            st = F.new_store(user, cls, args.note)
            F.save(st, args.store)
            return _out({"created": str(args.store), "owner": user, "dataClass": cls,
                         "note": "real stores are private: keep them out of shared folders and repositories" if cls == "real" else ""})
        is_default = str(args.store) == "default"
        args.store = _resolve_store(args.store)
        if not args.store.exists() and (args.cmd, args.action) in (("profile", "show"), ("feedback", "list")):
            return _out({"store": str(args.store), "exists": False, "note": "no preferences recorded yet (cold start)"})
        if not args.store.exists() and is_default and (args.cmd, args.action) == ("feedback", "add"):
            cfgv = _cfg()["values"]
            st = F.new_store(cfgv["profile"], cfgv["profileDataClass"], "created by `feedback add`")
        else:
            st = F.load(args.store)
        if args.cmd == "feedback":
            if args.action == "add":
                data = json.loads(sys.stdin.buffer.read().decode("utf-8-sig") if str(args.file) == "-" else args.file.read_text(encoding="utf-8"))
                excluded = F.excluded_ids(S.load(args.session)) if args.session else set()
                events = F.from_draft(data, st) if isinstance(data, dict) and data.get("schema") == F.DRAFT_SCHEMA else (
                    data if isinstance(data, list) else [data])
                target = copy.deepcopy(st) if args.dry_run else st
                out = [F.record(target, e, excluded=excluded) for e in events]
                if args.dry_run:
                    return _out({"saved": False, "store": str(args.store),
                                 "wouldRecord": [{"type": e["type"], "eligible": e["learning"]["eligible"], "rules": e["learning"]["rules"],
                                                  "summary": _describe(e) if e["type"] == "preference-stated" else
                                                  f"{e['type']} {(e.get('target') or {}).get('templateId') or e.get('param') or ''}".strip()}
                                                 for e in out],
                                 "ask": "Show this to the user; save (rerun without --dry-run) only if they confirm."})
                if isinstance(data, dict) and data.get("settings", {}).get("learning") in ("on", "off"):
                    F.set_learning(st, data["settings"]["learning"] == "on")
                F.save(st, args.store)
                return _out({"recorded": [{k: e[k] for k in ("eventId", "type")} | {"eligible": e["learning"]["eligible"],
                                                                                    "rules": e["learning"]["rules"]} for e in out],
                             "settings": st["settings"]})
            if args.action == "list":
                ev = [e for e in st["events"] if e["learning"]["eligible"] or not args.eligible_only]
                return _out({"owner": st["owner"], "dataClass": st["dataClass"], "settings": st["settings"], "events": ev,
                             "deleted": len(st["tombstones"])})
            if args.action == "from-session":
                out = F.from_session(st, S.load(args.session), session_name=args.session.name)
                F.save(st, args.store)
                return _out({"recorded": [{"eventId": e["eventId"], "type": e["type"], "eligible": e["learning"]["eligible"],
                                           "rules": e["learning"]["rules"], "origin": e["reason"]} for e in out]})
            if args.action == "delete":
                gone = F.delete(st, args.ids)
                F.save(st, args.store)
                return _out({"deleted": gone})
            if args.action == "reset":
                n = F.reset(st, args.confirm)
                F.save(st, args.store)
                return _out({"reset": True, "deletedEvents": n, "settings": st["settings"]})
            if args.action == "learning":
                F.set_learning(st, args.state == "on")
                F.save(st, args.store)
                return _out({"settings": st["settings"]})
            if args.action == "export":
                args.out.write_text(json.dumps(F.export(st), indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
                return _out({"exported": str(args.out), "events": len(st["events"])})
            res = F.import_events(st, json.loads(args.file.read_text(encoding="utf-8")))
            F.save(st, args.store)
            return _out(res)
        # profile
        if args.action == "show":
            prof = L.profile(st, library(args.templates, args.session), now=args.now)
            out = {"profile": prof}
            ctx = _subject(st, args)
            if len(ctx) > 1:
                legacy = json.loads(args.prefs.read_text(encoding="utf-8"))["events"] if args.prefs else None
                out["effective"] = L.effective(prof, ctx, legacy_events=legacy)
            return _out(out)
        subj = _subject(st, args)
        if args.action == "revoke":
            if args.event:
                ev = {"refs": {"revokes": args.event}}
            elif args.param and args.level:
                ev = {"refs": {"item": {"param": args.param, "scope": L._scope(args.level, subj, explicit=False)
                                        if _observed_scope(st, args.param, args.level, subj) else L._scope(args.level, subj, explicit=True)}}}
            else:
                raise F.FeedbackError("give --event ID or --param and --level")
            e = F.record(st, {"type": "preference-revoked", "subject": subj, "appliesTo": args.level or "user", "source": "user",
                              "explicit": True, "persistence": "long-term"} | ev)
        else:
            value = _value(args.value)
            refs = {"corrects": args.event} if args.event else {"item": {"param": args.param, "scope": L._scope(args.level, subj, explicit=False)}} \
                if _observed_scope(st, args.param, args.level, subj) else None
            e = F.record(st, {"type": "preference-corrected" if refs else "preference-stated", "subject": subj, "appliesTo": args.level,
                              "param": args.param, "value": value, "polarity": args.polarity, "source": "user", "explicit": True,
                              "persistence": "long-term"} | ({"refs": refs} if refs else {}))
        F.save(st, args.store)
        return _out({"recorded": {k: e[k] for k in ("eventId", "type", "refs") if k in e}, "eligible": e["learning"]["eligible"]})
    except (F.FeedbackError, ValueError, KeyError, OSError, S.SessionError) as err:
        return _out({"refused": str(err)}, 2)


def _observed_scope(st, param, level, subj):
    """True when an inferred (organisation-bound) item exists for this parameter and level."""
    scope = L._scope(level, subj, explicit=False) if subj.get("org") or level in ("project", "page", "component") else None
    if scope is None:
        return False
    for e in st["events"]:
        if e["learning"]["eligible"] and e["type"] not in F.EXPLICIT_TYPES and e["appliesTo"] == level and \
                L._scope(level, e["subject"], explicit=False) == scope:
            return True
    return False


def _out(obj, code=0):
    print(json.dumps(obj, indent=2, ensure_ascii=False))
    return code
