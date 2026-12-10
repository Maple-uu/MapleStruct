"""MapleStruct design CLI (offline, standard library only). Run via `python scripts/maplestruct.py design <command> ...`.

Phase 02
  build    <design_dir> <out_dir>          brief + preferences + references → design package (no session)
  research <design_dir>                    validate reference cards, print ranking
  assets   <asset_manifest.json> <base_dir>
  url      <url>                           check a research URL against the SSRF policy
  prefs    <preferences.json> <org> [page] [--user U --project P --component C]
Phase 03 (template-driven design)
  templates <templates_dir> [--refs references.json]       validate the template library
  recommend <design_dir> <templates_dir> [--count N] [--user U] [--project P]
  nl        "<text>"                                       parse a natural-language change (no side effects)
  session   <sub> <session_dir> ...                        candidates → pending → approved versions
     init --design D --templates T --design-system OUT [--site S --gallery G --studio ST --shots SH] --user U --project P [--count N]
     status | log | generate [--seed N] | gallery | studio
     select <candidateId> [--take other:param,param ...] [--note]
     propose (--set scope.param=value ... | --ops file.json | --nl "text") [--note]
     accept --by NAME [--note] [--remember user|org|project] [--import]
     reject --by NAME [--reason] [--exclude-from-learning]      undo --by NAME      redo --by NAME      rollback <versionId>
     annotate <versionId> --by NAME --decision D [--note] [--user-confirmed yes|no]   (append-only status record)
     diff [A] [B]                     (default: head → pending)
     lock <scope> <param> --reason R --by NAME      unlock <lockId> --by NAME --confirm
     export [out_dir]                 (default: the session's design-system path; approved head only)
Phase 03.1 (external research and integration; network only in `capture` / `pipeline --capture live`)
  discover  <design_dir> [--catalog sources.json ...] [--top N]          rank public references for the brief
  discover  --add <catalog.json> --url U --title T --kind K --modules a,b --tags x,y --by WHO --query Q [--license SPDX]
  capture   <out_dir> <url> [<url> ...] [--viewport 1440x900 ...]       URL policy + robots.txt, then real-browser capture
  analyse   <capture_dir> [--modules m1,m2]                              captures → observations, rules, mapped parameters
  uupm      <design_dir> [--out file.json]                               UI UX Pro Max (vendored, offline) → card, rules, params
  export-opendesign <design_system_dir> <dest_root> [--id ID] [--name N] [--category C]
  import-opendesign <od_package_dir> [--out template.json]               OpenDesign package → MapleStruct template candidate
  asset-search "<query>" [--kind icon|typography] [-n N]                licensed asset indexes (icons, font families)
  asset-fetch icon <name> [--weight regular] --dest DIR --manifest asset-manifest.json --base BASE_DIR
  pipeline  <design_dir> <work_dir> [--capture live|reuse|off] [--captures DIR] [--top N] [--no-uupm] [--opendesign PKG ...]
            [--templates T] [--site S] [--studio ST] [--count N] [--user U] [--project P]
Phase 03.2 (security hardening, extensible parameters)
  registry show | validate [--extension ext.json] | check <session_dir|templates_dir|config.json ...>
  registry migrate <dir> [--apply] | rollback <dir> [--force]     template/config files; backup + auto-rollback
  (all network access of capture / asset-fetch goes through the network guard, src/maplestruct/netguard.py)
Phase 07 (installable skill; see runtime_cli.py)
  version | doctor | config show|set|unset | start <workspace> --name N …
  session shots <session_dir>              candidate screenshots for the Gallery (optional browser)
  session share <session_dir> <out_dir>    shareable copy of Gallery + previews without personal preferences
  global options (before the command): --config-set key=value (repeatable)
Phase 05 / 06
  evaluate run | compare | review | contract | diagnose        (see evaluation_cli.py)
  feedback init | add | list | from-session | delete | reset | learning | export | import   (see preference_cli.py)
  profile  show | revoke | correct
  recommend … --profile STORE [--context C]   and   session recommend … --profile STORE [--context C]
     personalized, explained ranking; without --profile (or with no applicable preference) the ranking is unchanged
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import sys

from . import assets, feedback, intent, learning, package, preferences, previews, research, session, templates, theme, url_policy
from . import asset_library, capture, config, discover, opendesign, pipeline, uupm
from . import params as P

_CLI_CONFIG: dict = {}
LAST_SHOTS = None
DEFAULT_PROFILE = "@default"          # session.personalization.profile: the configured default store (portable)


def cfg(project_dir=None) -> dict:
    """Effective runtime configuration (project dir: MAPLESTRUCT_PROJECT_DIR or the current directory)."""
    pd = project_dir or os.environ.get("MAPLESTRUCT_PROJECT_DIR") or pathlib.Path.cwd()
    return config.resolve(pathlib.Path(pd), cli=_CLI_CONFIG)


def _pref_weight():
    return cfg()["values"]["preferenceWeight"]


def _j(p):
    return json.loads(pathlib.Path(p).read_text(encoding="utf-8-sig"))


def _out(obj, code=0):
    print(json.dumps(obj, indent=2, ensure_ascii=False))
    return code


def _rel(target, base) -> str:
    try:
        return pathlib.Path(os.path.relpath(pathlib.Path(target).resolve(), pathlib.Path(base).resolve())).as_posix()
    except ValueError:            # different drives on Windows
        return pathlib.Path(target).resolve().as_posix()


def _p(sdir, st, key):
    v = st["paths"].get(key)
    return (pathlib.Path(sdir) / v).resolve() if v else None


def _strip(items):
    """Candidates as stored in session.json: no explanations (they contain personal preferences; regenerated on render)."""
    return [{k: v for k, v in c.items() if k != "explanation"} for c in items]


def _parse_set(items):
    ops = []
    for it in items or []:
        lhs, _, val = it.partition("=")
        scope, _, param = lhs.rpartition(".")
        scope = scope or "global"
        if param in P.REGISTRY and P.REGISTRY[param][0] not in ("hex",) and all(isinstance(v, int) for v in P.REGISTRY[param][0]):
            val = int(val)
        ops.append({"scope": scope, "param": param, "value": None if val in ("", "inherit") else val})
    return ops


def _refresh(st, sdir, head_before):
    """Persist, re-render previews/studio state, and export the official design system if the approved head changed."""
    session.save(st, sdir)
    tdir = _p(sdir, st, "templates")
    lib = templates.load(tdir) if tdir and pathlib.Path(tdir).is_dir() else []
    out = {"previews": previews.render(st, pathlib.Path(sdir), library=lib)}
    studio = _p(sdir, st, "studio")
    if studio and studio.exists():
        pers = _personal(st, sdir)
        (studio / "state.js").write_text(previews.studio_state(st, personal=pers and pers["studio"], library=lib,
                                                               session_hint=previews.session_label(sdir)), encoding="utf-8", newline="\n")
        out["studio_state"] = "updated"
    if st["head"] and st["head"] != head_before:
        out["exported"] = _export(st, sdir)
    gallery = _gallery(st, sdir)  # the gallery shows head/pending status, so it is rebuilt after every change
    if gallery:
        out["gallery"] = "updated"
    return out


def _export(st, sdir, dest=None):
    d = _p(sdir, st, "design")
    out = pathlib.Path(dest) if dest else _p(sdir, st, "designSystem")
    res = package.export_session(st, _j(d / "brief.json"), _j(d / "preferences.json")["events"],
                                 _j(d / "references.json")["references"], out)
    # Phase 08.1: page structure + decorations of the approved head (template composition applies when absent)
    from . import layout as LY
    lay = version_config(st).get("layout")
    (out / "layout.css").write_text(LY.css(lay), encoding="utf-8", newline="\n")
    (out / "layout.js").write_text(LY.site_js(lay), encoding="utf-8", newline="\n")
    return res


def version_config(st):
    return session.head_config(st) or {}


def _gallery(st, sdir, out=None, share=False, paths=None):
    """Write the Gallery. `share`: no profile data, no local profile id (session share)."""
    g = pathlib.Path(out) if out else _p(sdir, st, "gallery")
    if not g:
        return None
    g.mkdir(parents=True, exist_ok=True)
    tpl = {t["templateId"]: t for t in templates.load(_p(sdir, st, "templates"))}
    d = _p(sdir, st, "design")
    cards = _j(d / "references.json")["references"]
    name = _j(d / "brief.json").get("project", {}).get("name") or "this project"
    loc = paths or {k: _p(sdir, st, k) for k in ("shots", "site", "studio")}
    rel = lambda k: _rel(loc[k], g) if loc.get(k) else ""  # noqa: E731  (optional paths: shots/site/studio)
    shots = pathlib.Path(loc["shots"]) if loc.get("shots") else None
    page = previews.gallery(st, tpl, cards, rel("shots"), rel("site"), rel("studio"), personal=None if share else _personal(st, sdir),
                            project_name=name, session_hint=_rel(sdir, g) if not share else "<session>", share=share,
                            shot_exists=lambda n: bool(shots) and (shots / n).is_file(), library=list(tpl.values()))
    (g / "index.html").write_text(page, encoding="utf-8", newline="\n")
    (g / "gallery.css").write_text(previews.GALLERY_CSS, encoding="utf-8", newline="\n")
    (g / "gallery.js").write_text(previews.GALLERY_JS, encoding="utf-8", newline="\n")
    return str(g / "index.html")


def _rank(lib, brief, events, ctx, store, context, locks, count, cards=None):
    """Legacy (organisation/project preferences.json) + optional personal profile → explained recommendation."""
    prefs = preferences.effective(events, ctx["org"], user=ctx.get("user"), project=ctx.get("project"))["values"]
    brand = preferences.brand(events, ctx["org"])
    pw = _pref_weight()
    if not store:
        return templates.recommend(lib, brief, prefs, brand, count, pw)
    st_f = feedback.load(store)
    if st_f["owner"]["user"] != ctx.get("user"):
        raise session.SessionError("the profile belongs to another user (user isolation)")
    library = {t["templateId"]: t["params"] for t in lib}
    prof = learning.profile(st_f, library)
    eff = learning.effective(prof, dict(ctx, context=context), legacy_events=events, brand=brand, locks=locks)
    return templates.personalize(lib, brief, eff, legacy_prefs=prefs, brand=brand, locks=locks, count=count, cards=cards,
                                 pref_weight=pw)


def _store_path(sdir, ref):
    """session.personalization.profile → path ('@default' = the configured default profile store)."""
    if ref == DEFAULT_PROFILE:
        return config.profile_store(cfg())
    return (pathlib.Path(sdir) / ref).resolve()


def _store_ref(store, sdir):
    """How a session records its profile: '@default' when it is the configured default store (portable across moves)."""
    try:
        if pathlib.Path(store).resolve() == config.profile_store(cfg()).resolve():
            return DEFAULT_PROFILE
    except config.ConfigError:
        pass
    return _rel(store, sdir)


def _personal(st, sdir):
    """Explanations and effective preferences for the Gallery/Studio of a session with an attached profile.
    Computed when the pages are generated; personal data is not written into session.json."""
    pz = st.get("personalization")
    if not pz:
        return None
    store = _store_path(sdir, pz["profile"])
    if not store.exists():
        return {"missing": str(store)}
    d = _p(sdir, st, "design")
    brief, events = _j(d / "brief.json"), _j(d / "preferences.json")["events"]
    lib = templates.load(_p(sdir, st, "templates"))
    st_f = feedback.load(store)
    library = {t["templateId"]: t["params"] for t in lib} | {c["candidateId"]: c["params"] for c in st["candidates"]}
    prof = learning.profile(st_f, library)
    ctx = dict(st["context"], context=pz.get("context"))
    brand = preferences.brand(events, ctx["org"])
    eff = learning.effective(prof, ctx, legacy_events=events, brand=brand, locks=st["locks"])
    enforce = dict(brand) | {lk["param"]: lk["value"] for lk in st["locks"] if lk["scope"] == "global"}
    by_id = {t["templateId"]: t for t in lib}
    cards = _j(d / "references.json")["references"]
    W = templates.weights(_pref_weight())
    expl = {c["candidateId"]: templates.explain(by_id[c["templateId"]], brief, eff, c, enforce, cards, W)
            for c in st["candidates"] if c["templateId"] in by_id}
    items = [{k: i.get(k) for k in ("param", "value", "polarity", "kind", "status", "confidence", "support", "scope", "events")}
             for i in prof["items"]]
    return {"dataClass": st_f["dataClass"], "learning": st_f["settings"]["learning"], "context": ctx, "effective": eff,
            "explanations": expl, "items": items, "templates": prof["templates"], "suggestions": prof["suggestions"],
            "studio": {"dataClass": st_f["dataClass"], "learning": st_f["settings"]["learning"], "context": ctx, "items": items,
                       "applied": {k: {x: v[x] for x in ("value", "kind", "level", "confidence")} for k, v in eff["values"].items()},
                       "conflicts": eff["conflicts"]}}


def _share(st, sdir, out):
    """Shareable copy: Gallery + preview site + Studio + screenshots + design system, without personal preferences,
    the local profile id or session.json. Same relative layout as a workspace so every link keeps working."""
    import shutil
    if out.exists() and any(out.iterdir()):
        raise session.SessionError(f"{out} must be a new or empty folder")
    out.mkdir(parents=True, exist_ok=True)
    copied = {}
    for key, dest in (("site", "site"), ("studio", "studio"), ("designSystem", "design-system"), ("shots", "screenshots/candidates")):
        src = _p(sdir, st, key)
        if src and src.exists():
            shutil.copytree(src, out / dest, ignore=shutil.ignore_patterns("state.js"))
            copied[key] = dest
    if (pathlib.Path(sdir) / "preview").is_dir():
        shutil.copytree(pathlib.Path(sdir) / "preview", out / "design-session" / "preview")
    if "studio" in copied:
        (out / "studio" / "state.js").write_text(previews.studio_state(st, share=True), encoding="utf-8", newline="\n")
    _gallery(st, sdir, out=out / "gallery", share=True,
             paths={"shots": out / "screenshots/candidates" if "shots" in copied else None,
                    "site": out / "site" if "site" in copied else None, "studio": out / "studio" if "studio" in copied else None})
    leaks = [str(p.relative_to(out)) for p in out.rglob("*") if p.is_file() and p.suffix in (".html", ".js", ".json")
             and ('name="ade-personal"' in p.read_text(encoding="utf-8", errors="replace")
                  or '"personal": {' in p.read_text(encoding="utf-8", errors="replace"))]
    if leaks:
        shutil.rmtree(out)
        raise session.SessionError(f"personal data found in {leaks}; share copy removed")
    return {"shared": str(out), "gallery": str(out / "gallery" / "index.html"), "copied": sorted(copied.values()),
            "personalData": "none (no profile, explanations or local profile id; session.json not included)"}


def session_main(x) -> int:
    sdir = pathlib.Path(x.session_dir)
    if x.sub == "init":
        if (sdir / "session.json").exists() and not x.force:
            return _out({"error": "session exists (use --force to start over; history would be discarded)"}, 2)
        d = pathlib.Path(x.design)
        brief, events = _j(d / "brief.json"), _j(d / "preferences.json")["events"]
        org = brief["project"]["orgId"]
        probs = preferences.validate(events)
        lib = templates.load(x.templates)
        probs += templates.validate(lib, {c["refId"] for c in _j(d / "references.json")["references"]})
        if probs:
            return _out({"problems": probs}, 2)
        prefs = preferences.effective(events, org, user=x.user, project=x.project)["values"]
        brand_ev = preferences.brand_events(events, org)
        try:
            if x.profile == "default":
                x.profile = str(config.profile_store(cfg()))
            rec = _rank(lib, brief, events, {"user": x.user, "org": org, "project": x.project}, x.profile, x.context, [], x.count)
        except (session.SessionError, feedback.FeedbackError, OSError, ValueError) as e:
            return _out({"error": str(e)}, 2)
        paths ={k: _rel(v, sdir) for k, v in (("design", x.design), ("templates", x.templates), ("designSystem", x.design_system),
                                              ("site", x.site), ("gallery", x.gallery), ("studio", x.studio), ("shots", x.shots)) if v}
        sdir.mkdir(parents=True, exist_ok=True)
        st = session.new({"user": x.user, "org": org, "project": x.project}, paths, _strip(rec["candidates"]), _strip(rec["notRecommended"]), brand_ev)
        if x.profile:
            st["personalization"] = {"profile": _store_ref(x.profile, sdir), "context": x.context}
        session._log(st, "init", candidates=[c["candidateId"] for c in rec["candidates"]], prefs=prefs)
        res = _refresh(st, sdir, None)
        return _out({"candidates": [{k: c[k] for k in ("rank", "candidateId", "score", "minDistance")} for c in rec["candidates"]],
                     "notRecommended": rec["notRecommended"], "brandLocks": st["brandLocks"], "gallery": _gallery(st, sdir), **res})
    st = session.load(sdir)
    head_before = st["head"]
    try:
        if x.sub == "status":
            return _out({"context": st["context"], "head": st["head"], "redo": st["redo"], "pending": st["pending"],
                         "versions": [{k: v[k] for k in ("versionId", "parent", "kind", "approvedBy", "userConfirmed", "note")} for v in st["versions"]],
                         "locks": st["locks"], "brandLocks": st.get("brandLocks", []),
                         "candidates": [c["candidateId"] for c in st["candidates"]], "integrity": session.verify(st) or "ok",
                         "confirmation": [session.confirmation(st, v["versionId"]) for v in st["versions"]],
                         "rejected": [{k: r.get(k) for k in ("changeId", "rejectedBy", "rejectedAt", "reason", "excludeFromLearning")}
                                      for r in st.get("rejected", [])]})
        if x.sub == "log":
            return _out(st["log"])
        if x.sub == "diff":
            a = session.version(st, x.a)["config"] if x.a else session.head_config(st)
            b = session.version(st, x.b)["config"] if x.b else (st["pending"] or {}).get("config")
            if b is None:
                return _out({"error": "nothing to compare (no pending change; give two version ids)"}, 2)
            ca, cb = (theme.compile(a)["css"] if a else ""), theme.compile(b)["css"]
            changed = sorted(set(ca.splitlines()) ^ set(cb.splitlines()))
            return _out({"from": x.a or st["head"], "to": x.b or "pending", "params": session.diff(a, b), "cssLinesChanged": len(changed)})
        if x.sub == "add":
            lib = {t["templateId"]: t for t in templates.load(_p(sdir, st, "templates"))}
            if x.template_id not in lib:
                return _out({"error": f"no template {x.template_id!r} in the library", "library": sorted(lib)}, 2)
            c = session.add_template(st, lib[x.template_id])
            res = _refresh(st, sdir, head_before)
            return _out({"added": c["candidateId"], "candidates": [k["candidateId"] for k in st["candidates"]], **res})
        if x.sub == "generate":
            c = session.generate(st, x.seed, {e["key"]: e["value"] for e in preferences.brand_events(
                _j(_p(sdir, st, "design") / "preferences.json")["events"], st["context"]["org"])})
            res = _refresh(st, sdir, head_before)
            return _out({"generated": c, "gallery": _gallery(st, sdir), **res})
        if x.sub == "recommend":
            d = _p(sdir, st, "design")
            brief, events = _j(d / "brief.json"), _j(d / "preferences.json")["events"]
            lib = templates.load(_p(sdir, st, "templates"))
            probs = templates.validate(lib, {c["refId"] for c in _j(d / "references.json")["references"]})
            if probs:
                return _out({"problems": probs}, 2)
            ctx = st["context"]
            prefs = preferences.effective(events, ctx["org"], user=ctx["user"], project=ctx["project"])["values"]
            pz = st.get("personalization") or {}
            if str(x.profile) == "default":
                x.profile = config.profile_store(cfg())
            store = x.profile or (_store_path(sdir, pz["profile"]) if pz.get("profile") else None)
            context = x.context or pz.get("context")
            if x.no_profile:
                store, context = None, None
            rec = _rank(lib, brief, events, ctx, store, context, st["locks"], x.count)
            session.replace_candidates(st, _strip(rec["candidates"]), _strip(rec["notRecommended"]), prefs)
            if store:
                st["personalization"] = {"profile": _store_ref(store, sdir), "context": context}
            else:
                st.pop("personalization", None)
            res = _refresh(st, sdir, head_before)
            return _out({"mode": rec.get("mode", "standard"), "candidates": [{k: c.get(k) for k in ("rank", "candidateId", "score", "minDistance", "exploration", "explanation")}
                                                                              for c in rec["candidates"]],
                         "notRecommended": rec["notRecommended"], "profile": rec.get("profile"), **res})
        if x.sub == "gallery":
            return _out({"gallery": _gallery(st, sdir)})
        if x.sub == "shots":
            global LAST_SHOTS
            from . import browser_shots
            site, shots = _p(sdir, st, "site"), _p(sdir, st, "shots")
            if not (site and shots):
                return _out({"error": "the session has no site/shots paths"}, 2)
            ids = x.candidates.split(",") if x.candidates else [c["candidateId"] for c in st["candidates"]]
            LAST_SHOTS = browser_shots.candidate_shots(site, shots, ids)
            _gallery(st, sdir)
            return _out(LAST_SHOTS, 0 if LAST_SHOTS["status"] != "Failed" else 3)
        if x.sub == "share":
            return _out(_share(st, sdir, pathlib.Path(x.out)))
        if x.sub == "studio":
            return _out(_refresh(st, sdir, head_before))
        if x.sub == "select":
            takes = []
            for t in x.take or []:
                src, _, keys = t.partition(":")
                takes.append((src, [k for k in keys.split(",") if k]))
            pend = session.select(st, x.candidate, takes, source="cli", note=x.note or "")
        elif x.sub == "propose":
            ops = _parse_set(x.set)
            parsed = None
            if x.ops:
                data = _j(x.ops)
                ops += data["ops"] if isinstance(data, dict) else data
            if x.nl:
                parsed = intent.parse(x.nl)
                if parsed["unmatched"] or not parsed["ops"]:
                    return _out({"error": "could not map the whole request; restate unmatched parts as --set scope.param=value",
                                 **parsed}, 3)
                ops += parsed["ops"]
            pend = session.propose(st, ops, source="nl" if x.nl else ("studio" if x.ops else "cli"), note=x.note or (x.nl or ""))
            if parsed:
                pend["nl"] = {"text": x.nl, "notes": parsed["notes"]}
        elif x.sub == "rollback":
            pend = session.rollback(st, x.version, source="cli")
        elif x.sub == "accept":
            pend = st["pending"]
            v = session.accept(st, x.by, x.note or "", user_confirmed=not x.imported)
            saved = []
            if x.remember and pend and pend["kind"] == "change":
                store = _p(sdir, st, "design") / "preferences.json"
                data = _j(store)
                n = 1 + max([int(e["eventId"].split("-")[1]) for e in data["events"] if e["eventId"].split("-")[1].isdigit()] or [0])
                new = preferences.events_for(pend["ops"], x.remember, st["context"], n, f"accepted {v['versionId']} by {x.by}",
                                             pend.get("note") or "accepted design change")
                data["events"] += new
                probs = preferences.validate(data["events"])
                if probs:
                    raise session.SessionError("; ".join(probs))
                store.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
                saved = [e["eventId"] for e in new]
            res = _refresh(st, sdir, head_before)
            return _out({"accepted": v["versionId"], "head": st["head"], "preferencesSaved": saved, **res})
        elif x.sub == "reject":
            p = session.reject(st, x.by, x.reason or "", exclude_from_learning=x.exclude_from_learning)
            return _out({"rejected": p["changeId"], "excludeFromLearning": x.exclude_from_learning, **_refresh(st, sdir, head_before)})
        elif x.sub == "annotate":
            uc = {"yes": True, "no": False}.get(x.user_confirmed)
            rec = session.annotate(st, x.version, x.by, x.decision, x.note or "", uc)
            session.save(st, sdir)
            _gallery(st, sdir)
            return _out({"annotated": rec, "effective": session.confirmation(st, x.version)})
        elif x.sub in ("undo", "redo"):
            h = (session.undo if x.sub == "undo" else session.redo)(st, x.by)
            return _out({"head": h, **_refresh(st, sdir, head_before)})
        elif x.sub == "lock":
            lk = session.lock(st, x.scope, x.param, x.reason, x.by)
            return _out({"locked": lk, **_refresh(st, sdir, head_before)})
        elif x.sub == "unlock":
            lk = session.unlock(st, x.lock_id, x.by, x.confirm)
            return _out({"unlocked": lk, **_refresh(st, sdir, head_before)})
        elif x.sub == "export":
            return _out(_export(st, sdir, x.out))
        else:
            return _out({"error": f"unknown subcommand {x.sub}"}, 2)
        res = _refresh(st, sdir, head_before)
        return _out({"pending": pend["changeId"], "kind": pend["kind"], "diff": pend["diff"], "contrastMin": pend["contrastMin"],
                     "preview": "site/index.html?preview=pending", **({"nl": pend["nl"]} if "nl" in pend else {}), **res})
    except session.LockConflict as e:
        session.save(st, sdir)
        return _out({"error": "lock conflict — nothing changed. Ask the user whether to unlock (unlock <lockId> --confirm) "
                              "or to drop the conflicting part.", "conflicts": e.conflicts}, 4)
    except (session.SessionError, ValueError, OSError) as e:
        return _out({"error": str(e)}, 2)


NETWORK_COMMANDS = ("capture", "pipeline", "asset-fetch")


def research_main(x) -> int:
    """Phase 03.1 commands (external research, UI UX Pro Max, OpenDesign, end-to-end pipeline)."""
    if x.cmd == "discover":
        if x.add:
            if not (x.url and x.title and x.by and x.query):
                return _out({"error": "--add needs --url --title --by --query"}, 2)
            try:
                e = discover.add(x.add, x.url, x.title, x.kind, [m for m in x.modules.split(",") if m], [t for t in x.tags.split(",") if t],
                                 x.by, x.query, x.license, x.source_type)
            except ValueError as err:
                return _out({"error": str(err)}, 2)
            return _out({"added": e})
        if not x.design_dir:
            return _out({"error": "design_dir required"}, 2)
        cats = x.catalog or [str(pathlib.Path(__file__).resolve().parents[2] / "research" / "sources.json")]
        return _out({"weights": discover.WEIGHTS, "selected": discover.rank(discover.load(cats), _j(pathlib.Path(x.design_dir) / "brief.json"), x.top)})
    if x.cmd == "capture":
        vps = [tuple(int(n) for n in v.lower().split("x")) for v in (x.viewport or [])] or capture.VIEWPORTS
        rec = capture.run([{"url": u} for u in x.urls], x.out_dir, vps)
        refused = [p for p in rec["preflight"] if not p["allowed"]]
        failed = [c for c in rec["captured"] if not c["ok"]]
        return _out(rec, 0 if not refused and not failed and (rec["tool"] or {}).get("available", True) else 3)
    if x.cmd == "analyse":
        mods = [m for m in x.modules.split(",") if m]
        out = []
        for cap in capture.load(x.capture_dir):
            s = capture.summarize(cap)
            if s.get("ok"):
                out.append({"id": s["id"], "observations": capture.observations(s), "rules": capture.rules(s, "R-" + s["id"].upper()[:16]),
                            "params": capture.to_params(s), "summary": s})
        return _out({"pages": out, "modules": mods})
    if x.cmd == "uupm":
        ok, why = uupm.available()
        if not ok:
            return _out({"error": why}, 3)
        import datetime as _dt
        res = uupm.research(_j(pathlib.Path(x.design_dir) / "brief.json"), "REF-UUPM-BRIEF", _dt.date.today().isoformat())
        if x.out:
            pathlib.Path(x.out).write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        return _out({"query": res["query"], "params": res["params"], "card": res["card"], "problems": research.validate([res["card"]])})
    if x.cmd == "export-opendesign":
        return _out(opendesign.export(x.design_system_dir, x.dest_root, x.id, x.name, x.category))
    if x.cmd == "import-opendesign":
        t = opendesign.import_package(x.package_dir)
        t["params"] = P.normalize({**P.DEFAULTS, **t["params"]})
        probs = templates.validate([t])
        if x.out:
            pathlib.Path(x.out).write_text(json.dumps(t, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        return _out({"template": t, "problems": probs}, 0 if not probs else 2)
    if x.cmd == "asset-search":
        return _out(asset_library.search(x.query, x.kind, x.n))
    if x.cmd == "asset-fetch":
        try:
            r = asset_library.fetch_icon(x.name, x.weight, x.dest, x.manifest, x.base, x.source)
        except (ValueError, OSError) as err:
            return _out({"error": str(err)}, 2)
        return _out(r, 0 if not r["problems"] else 2)
    if x.cmd == "pipeline":
        rec = pipeline.run(x.design_dir, x.work_dir, catalogs=x.catalog, top=x.top, capture_mode=x.capture, captures_dir=x.captures,
                           use_uupm=not x.no_uupm, od_packages=x.opendesign, core_templates=x.templates, site=x.site, studio=x.studio,
                           count=x.count, user=x.user, project=x.project)
        bad = [s for s in rec["log"] if s.get("cardProblems") or s.get("templateProblems") or (s["step"] == "session" and s["exit"])]
        return _out(rec, 0 if not bad else 2)
    return 2


def registry_main(x):
    from . import registry_tools
    if x.action == "show":
        return _out(P.current())
    if x.action == "validate":
        try:
            reg = P.load(extensions=x.extension)
        except (ValueError, KeyError, OSError) as e:
            return _out({"valid": False, "error": str(e)}, 2)
        return _out({"valid": True, "registryVersion": reg["registryVersion"], "parameters": len(reg["params"]),
                     "engine": sum(e["css"]["mode"] == "engine" for e in reg["params"]),
                     "declarative": sum(e["css"]["mode"] != "engine" for e in reg["params"])})
    if x.action == "check":
        r = registry_tools.check(x.paths)
        return _out(r, 0 if r["ok"] else 2)
    if x.action == "migrate":
        r = {d: registry_tools.migrate(d, apply=x.apply) for d in x.paths}
        return _out(r, 0 if all(v.get("applied") or not v.get("rolledBack") for v in r.values()) else 2)
    r = {d: registry_tools.rollback(d, force=x.force) for d in x.paths}
    return _out(r, 0 if not any(v.get("error") for v in r.values()) else 2)


def main(argv=None):
    """Entry point. Expected failures (missing or unreadable files, invalid JSON or values) are reported as
    {"error": ...} with exit 2 instead of a traceback, so a calling agent can explain them (Phase 07)."""
    try:
        return _main(argv)
    except (OSError, ValueError, KeyError, session.SessionError, feedback.FeedbackError) as e:
        msg = f"{type(e).__name__}: {e}"
        if isinstance(e, FileNotFoundError):
            msg = f"file or folder not found: {e.filename}"
        print(json.dumps({"error": msg}, indent=2, ensure_ascii=False))
        return 2


def _main(argv=None):
    ap = argparse.ArgumentParser(prog="maplestruct design")
    ap.add_argument("--config-set", action="append", metavar="KEY=VALUE", help="override a configuration value for this run")
    sub = ap.add_subparsers(dest="cmd", required=True)
    from . import evaluation_cli, integration_cli, preference_cli, runtime_cli
    runtime_cli.register(sub)
    integration_cli.register(sub)
    evaluation_cli.register(sub)
    preference_cli.register(sub)
    from . import workspace_cli
    workspace_cli.register(sub)
    b = sub.add_parser("build"); b.add_argument("design_dir"); b.add_argument("out_dir")
    r = sub.add_parser("research"); r.add_argument("design_dir")
    a = sub.add_parser("assets"); a.add_argument("manifest"); a.add_argument("base")
    u = sub.add_parser("url"); u.add_argument("url")
    p = sub.add_parser("prefs"); p.add_argument("file"); p.add_argument("org"); p.add_argument("page", nargs="?")
    p.add_argument("--user"); p.add_argument("--project"); p.add_argument("--component")
    t = sub.add_parser("templates"); t.add_argument("templates_dir"); t.add_argument("--refs")
    rc = sub.add_parser("recommend"); rc.add_argument("design_dir"); rc.add_argument("templates_dir")
    rc.add_argument("--count", type=int); rc.add_argument("--user"); rc.add_argument("--project")
    rc.add_argument("--profile", help="feedback store of --user (Phase 06 personalized ranking)"); rc.add_argument("--context")
    n = sub.add_parser("nl"); n.add_argument("text")
    s = sub.add_parser("session"); ss = s.add_subparsers(dest="sub", required=True)
    i = ss.add_parser("init"); i.add_argument("session_dir")
    for opt in ("--design", "--templates", "--design-system"):
        i.add_argument(opt, required=True)
    for opt in ("--site", "--gallery", "--studio", "--shots"):
        i.add_argument(opt)
    i.add_argument("--user", required=True); i.add_argument("--project", required=True)
    i.add_argument("--count", type=int); i.add_argument("--force", action="store_true")
    i.add_argument("--profile", help="feedback store of --user (personalized ranking)"); i.add_argument("--context", help="site-purpose context, e.g. finance-backend")
    for name in ("status", "log", "gallery", "studio"):
        ss.add_parser(name).add_argument("session_dir")
    sh_ = ss.add_parser("shots", help="candidate screenshots for the Gallery (needs Edge/Chrome)")
    sh_.add_argument("session_dir"); sh_.add_argument("--candidates", help="comma-separated ids (default: all)")
    sr_ = ss.add_parser("share", help="copy Gallery + previews to OUT without personal preferences")
    sr_.add_argument("session_dir"); sr_.add_argument("out")
    g = ss.add_parser("generate"); g.add_argument("session_dir"); g.add_argument("--seed", type=int)
    ad = ss.add_parser("add", help="add a library template as a candidate (Gallery: more directions)")
    ad.add_argument("session_dir"); ad.add_argument("template_id")
    rr = ss.add_parser("recommend", help="re-run recommendation against the current template library; keeps versions, pending and locks")
    rr.add_argument("session_dir"); rr.add_argument("--count", type=int)
    rr.add_argument("--profile", type=pathlib.Path); rr.add_argument("--context"); rr.add_argument("--no-profile", action="store_true",
                                                                                                  help="detach the profile; standard ranking")
    sl = ss.add_parser("select"); sl.add_argument("session_dir"); sl.add_argument("candidate"); sl.add_argument("--take", action="append")
    sl.add_argument("--note")
    pr = ss.add_parser("propose"); pr.add_argument("session_dir"); pr.add_argument("--set", action="append"); pr.add_argument("--ops")
    pr.add_argument("--nl"); pr.add_argument("--note")
    ac = ss.add_parser("accept"); ac.add_argument("session_dir"); ac.add_argument("--by", required=True); ac.add_argument("--note")
    ac.add_argument("--remember", choices=["user", "org", "project"])
    ac.add_argument("--unconfirmed", "--import", dest="imported", action="store_true",
                    help="approval not made by the user (imported baseline, scripted demo): recorded as userConfirmed=false")
    rj = ss.add_parser("reject"); rj.add_argument("session_dir"); rj.add_argument("--by", required=True); rj.add_argument("--reason")
    rj.add_argument("--exclude-from-learning", action="store_true", help="never use this proposal as preference evidence")
    an_ = ss.add_parser("annotate", help="append a status record to an approved version (history is not edited)")
    an_.add_argument("session_dir"); an_.add_argument("version"); an_.add_argument("--by", required=True)
    an_.add_argument("--decision", required=True); an_.add_argument("--note"); an_.add_argument("--user-confirmed", choices=["yes", "no"])
    rg = sub.add_parser("registry", help="parameter registry: show | validate | check | migrate | rollback")
    rg.add_argument("action", choices=["show", "validate", "check", "migrate", "rollback"]); rg.add_argument("paths", nargs="*")
    rg.add_argument("--extension", action="append", default=[]); rg.add_argument("--apply", action="store_true")
    rg.add_argument("--force", action="store_true")
    for name in ("undo", "redo"):
        q = ss.add_parser(name); q.add_argument("session_dir"); q.add_argument("--by", required=True)
    rb = ss.add_parser("rollback"); rb.add_argument("session_dir"); rb.add_argument("version")
    df = ss.add_parser("diff"); df.add_argument("session_dir"); df.add_argument("a", nargs="?"); df.add_argument("b", nargs="?")
    lk = ss.add_parser("lock"); lk.add_argument("session_dir"); lk.add_argument("scope"); lk.add_argument("param")
    lk.add_argument("--reason", required=True); lk.add_argument("--by", required=True)
    ul = ss.add_parser("unlock"); ul.add_argument("session_dir"); ul.add_argument("lock_id"); ul.add_argument("--by", required=True)
    ul.add_argument("--confirm", action="store_true")
    ex = ss.add_parser("export"); ex.add_argument("session_dir"); ex.add_argument("out", nargs="?")
    dv = sub.add_parser("discover"); dv.add_argument("design_dir", nargs="?"); dv.add_argument("--catalog", action="append")
    dv.add_argument("--top", type=int, default=5); dv.add_argument("--add"); dv.add_argument("--url"); dv.add_argument("--title")
    dv.add_argument("--kind", default="design-system-docs"); dv.add_argument("--modules", default=""); dv.add_argument("--tags", default="")
    dv.add_argument("--by"); dv.add_argument("--query"); dv.add_argument("--license")
    dv.add_argument("--source-type", help="design-documentation | component-demo | live-application | template-gallery | asset-repository | tool-dataset")
    cp = sub.add_parser("capture"); cp.add_argument("out_dir"); cp.add_argument("urls", nargs="+"); cp.add_argument("--viewport", action="append")
    an = sub.add_parser("analyse"); an.add_argument("capture_dir"); an.add_argument("--modules", default="")
    uu = sub.add_parser("uupm"); uu.add_argument("design_dir"); uu.add_argument("--out")
    eo = sub.add_parser("export-opendesign"); eo.add_argument("design_system_dir"); eo.add_argument("dest_root")
    eo.add_argument("--id"); eo.add_argument("--name"); eo.add_argument("--category", default="MapleStruct Export")
    io_ = sub.add_parser("import-opendesign"); io_.add_argument("package_dir"); io_.add_argument("--out")
    pl = sub.add_parser("pipeline"); pl.add_argument("design_dir"); pl.add_argument("work_dir")
    pl.add_argument("--capture", choices=["live", "reuse", "off"], default="live"); pl.add_argument("--captures")
    pl.add_argument("--catalog", action="append"); pl.add_argument("--top", type=int, default=5); pl.add_argument("--no-uupm", action="store_true")
    pl.add_argument("--opendesign", action="append", default=[]); pl.add_argument("--templates"); pl.add_argument("--site"); pl.add_argument("--studio")
    pl.add_argument("--count", type=int, default=6); pl.add_argument("--user", default="pipeline-user"); pl.add_argument("--project")
    asr = sub.add_parser("asset-search"); asr.add_argument("query"); asr.add_argument("--kind"); asr.add_argument("-n", type=int, default=10)
    af = sub.add_parser("asset-fetch"); af.add_argument("kind", choices=["icon"]); af.add_argument("name"); af.add_argument("--weight", default="regular")
    af.add_argument("--dest", required=True); af.add_argument("--manifest", required=True); af.add_argument("--base", required=True)
    af.add_argument("--source", default="phosphor-core")
    x = ap.parse_args(argv)
    global _CLI_CONFIG
    try:
        _CLI_CONFIG = config.parse_sets(x.config_set)
        cfg()                                            # invalid configuration: refuse before doing anything
    except config.ConfigError as e:
        return _out({"error": f"configuration: {e}"}, 2)
    if x.cmd in ("version", "config", "doctor", "start", "preview-context"):
        return runtime_cli.run(x)
    if x.cmd in NETWORK_COMMANDS and not (x.cmd == "pipeline" and x.capture != "live"):
        if cfg()["values"]["network"] != "guarded":
            return _out({"error": "online research is off (default). It is optional: enable it only with the user's consent via "
                                  "`maplestruct design config set network guarded`; all traffic then goes through the local filtering proxy, "
                                  "which is not operating-system isolation. Offline alternatives: `pipeline --capture off|reuse`.",
                         "network": "off"}, 5)
    if x.cmd == "workspace":
        from . import workspace_cli
        return workspace_cli.run(x)
    if x.cmd == "integrate":
        return integration_cli.run(x)
    if x.cmd == "evaluate":
        return evaluation_cli.run(x)
    if x.cmd in ("feedback", "profile"):
        return preference_cli.run(x)
    if x.cmd in ("discover", "capture", "analyse", "uupm", "export-opendesign", "import-opendesign", "pipeline", "asset-search", "asset-fetch"):
        return research_main(x)

    if x.cmd == "session":
        return session_main(x)
    if x.cmd == "registry":
        return registry_main(x)
    if x.cmd == "build":
        d = pathlib.Path(x.design_dir)
        res = package.build_package(_j(d / "brief.json"), _j(d / "preferences.json")["events"],
                                    _j(d / "references.json")["references"], pathlib.Path(x.out_dir))
        bad = [c for c in res["model"]["contrast"] if not c["pass"]]
        return _out({"written": [f["path"] for f in res["manifest"]["files"]] + ["manifest.json"],
                     "preferences": res["prefs"]["values"], "contrast_failures": bad})
    if x.cmd == "research":
        d = pathlib.Path(x.design_dir)
        cards, brief = _j(d / "references.json")["references"], _j(d / "brief.json")
        probs = research.validate(cards)
        return _out({"problems": probs, "ranking": research.rank(cards, brief)}, 0 if not probs else 2)
    if x.cmd == "assets":
        probs = assets.validate(_j(x.manifest), pathlib.Path(x.base))
        return _out({"valid": not probs, "problems": probs}, 0 if not probs else 2)
    if x.cmd == "url":
        ok, why = url_policy.check_url(x.url)
        print(json.dumps({"allowed": ok, "reason": why}))
        return 0 if ok else 2
    if x.cmd == "prefs":
        ev = _j(x.file)["events"]
        return _out({"problems": preferences.validate(ev), **preferences.effective(ev, x.org, x.page, user=x.user,
                                                                                    project=x.project, component=x.component),
                     "brand": preferences.brand(ev, x.org)})
    if x.cmd == "templates":
        lib = templates.load(x.templates_dir)
        refs = {c["refId"] for c in _j(x.refs)["references"]} if x.refs else None
        probs = templates.validate(lib, refs)
        return _out({"templates": [{"templateId": t["templateId"], "name": t["name"], "summary": templates.describe(t["params"])}
                                   for t in lib], "problems": probs}, 0 if not probs else 2)
    if x.cmd == "recommend":
        d = pathlib.Path(x.design_dir)
        brief, ev = _j(d / "brief.json"), _j(d / "preferences.json")["events"]
        org = brief["project"]["orgId"]
        if x.profile and not x.user:
            return _out({"error": "--profile needs --user (the profile owner)"}, 2)
        try:
            return _out(_rank(templates.load(x.templates_dir), brief, ev, {"user": x.user, "org": org, "project": x.project},
                              x.profile, x.context, [], x.count, _j(d / "references.json")["references"]))
        except (session.SessionError, feedback.FeedbackError) as e:
            return _out({"error": str(e)}, 2)
    if x.cmd == "nl":
        return _out(intent.parse(x.text))


if __name__ == "__main__":
    sys.exit(main())
