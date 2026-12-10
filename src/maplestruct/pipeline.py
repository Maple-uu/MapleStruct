"""End-to-end research pipeline (Phase 03.1): brief → discovery → real-page capture → research cards and design rules →
candidate templates (research / UI UX Pro Max / OpenDesign) → design session (Gallery, Studio) in a separate workspace.

The pipeline stops where the user's decisions begin: it opens a session with recommended candidates; selection,
fine-tuning, acceptance and export are the ordinary `session select / propose / accept / export` commands, run by the
user (or, in scripted demos on temporary copies, with `--unconfirmed`). It never edits the source design directory,
the core template library or another session.

Research-derived templates borrow *structure* (composition, navigation, containers, type class, density, radius) from
measured pages, never brand: the accent is the brief's own brand colour and the measured colour is kept only as
provenance. Every generated template must pass MapleStruct's WCAG contrast gate like any other.
"""
from __future__ import annotations

import datetime
import json
import os
import pathlib
import shutil

from . import capture, discover, opendesign, research, templates, theme, uupm
from . import params as P

ROOT = pathlib.Path(__file__).resolve().parents[2]


def _w(p: pathlib.Path, obj) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _j(p):
    return json.loads(pathlib.Path(p).read_text(encoding="utf-8-sig"))


def make_template(tid: str, name: str, mapped: dict, brief: dict, *, origin: str, summary: str, layout: str, components: str,
                  references: list[dict], license_note: str, provenance: dict, modules: list[str], strengths: list[str],
                  limitations: list[str], keep_accent: bool = False) -> dict:
    prm = {**P.DEFAULTS, **{k: v for k, v in mapped.items() if k in P.REGISTRY}}
    adjustments = []
    brand = (brief.get("brand") or {}).get("primary_hex")
    if not keep_accent and brand:
        if mapped.get("accent") and mapped["accent"] != brand:
            adjustments.append(f"accent {mapped['accent']} (measured) replaced by brief brand colour {brand}: borrow structure, not brand")
        prm["accent"] = brand
    prm = P.normalize(prm)
    bad = [r for r in theme.build(prm)["contrast"] if not r["pass"]]
    if bad and prm["accent"] != P.DEFAULTS["accent"]:
        adjustments.append(f"accent {prm['accent']} failed contrast ({bad[0]}) → default accent")
        prm["accent"] = P.DEFAULTS["accent"]
    rec = brief.get("recommendation", {})
    return {"templateId": tid, "name": name, "version": "0.1.0", "origin": origin, "summary": summary,
            "suitableFor": {"purposes": rec.get("purposeTags", []), "audiences": rec.get("audienceTags", []), "modules": modules},
            "params": prm, "layout": layout, "components": components, "references": references, "strengths": strengths,
            "limitations": limitations, "license": license_note, "schema": "ade.template/0.1",
            "provenance": {**provenance, "mappedParams": sorted(k for k in mapped if k in P.REGISTRY),
                           "adjustments": adjustments, "generatedAt": datetime.date.today().isoformat()}}


def _copytree(src, dst):
    if src and pathlib.Path(src).exists():
        if pathlib.Path(dst).exists():
            shutil.rmtree(dst)
        shutil.copytree(src, dst)
        return True
    return False


def run(design_dir, work_dir, *, catalogs=None, top=5, capture_mode="live", captures_dir=None, use_uupm=True,
        od_packages=(), core_templates=None, site=None, studio=None, count=6, user="pipeline-user", project=None,
        fetch_robots=None) -> dict:
    design_dir, work = pathlib.Path(design_dir), pathlib.Path(work_dir)
    today = datetime.date.today().isoformat()
    log: list[dict] = []
    brief = _j(design_dir / "brief.json")
    project = project or brief["project"]["name"].lower().replace(" ", "-")
    # 0 — workspace (the source design directory is copied, never modified)
    wd = work / "design"
    if wd.exists():
        shutil.rmtree(wd)
    shutil.copytree(design_dir, wd)
    refs_doc = _j(wd / "references.json")
    cards = refs_doc["references"]
    known = {c["refId"] for c in cards}
    # 1 — discovery
    cats = [pathlib.Path(c) for c in (catalogs or [ROOT / "research" / "sources.json"])]
    ranked = discover.rank(discover.load(cats), brief, top)
    _w(work / "research" / "discovery.json", {"brief": brief["project"]["name"], "catalogs": [str(c) for c in cats],
                                              "weights": discover.WEIGHTS, "selected": ranked})
    log.append({"step": "discover", "selected": [r["id"] for r in ranked]})
    # 2 — capture (live, reuse a previous capture directory, or off)
    cap_dir = pathlib.Path(captures_dir) if captures_dir else work / "research" / "captures"
    # D-052: documentation pages are not style evidence — they are read as text research, not captured for style
    style_sources = [r for r in ranked if r.get("styleEvidence", True)]
    skipped_docs = [{"id": r["id"], "sourceType": r.get("sourceType"), "reason": "source type supports no style conclusions"}
                    for r in ranked if not r.get("styleEvidence", True)]
    if capture_mode == "live":
        run_rec = capture.run([{"id": r["id"], "url": r["url"]} for r in style_sources], cap_dir, fetch_robots=fetch_robots)
        log.append({"step": "capture", "mode": "live", "preflight": [{k: p[k] for k in ("id", "allowed", "reason")} for p in run_rec["preflight"]],
                    "tool": run_rec["tool"], "captured": run_rec["captured"], "guard": {k: (run_rec.get("guard") or {}).get(k)
                                                                                         for k in ("started", "allowed", "denied")},
                    "notCapturedForStyle": skipped_docs})
    else:
        log.append({"step": "capture", "mode": capture_mode, "dir": str(cap_dir), "notCapturedForStyle": skipped_docs})
    caps = {c["id"]: c for c in capture.load(cap_dir)} if capture_mode != "off" and cap_dir.exists() else {}
    summaries = []
    new_cards, tpls = [], []
    by_src = {r["id"]: r for r in ranked}
    for sid, r in by_src.items():
        cap = caps.get(sid)
        if not cap:
            continue
        s = capture.summarize(cap)
        if not s.get("ok"):
            continue
        summaries.append(s)
        ref_id = "REF-CAP-" + sid.upper()[:24]
        if ref_id in known:
            continue
        card = capture.card_for(s, ref_id, r["title"], r.get("matchedModules") or brief.get("modules", [])[:1],
                                f"Code: {r.get('codeLicense')} (repository); page content, screenshots and brand: reference only", source=r)
        new_cards.append(card)
        mapped, dropped = research.allowed_style_params(r, capture.to_params(s))
        if not mapped:
            log.append({"step": "template-skipped", "source": sid, "sourceType": card["sourceType"],
                        "reason": "source type supports no style parameters (D-052)"})
            continue
        tpls.append(make_template(
            "res-" + sid, f"{r['title'].split(' —')[0].split(' |')[0]} (research)", mapped, brief,
            origin="research-capture", summary=f"Structure measured from {r['title']} at {s['viewport'][0]}px: "
            f"{mapped.get('layout', 'cards')} composition, {s['nav']} navigation, {s['card']} containers, {s['radius']} radius, {s['fontClass']} type.",
            layout=f"{mapped.get('layout', 'cards')} composition; navigation {s['nav']}; content max ≈ {s['contentMaxWidth']} px",
            components=f"{s['card']} containers ({int(s['cardShadowShare'] * 100)}% shadow / {int(s['cardBorderShare'] * 100)}% border), radius ≈ {s['radiusPx']} px",
            references=[{"refId": ref_id, "borrowed": ", ".join(sorted(k for k in mapped if k != "accent"))}],
            license_note="Template definition: project-owned (ADE), derived from measurements. Source pages are reference-only; no code, CSS, assets, brand colours or copy taken.",
            provenance={"source": "capture", "captureId": sid, "url": s["url"], "measuredAccent": s.get("accent"), "evidence": card["evidence"],
                        "sourceType": card["sourceType"], "droppedParams": dropped},
            modules=sorted(set(r.get("matchedModules") or []) | set(brief.get("modules", []))),
            strengths=[f"Grounded in a real page measured on {s['capturedAt'][:10]}"],
            limitations=([f"{card['sourceType']}: page-level parameters not evidenced and left at defaults ({', '.join(dropped)})"] if dropped else []) +
                        ["Only parameters the measurements support are mapped; the rest are ADE defaults",
                         "Heuristic mapping (see capture.to_params); review the screenshot before choosing"]))
    _w(work / "research" / "summaries.json", summaries)
    log.append({"step": "analyse", "pages": len(summaries), "cards": [c["refId"] for c in new_cards]})
    # 3 — UI UX Pro Max (offline dataset)
    ok, why = uupm.available()
    if use_uupm and ok:
        res = uupm.research(brief, "REF-UUPM-BRIEF", today, density=7 if brief.get("density") == "compact" else None)
        _w(work / "research" / "uupm.json", res)
        if "REF-UUPM-BRIEF" not in known:
            new_cards.append(res["card"])
        style = res["designSystem"].get("style", {}).get("name", "style")
        tpls.append(make_template(
            "uupm-" + style.lower().replace(" ", "-").replace(".", "-")[:30], f"{style} (UI UX Pro Max)", res["params"], brief,
            origin="uupm-dataset", summary=f"UI UX Pro Max {why} suggestion for '{res['query'][:60]}': {style}; "
            f"type {res['designSystem'].get('typography', {}).get('heading')} / {res['designSystem'].get('typography', {}).get('body')} mapped to system fonts.",
            layout=f"{res['params'].get('layout', 'cards')} composition (from style keywords)",
            components="Mapped from dataset style keywords; no dataset CSS used.",
            references=[{"refId": "REF-UUPM-BRIEF", "borrowed": "style family, type class, density"}],
            license_note="Template definition: project-owned (ADE). Dataset: MIT (ui-ux-pro-max-cli); suggested web fonts not shipped.",
            provenance={"source": "uupm", "version": why, "query": res["query"], "style": style,
                        "suggestedPalette": res["designSystem"].get("colors", {})},
            modules=brief.get("modules", []), strengths=["Curated style/UX knowledge reused instead of re-written"],
            limitations=["Dataset suggestion, not observed practice", "Web-font pairing replaced by a system font class"]))
        log.append({"step": "uupm", "version": why, "style": style, "rules": len(res["card"]["derivedRules"])})
    else:
        log.append({"step": "uupm", "skipped": why if not ok else "disabled"})
    # 4 — OpenDesign packages (file contract import)
    for pkg in od_packages:
        t = opendesign.import_package(pkg)
        t["suitableFor"]["purposes"] = brief.get("recommendation", {}).get("purposeTags", [])
        t["params"] = P.normalize({**P.DEFAULTS, **t["params"]})
        tpls.append(t)
        log.append({"step": "opendesign-import", "package": str(pkg), "templateId": t["templateId"]})
    # 5 — write cards, rules, templates (+ library.json that includes the core library)
    refs_doc["references"] = cards + new_cards
    refs_doc.setdefault("retrievalNote", "")
    refs_doc["retrievalNote"] += f" Phase 03.1 pipeline {today}: {len(new_cards)} cards added by `maplestruct design pipeline` (capture / UI UX Pro Max)."
    _w(wd / "references.json", refs_doc)
    probs = research.validate(refs_doc["references"])
    rules = [{"ruleId": r["ruleId"], "text": r["text"], "refId": c["refId"], "evidenceType": c["evidenceType"], "modules": c["modules"],
              "status": "candidate"} for c in new_cards for r in c["derivedRules"]]
    _w(work / "research" / "rules.json", {"schema": "ade.design-rules/0.1", "note": "Candidate rules: adopted only when listed in brief.appliedRules by the user.", "rules": rules})
    tdir = work / "templates"
    if tdir.exists():
        shutil.rmtree(tdir)
    tdir.mkdir(parents=True)
    for t in tpls:
        _w(tdir / f"{t['templateId']}.json", t)
    core = pathlib.Path(core_templates or ROOT / "templates")
    try:
        inc = os.path.relpath(core.resolve(), tdir.resolve()).replace("\\", "/")
    except ValueError:  # different drive on Windows: fall back to an absolute path
        inc = core.resolve().as_posix()
    _w(tdir / "library.json", {"schema": "ade.template-library/0.1", "include": [inc]})
    lib = templates.load(tdir)
    tprobs = templates.validate(lib, {c["refId"] for c in refs_doc["references"]})
    log.append({"step": "synthesize", "templates": [t["templateId"] for t in tpls], "libraryTotal": len(lib), "cardProblems": probs, "templateProblems": tprobs})
    # 6 — session in the workspace (Gallery / Studio / preview CSS)
    for name, src in (("site", site), ("studio", studio)):
        _copytree(src, work / name)
    session_out = None
    if not probs and not tprobs:
        from . import cli
        args = ["session", "init", str(work / "design-session"), "--design", str(wd), "--templates", str(tdir),
                "--design-system", str(work / "design-system"), "--gallery", str(work / "gallery"), "--shots", str(work / "screenshots" / "candidates"),
                "--user", user, "--project", project, "--count", str(count), "--force"]
        if (work / "site").exists():
            args += ["--site", str(work / "site")]
        if (work / "studio").exists():
            args += ["--studio", str(work / "studio")]
        import contextlib
        import io
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = cli.main(args)
        session_out = {"exit": code, "result": json.loads(buf.getvalue())}
        log.append({"step": "session", "exit": code, "candidates": [c["candidateId"] for c in session_out["result"].get("candidates", [])]})
    record = {"schema": "ade.pipeline-run/0.1", "at": datetime.datetime.now().isoformat(timespec="seconds"), "brief": str(design_dir),
              "workspace": str(work), "log": log}
    _w(work / "pipeline.json", record)
    (work / "PIPELINE_REPORT.md").write_text(report(record, summaries, new_cards, tpls, session_out), encoding="utf-8")
    return record


def report(rec, summaries, cards, tpls, session_out) -> str:
    L = ["# Research pipeline report", "", f"Run {rec['at']} · brief `{rec['brief']}` · workspace `{rec['workspace']}`", "",
         "Generated by `ade design pipeline`. Third-party pages are reference-only; templates borrow structure, not brand.", "",
         "## Steps", ""]
    for s in rec["log"]:
        L.append(f"- **{s['step']}** — " + ", ".join(f"{k}: {json.dumps(v, ensure_ascii=False)[:300]}" for k, v in s.items() if k != "step"))
    L += ["", "## Measured pages", "", "|Source|Nav|Layout signal|Cards (shadow/border)|Radius|Type|Row/ctrl px|axe violations|", "|---|---|---|---|---|---|---|---|"]
    for s in summaries:
        ax = s.get("axe") or {}
        L.append(f"|{s['id']}|{s['nav']}{'/' + s['navStyle'] if s.get('navStyle') else ''}|max {s['contentMaxWidth']}px|{s['cards']} ({int(s['cardShadowShare']*100)}%/{int(s['cardBorderShare']*100)}%)|"
                 f"{s['radiusPx']}px|{s['fontClass']} {s['bodySize']}px|{s.get('tableRowHeight')}/{s.get('controlHeight')}|{len(ax.get('violations', [])) if ax else '-'}|")
    L += ["", "## Research cards added", ""] + [f"- {c['refId']} ({c['evidenceType']}): {len(c['derivedRules'])} rules — {c['title']}" for c in cards]
    L += ["", "## Candidate templates generated", "", "|Template|Origin|Structure|Adjustments|", "|---|---|---|---|"]
    for t in tpls:
        L.append(f"|{t['templateId']}|{t['origin']}|{templates.describe(t['params'])}|{'; '.join((t.get('provenance') or {}).get('adjustments', [])) or '-'}|")
    if session_out:
        L += ["", "## Session", "", "Recommended candidates (relevance + diversity across the core and research libraries):", ""]
        L += [f"{c['rank']}. {c['candidateId']} — score {c['score']}, min distance {c['minDistance']}" for c in session_out["result"].get("candidates", [])]
        L += ["", "Next (user decisions): open `gallery/index.html`, then `session select … <candidate>`, `session propose …`, "
              "`session accept … --by <name>`; the approved head is exported to `design-system/`."]
    return "\n".join(L) + "\n"
