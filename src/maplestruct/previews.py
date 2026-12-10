"""Preview artefacts for a design session: per-candidate/version/pending CSS, the static Template Gallery and the
Studio state file. All outputs are local files (no server, no network); HTML is escaped; CSP is set in each page.
"""
from __future__ import annotations

import html
import json
import pathlib

from . import params as P
from . import session as S
from . import theme



def candidate_config(c: dict) -> dict:
    return {"template": c["candidateId"], "global": c["params"], "pages": {}, "components": {}}


def library_params(st: dict, t: dict) -> dict:
    """A library template as it would look in this session: brand locks applied (as for candidates)."""
    return P.normalize({**t["params"], **{lk["param"]: lk["value"] for lk in st.get("brandLocks", [])}})


def _layout_css(config) -> str:
    """Phase 08.1: a version or pending change with a structured layout previews its layout too (nothing otherwise)."""
    from . import layout
    return ("\n" + layout.css(config["layout"])) if config.get("layout") else ""


def render(st: dict, sdir: pathlib.Path, library: list[dict] | None = None) -> list[str]:
    """(Re)write preview/*.css. Stale files are removed so a rejected change can never be previewed as current.
    Phase 08: `library` templates that are not candidates get library-<id>.css so the Gallery can show "more
    directions" live; they are previews only (never selectable until added with `session add`)."""
    pdir = sdir / "preview"
    pdir.mkdir(parents=True, exist_ok=True)
    for f in pdir.glob("*.css"):
        f.unlink()
    written = []
    for c in st["candidates"]:
        written.append(_w(pdir / f"candidate-{c['candidateId']}.css", theme.compile(candidate_config(c))["css"]))
    for v in st["versions"]:
        written.append(_w(pdir / f"version-{v['versionId']}.css", theme.compile(v["config"])["css"] + _layout_css(v["config"])))
    if st["pending"]:
        written.append(_w(pdir / "pending.css", theme.compile(st["pending"]["config"])["css"] + _layout_css(st["pending"]["config"])))
    have = {c["templateId"] for c in st["candidates"]} | {c["candidateId"] for c in st["candidates"]}
    for lt in library or []:
        if lt["templateId"] in have:
            continue
        try:
            css = theme.compile({"template": lt["templateId"], "global": library_params(st, lt), "pages": {}, "components": {}})["css"]
        except ValueError:              # brand locks make this template inaccessible: it is not offered
            continue
        written.append(_w(pdir / f"library-{lt['templateId']}.css", css))
    return written


def _w(p: pathlib.Path, text: str) -> str:
    p.write_text(text, encoding="utf-8", newline="\n")
    return p.name


def session_label(sdir) -> str:
    """Portable name of a session for messages to the agent: "<workspace>/<session>" (never an absolute local path)."""
    p = pathlib.Path(sdir).resolve()
    return f"{p.parent.name}/{p.name}"


def studio_state(st: dict, parity_extra: list[dict] | None = None, personal: dict | None = None, share: bool = False,
                 library: list[dict] | None = None, session_hint: str = "<session>") -> str:
    """window.ADE_STUDIO = {...}: everything the Studio needs, plus Python-compiled parity cases for its self-test.
    Phase 08: layer groups for mixing, library templates (take parts from any direction), version history (before/after
    comparison, start from a version) and the pending change's config (continue from a change proposed in words)."""
    head = S.head_config(st)
    cases = [candidate_config(c) for c in st["candidates"]] + (parity_extra or [])
    if head:
        cases.append(head)
    have = {c["templateId"] for c in st["candidates"]} | {c["candidateId"] for c in st["candidates"]}
    lib = []
    for lt in library or []:
        if lt["templateId"] in have:
            continue
        prm = library_params(st, lt)
        try:
            theme.compile({"template": lt["templateId"], "global": prm, "pages": {}, "components": {}})
        except ValueError:
            continue
        lib.append({"templateId": lt["templateId"], "name": lt["name"], "params": prm})
    data = {"schema": "ade.studio-state/0.1", "registry": P.registry_json(), "pages": list(P.PAGES), "components": list(P.COMPONENTS),
            "layers": P.META.get("layers", {}), "groups": P.groups(),
            "candidates": [{"candidateId": c["candidateId"], "name": c.get("name", c["candidateId"]), "params": c["params"]}
                           for c in st["candidates"]],
            "library": lib,
            "versions": [{"versionId": v["versionId"], "parent": v.get("parent"), "template": v["config"].get("template"),
                          "approvedBy": None if share else v.get("approvedBy"), "userConfirmed": v.get("userConfirmed", True),
                          "approvedAt": v.get("approvedAt"), "config": v["config"]} for v in st["versions"]],
            "head": st["head"], "headConfig": head, "locks": st["locks"] + st.get("brandLocks", []),
            "pending": st["pending"] and {"changeId": st["pending"]["changeId"], "diff": st["pending"]["diff"],
                                          "config": st["pending"]["config"], "source": st["pending"].get("source")},
            "sessionHint": "<session>" if share else session_hint,
            "context": {k: v for k, v in (st.get("context") or {}).items() if not (share and k == "user")},
            "personal": None if share else personal,
            "parity": [{"config": c, "css": theme.compile(c)["css"]} for c in cases]}
    return ("/* Generated by `ade design studio`. Data only. */\nwindow.ADE_STUDIO = " +
            json.dumps(data, ensure_ascii=False, separators=(",", ":")) + ";\n")


def _e(x) -> str:
    return html.escape(str(x), quote=True)


REASONS = [("layout", "Composition"), ("nav", "Navigation"), ("card", "Containers"), ("theme", "Light/dark theme"),
           ("font", "Typeface"), ("heading", "Headings"), ("density", "Density"), ("backdrop", "Background")]


def _json_block(obj) -> str:
    return json.dumps(obj, ensure_ascii=False).replace("</", "<\\/")


def _why(ex: dict) -> str:
    """Server-rendered recommendation explanation (Phase 06)."""
    li = lambda xs: "".join(f"<li>{_e(x)}</li>" for x in xs)  # noqa: E731
    parts = [f"<p><b>Why:</b></p><ul>{li(ex['why'])}</ul>"]
    if ex.get("templateSignal"):
        parts.append(f"<p>Earlier feedback: {_e(ex['templateSignal'])}.</p>")
    if ex["mayNotFit"] or ex["usesDisliked"]:
        parts.append("<p><b>May not fit your preferences:</b></p><ul>" + li(
            [f"{m['param']}: template {m['template']}, you prefer {m['preferred']} ({m['source']}, {m['level']}, confidence {m['confidence']})" for m in ex["mayNotFit"]] +
            [f"{a['param']}: uses {a['value']}, which you marked as disliked ({a['source']}, confidence {a['confidence']})" for a in ex["usesDisliked"]]) + "</ul>")
    if ex["insufficientEvidence"]:
        parts.append("<p><b>Not enough evidence yet (not used):</b></p><ul>" + li(
            [f"{u['param']}={u['value']} — {u['reason']}" for u in ex["insufficientEvidence"]]) + "</ul>")
    if ex["conflicts"]:
        parts.append("<p><b>Overridden by brand rules / Design Locks:</b></p><ul>" + li(
            [f"{c['param']}: {c.get('preferred', c.get('disliked'))} → {c['enforced']} ({c['by']})" for c in ex["conflicts"]]) + "</ul>")
    if ex["limitations"]:
        parts.append(f"<p><b>Limits:</b></p><ul>{li(ex['limitations'])}</ul>")
    if ex.get("explorationNote"):
        parts.append(f"<p><b>Exploration:</b> {_e(ex['explorationNote'])}.</p>")
    return '<details class="why"><summary>Why recommended</summary>' + "".join(parts) + "</details>"


def _feedback_box(cid: str, name: str) -> str:
    boxes = "".join(f'<label><input type="checkbox" class="fb-r" value="{p}"> {lbl}</label>' for p, lbl in REASONS)
    return (f'<fieldset class="fb" data-template="{_e(cid)}"><legend>Your feedback on {_e(name)}</legend>'
            f'<div class="fb-reasons">Because of (optional): {boxes}</div>'
            f'<label class="fb-note-l">Note (optional, short) <input type="text" class="fb-note" maxlength="300"></label>'
            f'<div class="fb-actions"><button type="button" class="fb-fav">Favourite</button> '
            f'<button type="button" class="fb-no">Not for me</button></div></fieldset>')


def _preferences_section(personal: dict | None) -> list[str]:
    L = ['<section class="cand" id="prefs" aria-labelledby="prefs-h"><h2 id="prefs-h">Your design preferences</h2>']
    if not personal:
        L.append("<p>No personal profile is attached to this session: the ranking uses the brief and the organisation's "
                 "preferences only (cold start). Feedback you give here is collected in a draft; it changes nothing until you "
                 "add it with <code>python scripts/maplestruct.py design feedback add STORE draft.json</code>, and recommendations "
                 "use it only after <code>session recommend … --profile STORE</code>.</p></section>")
        return L
    if personal.get("missing"):
        return L + [f"<p>The attached profile was not found ({_e(personal['missing'])}).</p></section>"]
    L.append(f'<p class="small">Profile: {_e(personal["dataClass"])} data · automatic learning <b id="learning-state">{_e(personal["learning"])}</b> · '
             f'context: {_e(personal["context"].get("context") or "none")}. Explicit statements always take precedence over what was '
             f'learned; brand rules and Design Locks are never overridden. <button type="button" id="fb-learning" '
             f'data-state="{_e(personal["learning"])}">Turn learning {"off" if personal["learning"] == "on" else "on"}</button></p>')
    if personal["items"]:
        L.append('<div class="scroll"><table><thead><tr><th>Parameter</th><th>Value</th><th>Like / dislike</th><th>Kind</th>'
                 '<th>Status</th><th>Confidence</th><th>Evidence</th><th>Applies to</th><th></th></tr></thead><tbody>')
        for i in personal["items"]:
            sc = i["scope"]
            where = sc["level"] + "".join(f" {k}={v}" for k, v in sc.items() if k != "level")
            L.append(f'<tr><td>{_e(i["param"])}</td><td>{_e(i["value"])}</td><td>{_e(i["polarity"])}</td><td>{_e(i["kind"])}</td>'
                     f'<td>{_e(i["status"])}</td><td>{_e(i["confidence"])}</td><td>{_e(i["support"])} event(s)</td><td>{_e(where)}</td>'
                     f'<td><button type="button" class="fb-revoke" data-param="{_e(i["param"])}" data-kind="{_e(i["kind"])}" '
                     f'data-scope="{_e(json.dumps(sc, sort_keys=True))}" data-events="{_e(",".join(i["events"]))}">Revoke</button></td></tr>')
        L.append("</tbody></table></div>")
    else:
        L.append("<p>No preferences yet.</p>")
    eff = personal["effective"]
    if eff["notUsed"]:
        L.append("<p><b>Not used yet (insufficient evidence or overridden):</b> " + _e("; ".join(
            f"{u['param']}={u['value']} ({u['reason']})" for u in eff["notUsed"])) + "</p>")
    if eff["conflicts"]:
        L.append("<p><b>Conflicts:</b> " + _e("; ".join(f"{c['param']}: {c['resolution']} ({c['by']})" for c in eff["conflicts"])) + "</p>")
    if personal["suggestions"]:
        L.append("<p><b>Suggestions (not applied):</b> " + _e("; ".join(
            f"{s['param']}={s['value']} in projects {', '.join(s['projects'])} — {s['action']}" for s in personal["suggestions"])) + "</p>")
    L.append("</section>")
    return L


def _draft_panel() -> str:
    return ('<section class="cand" id="fb-panel" aria-labelledby="fb-h"><h2 id="fb-h">Feedback draft</h2>'
            '<p class="small">Nothing is saved by this page (it cannot write files). To keep this feedback, press '
            '<b>Copy for your agent</b> and paste it into your conversation with the agent: it shows you what would be saved and '
            'asks before saving (<code>maplestruct design feedback add default -</code>). Or download the draft. Only explicit, real '
            'feedback can update a real profile; single choices stay low-confidence until they repeat.</p>'
            '<fieldset class="fb-scope"><legend>Feedback applies to</legend>'
            '<label><input type="radio" name="fb-scope" value="project" checked> this project</label> '
            '<label><input type="radio" name="fb-scope" value="context"> sites of this kind</label> '
            '<label><input type="radio" name="fb-scope" value="user"> all my projects</label></fieldset>'
            '<p id="fb-status" role="status" aria-live="polite">0 items in the draft.</p>'
            '<textarea id="fb-draft" readonly aria-label="Feedback draft (JSON)"></textarea>'
            '<p><button type="button" id="fb-copy">Copy for your agent</button> <button type="button" id="fb-download">Download draft</button> '
            '<button type="button" id="fb-clear">Clear</button></p></section>')


PAGES = [("dashboard", "Overview"), ("orders", "List / table"), ("request", "Form"), ("schedule", "Calendar"),
         ("analytics", "Analytics"), ("components", "Components")]
DEVICES = [("desktop", "Desktop", 1440, 900), ("tablet", "Tablet", 768, 1024), ("phone", "Phone", 390, 844)]
SCENARIOS = [("procurement", "Procurement / finance"), ("lab", "Research lab"), ("company", "Small company"),
             ("project", "Project collaboration"), ("analytics", "Data analytics"), ("cms", "Content site (CMS)")]
CHIPS = [("Composition", "layout"), ("Navigation", "nav"), ("Containers", "card"), ("Table", "table_layout"),
         ("Key figures", "kpi_style"), ("Charts", "chart_style"), ("Form", "form_layout"), ("Calendar", "calendar_view"),
         ("Theme", "theme"), ("Type", "font")]


def _chips(p: dict) -> str:
    out = []
    for lbl, k in CHIPS:
        if k in p:
            v = p[k] if k != "nav" else f'{p["nav"]} · {p["nav_style"]}'
            out.append(f"<li><span>{_e(lbl)}</span>{_e(v)}</li>")
    return '<ul class="structure">' + "".join(out) + "</ul>"


def _fit_line(c: dict) -> str:
    f = c.get("features") or {}
    if c.get("score") is None:
        return _e(c.get("origin") or "added on request") + "."
    pct = lambda x: f"{round(100 * x)}%"  # noqa: E731
    return (f'Fits the brief: purpose {pct(f["purpose"])}, audience {pct(f["audience"])}, modules {pct(f["modules"])}; '
            f'preference fit {pct(f["prefs"])}{" · exploration pick" if c.get("exploration") else ""} (score {c["score"]}).')


def _details(c_params: dict, comp: dict, t: dict, refs: dict, extra: str) -> str:
    m, p = comp["model"], comp["params"]
    sw = ["bg", "surface", "fg", "fg-muted", "accent", "accent-subtle", "success", "warning", "danger", "info"]
    L = ['<details class="more-info"><summary>Design details, sources and licences</summary><div class="grid2"><div><h3>Colour</h3><ul class="swatches">' +
         "".join(f'<li><span class="sw" style="background:{_e(m["color"][k])}"></span><code>{_e(k)}</code> {_e(m["color"][k])}</li>' for k in sw) +
         "".join(f'<li><span class="sw" style="background:{_e(h)}"></span><code>chart-{i + 1}</code> {_e(h)}</li>' for i, h in enumerate(m["chart"])) +
         "</ul>" + f'<p class="small">Contrast: {len(comp["contrast"])} WCAG checks, all pass (lowest text pair '
         f'{min(r["ratio"] for r in comp["contrast"] if r["min"] >= 4.5)}).</p></div>',
         '<div><h3>Type, space, density</h3><ul class="facts">'
         f'<li>Typeface: {_e(p["font"])}{"" if p["heading_font"] == "same" else " · headings " + _e(p["heading_font"])} '
         f'<span class="sample" style="font-family:{_e(m["extra"]["font-heading"])}">Aa 27,480</span></li>'
         f'<li>Base size {p["font_size"]}px · spacing {p["spacing"]} · radius {p["radius"]} · shadow {p["shadow"]}</li>'
         f'<li>Density {p["density"]}: rows and controls {m["size"]["row"]}px</li>'
         f'<li>Tables {p["table"]} ({p["table_layout"]}) · charts {p["chart"]} ({p["chart_style"]}) · icons {p["icon"]} · motion {p["motion"]}</li></ul>']
    if t:
        L.append(f'<p class="small"><b>Layout.</b> {_e(t["layout"])}<br><b>Components.</b> {_e(t["components"])}</p>')
    L.append("</div></div>")
    if t:
        L.append('<div class="grid2"><div><h3>Strengths</h3><ul>' + "".join(f"<li>{_e(x)}</li>" for x in t["strengths"]) +
                 '</ul></div><div><h3>Limitations</h3><ul>' + "".join(f"<li>{_e(x)}</li>" for x in t["limitations"]) + "</ul></div></div>")
        L.append('<h3>Sources (reference only) and licences</h3><ul class="refs">')
        for r in t.get("references", []):
            card = refs.get(r["refId"], {})
            L.append(f'<li><b>{_e(r["refId"])}</b> — {_e(card.get("title", "?"))} (<span class="url">{_e(card.get("url", ""))}</span>) · '
                     f'borrowed: {_e(r["borrowed"])} · licence: {_e(card.get("license", "unknown"))}</li>')
        L.append(f'<li>Template definition: {_e(t["license"])}</li></ul>')
    else:
        L.append('<p class="small">Generated by ADE to widen the choice (maximally different parameters); no external reference.</p>')
    if extra:
        L.append(f'<p class="small">{extra}</p>')
    L.append("</details>")
    return "".join(L)


def gallery(st: dict, templates_by_id: dict, cards: list[dict], shots_rel: str, site_rel: str, studio_rel: str,
            personal: dict | None = None, project_name: str = "this project", session_hint: str = "<session>",
            share: bool = False, shot_exists=None, library: list[dict] | None = None) -> str:
    """Design Gallery (Phase 08 redesign). Every candidate is shown as a LIVE preview: the real site rendered by the
    viewer's browser with the candidate's stylesheet and the same synthetic content, so nothing depends on screenshots
    and nothing is faked when no screenshot exists. Device, page, content scenario and language switch all previews
    together; candidates can be filtered, opened full screen and compared side by side. A page built with a personal
    profile is marked (meta ade-personal + banner) and must not be shared; `share=True` never includes profile data or
    the local profile id (Phase 07, D-074). `library`: templates not among the candidates ("more directions")."""
    refs = {c["refId"]: c for c in cards}
    has = shot_exists or (lambda name: False)
    if share:
        personal = None
    expl = (personal or {}).get("explanations") or {}
    is_personal = bool(personal) and "missing" not in personal
    site = _e(site_rel)
    head = S.head_config(st) if st["head"] else None
    hv = next((v for v in st["versions"] if v["versionId"] == st["head"]), None)
    confirmed = bool(hv and hv.get("userConfirmed", True))
    head_label = "approved now" if confirmed else "current baseline · not confirmed by you"
    L = ["<!DOCTYPE html>", '<html lang="en">', "<head>", '<meta charset="utf-8">',
         *(['<meta name="ade-personal" content="profile">'] if is_personal else []),
         '<meta name="viewport" content="width=device-width, initial-scale=1">',
         '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; img-src \'self\'; script-src \'self\'; '
         'style-src \'self\' \'unsafe-inline\'; frame-src \'self\'; base-uri \'none\'; form-action \'none\'">',
         *([f'<script src="{site}/site-config.js" defer></script>'] if site_rel else []),
         '<script src="gallery.js" defer></script>',
         f"<title>MapleStruct Design Gallery · {_e(project_name)}</title>", '<link rel="stylesheet" href="gallery.css">', "</head>", "<body>",
         '<a class="skip" href="#cands">Skip to the designs</a>',
         *(['<p class="personal-note" role="note">This page includes your personal design preferences. Keep it for '
            'yourself; to share the candidates use <code>maplestruct design session share</code>, which leaves them out.</p>']
           if is_personal else []),
         '<header class="g-head"><div class="g-title"><h1>Design Gallery</h1>'
         f'<p>Design directions for <b>{_e(project_name)}</b>. Every preview is the <b>same site with the same synthetic content</b>, '
         'rendered live by your browser — only the design differs. Nothing here changes your project: a design is used only '
         'after you choose it and confirm it in the design session.</p></div>',
         '<dl class="g-status">'
         f'<div><dt>Current design</dt><dd>{_e(st["head"] or "none")}{" · " + _e(head["template"]) if head else ""}'
         f'{"" if confirmed or not head else " (not confirmed by you)"}</dd></div>'
         f'<div><dt>Pending change</dt><dd>{_e(st["pending"]["changeId"] if st["pending"] else "none")}</dd></div>'
         '<div><dt>Your pick on this page</dt><dd id="pick-name">none yet</dd></div></dl></header>']
    # toolbar: one state for every preview
    L.append('<div class="toolbar" role="toolbar" aria-label="Preview settings">'
             '<label>Page <select id="g-page">' + "".join(f'<option value="{k}">{_e(v)}</option>' for k, v in PAGES) + '</select></label>'
             '<span class="seg" role="group" aria-label="Device">' +
             "".join(f'<button type="button" class="dev" data-device="{k}" aria-pressed="{"true" if k == "desktop" else "false"}">{v}</button>'
                     for k, v, _, _ in DEVICES) + '</span>'
             '<label>Content <select id="g-scenario">' + "".join(f'<option value="{k}">{_e(v)}</option>' for k, v in SCENARIOS) + '</select></label>'
             '<label>Language <select id="g-lang"><option value="en">English</option><option value="zh">中文</option></select></label>'
             '<span class="tb-sep" aria-hidden="true"></span>'
             '<label>Theme <select id="f-theme"><option value="">all</option><option value="light">light</option><option value="dark">dark</option></select></label>'
             '<label>Composition <select id="f-layout"><option value="">all</option>' +
             "".join(f'<option value="{_e(v)}">{_e(v)}</option>' for v in P.REGISTRY["layout"][0]) + '</select></label>'
             '<label>Navigation <select id="f-nav"><option value="">all</option>' +
             "".join(f'<option value="{_e(v)}">{_e(v)}</option>' for v in P.REGISTRY["nav"][0]) + '</select></label>'
             '<span id="f-count" role="status" aria-live="polite"></span></div>')
    L.append('<main>')
    L.append('<div id="pick-box" class="pick-box" hidden role="status" aria-live="polite"><p id="pick-text"></p>'
             '<p><button type="button" id="pick-copy">Copy for your agent</button> <button type="button" id="pick-clear">Clear pick</button></p></div>')
    L.append('<section id="compare" class="compare" hidden aria-labelledby="cmp-h"><div class="cmp-head"><h2 id="cmp-h">Side-by-side comparison</h2>'
             '<p class="small">Same page, device, content and language for each design. Choose up to three designs with “Compare”.</p>'
             '<button type="button" id="cmp-close">Close comparison</button></div><div id="cmp-cols" class="cmp-cols"></div></section>')
    L.append(f'<h2 class="sec-h" id="cands-h">Recommended directions ({len(st["candidates"])})</h2>'
             '<p class="small sec-p">Chosen for your brief and for being visibly different from each other (structure first, colour last). '
             'Use the filters to narrow them down, or open “More directions” below.</p>')
    L.append('<section id="cands" class="cards" aria-labelledby="cands-h">')
    for i, c in enumerate(st["candidates"]):
        t = templates_by_id.get(c["templateId"], {})
        comp = theme.compile(candidate_config(c))
        p, cid = comp["params"], c["candidateId"]
        name = t.get("name", c.get("name", cid))
        earlier = st["candidates"][:i]
        near = min(earlier, key=lambda e: P.distance(e["params"], c["params"])) if earlier else None
        diff_txt = ("" if not near else f'Nearest earlier candidate: {_e(near["candidateId"])} (visual distance '
                    f'{P.distance(near["params"], c["params"])}); structural differences: '
                    f'{_e(", ".join(P.structural_differences(near["params"], c["params"])) or "none")}.')
        is_head = bool(head) and head.get("template", "").split("+")[0] == cid
        L.append(_card(kind="candidate", key=cid, name=name, rank=c.get("rank") or "+", p=p, site=site,
                       summary=t.get("summary") or c.get("summary", ""), fit=_fit_line(c), is_head=is_head,
                       studio=f'{_e(studio_rel)}/index.html?candidate={_e(cid)}' if studio_rel else "",
                       details=_details(c["params"], comp, t, refs, diff_txt),
                       why=_why(expl[cid]) if cid in expl else "", feedback=_feedback_box(cid, name), head_label=head_label,
                       cmd=f"maplestruct design session select {session_hint} {cid}"))
    L.append("</section>")
    lib = [lt for lt in (library or []) if lt["templateId"] not in {c["templateId"] for c in st["candidates"]}]
    if lib:
        L.append(f'<section id="more" class="more" aria-labelledby="more-h"><h2 class="sec-h" id="more-h">More directions in the library ({len(lib)})</h2>'
                 '<p class="small sec-p">Not recommended for this brief, or too close to a recommended one — shown so you can judge for yourself. '
                 'To work with one, add it as a candidate (your agent runs <code>session add</code>).</p>'
                 '<button type="button" id="more-show" aria-expanded="false" aria-controls="more-cards">Show more directions</button>'
                 '<div id="more-cards" class="cards" hidden>')
        reasons = {n["templateId"]: n["reason"] for n in st.get("notRecommended", [])}
        for lt in lib:
            tid = lt["templateId"]
            try:
                comp = theme.compile({"template": tid, "global": library_params(st, lt), "pages": {}, "components": {}})
            except ValueError:
                continue
            L.append(_card(kind="library", key=tid, name=lt["name"], rank="", p=comp["params"], site=site, summary=lt["summary"],
                           fit=_e(reasons.get(tid, "in the library")) + ".", is_head=False, studio="",
                           details=_details(lt["params"], comp, lt, refs, ""), why="", feedback="",
                           cmd=f"maplestruct design session add {session_hint} {tid}"))
        L.append("</div></section>")
    # parameter comparison
    L.append('<section class="cand" aria-labelledby="params-h"><h2 id="params-h">Compare parameters</h2><div class="scroll"><table><thead><tr><th scope="col">Parameter</th>' +
             "".join(f'<th scope="col">{_e(c["candidateId"])}</th>' for c in st["candidates"]) + "</tr></thead><tbody>")
    for k, spec in P.REGISTRY.items():
        vals = [P.normalize(c["params"])[k] for c in st["candidates"]]
        diff = len({str(v) for v in vals}) > 1
        cls = ' class="differs"' if diff else ""
        L.append(f'<tr{cls}><th scope="row">{_e(spec[3])} <span class="layer">{_e(P.SPEC[k].get("layer", ""))}</span></th>' +
                 "".join(f"<td>{_e(v)}</td>" for v in vals) + "</tr>")
    L.append("</tbody></table></div>")
    L.append('<p class="small">Rows that differ between candidates are marked. Mix designs by layer: tell your agent e.g. “Meridian, but with '
             'Command\'s colours and Ledger\'s table” (<code>session select … meridian --take command:colors --take ledger:group:table</code>). '
             'Then fine-tune in the Studio.</p></section>')
    L += _preferences_section(personal)
    L.append(_draft_panel())
    # full-screen viewer
    L.append('<dialog id="viewer" aria-labelledby="v-name"><div class="v-bar"><button type="button" id="v-prev" aria-label="Previous design">‹</button>'
             '<h2 id="v-name"></h2><button type="button" id="v-next" aria-label="Next design">›</button>'
             '<label>Page <select id="v-page">' + "".join(f'<option value="{k}">{_e(v)}</option>' for k, v in PAGES) + '</select></label>'
             '<span class="seg" role="group" aria-label="Device">' +
             "".join(f'<button type="button" class="vdev" data-device="{k}" aria-pressed="false">{v}</button>' for k, v, _, _ in DEVICES) +
             '</span><button type="button" id="v-pick">Choose this design</button><button type="button" id="v-close">Close</button></div>'
             '<div class="v-stage" id="v-stage"></div><p class="v-note">Live preview — interactive. Synthetic content; nothing you do here is saved.</p></dialog>')
    ctx = dict(st["context"], context=((personal or {}).get("context") or {}).get("context"))
    if share:
        ctx.pop("user", None)
    data = {"context": ctx, "candidates": [c["candidateId"] for c in st["candidates"]], "site": site_rel,
            "devices": {k: [w, h] for k, _, w, h in DEVICES}, "shots": sorted(n for n in (f"{c['candidateId']}-dashboard-1440x900.png" for c in st["candidates"]) if has(n))}
    L.append(f'<script type="application/json" id="ade-gallery-data">{_json_block(data)}</script>')
    L += ["</main>", "</body>", "</html>", ""]
    return "\n".join(L)


def _card(kind, key, name, rank, p, site, summary, fit, is_head, studio, details, why, feedback, cmd, head_label="approved now") -> str:
    q = "candidate" if kind == "candidate" else "library"
    src = f"{site}/index.html?{q}={_e(key)}#/dashboard"
    title = f"{rank}. {name}" if rank != "" else name
    frame = (f'<div class="stage"><div class="frame" inert><iframe title="Preview of {_e(name)}" '
             f'{"src" if kind == "candidate" else "data-src"}="{src}" width="1440" height="900" tabindex="-1"></iframe></div>'
             f'<button type="button" class="open" aria-label="Open {_e(name)} full screen"></button></div>') if site else \
            '<p class="noshot">No preview site is configured for this session.</p>'
    acts = [f'<button type="button" class="open-btn">Full screen</button>',
            f'<label class="cmp-l"><input type="checkbox" class="cmp"> Compare</label>',
            f'<button type="button" class="pick" aria-pressed="false">{"Choose this design" if kind == "candidate" else "Add to candidates"}</button>']
    if studio:
        acts.append(f'<a href="{studio}">Customize in Studio</a>')
    return (f'<article class="card{" is-head" if is_head else ""}" id="{q}-{_e(key)}" data-kind="{kind}" data-key="{_e(key)}" data-name="{_e(name)}" '
            f'data-theme="{_e(p["theme"])}" data-layout="{_e(p["layout"])}" data-nav="{_e(p["nav"])}" data-cmd="{_e(cmd)}">'
            f'{frame}<div class="meta"><div class="card-title"><h3>{_e(title)}</h3>'
            f'{"<span class=" + chr(34) + "tag head" + chr(34) + ">" + _e(head_label) + "</span>" if is_head else ""}</div>'
            f'<p class="summary">{_e(summary)}</p>{_chips(p)}<p class="fit">{fit}</p>'
            f'<div class="actions">{"".join(acts)}</div>{why}{details}{feedback}</div></article>')


GALLERY_CSS = """/* MapleStruct Design Gallery (tool page, not part of the product design). Phase 08 redesign. */
*{box-sizing:border-box}html{scroll-padding-top:120px}
body{margin:0;font:14px/1.5 "Segoe UI",system-ui,-apple-system,sans-serif;background:#eef0f3;color:#111827}
.skip{position:absolute;left:-9999px}.skip:focus{left:12px;top:8px;z-index:50;background:#fff;padding:6px 10px;border:2px solid #1d4ed8}
.personal-note{margin:0;padding:8px 32px;background:#fff4e5;border-bottom:1px solid #f0c36d;color:#5c3c00;font-size:13px}
.g-head{display:flex;gap:24px;justify-content:space-between;align-items:flex-end;flex-wrap:wrap;padding:20px 32px 16px;background:#fff;border-bottom:1px solid #e5e7eb}
.g-title{max-width:820px}.g-head h1{margin:0 0 4px;font-size:22px;letter-spacing:-.01em}.g-head p{margin:0;color:#374151}
.g-status{display:flex;gap:20px;margin:0;font-size:12.5px}.g-status dt{color:#4b5563}.g-status dd{margin:0;font-weight:600}
.toolbar{position:sticky;top:0;z-index:20;display:flex;flex-wrap:wrap;gap:8px 16px;align-items:center;padding:10px 32px;background:#ffffffee;border-bottom:1px solid #e5e7eb;backdrop-filter:blur(6px);font-size:13px}
.toolbar label{display:inline-flex;gap:6px;align-items:center;color:#374151}
select,button{font:inherit;font-size:13px}select{padding:4px 6px;border:1px solid #9ca3af;border-radius:6px;background:#fff;min-height:30px}
button{padding:4px 12px;border:1px solid #6b7280;border-radius:6px;background:#fff;color:#111827;cursor:pointer;min-height:30px}
button:hover{background:#f3f4f6}button:focus-visible,select:focus-visible,a:focus-visible,input:focus-visible{outline:2px solid #1d4ed8;outline-offset:2px}
.seg{display:inline-flex}.seg button{border-radius:0;margin-left:-1px}.seg button:first-child{border-radius:6px 0 0 6px;margin-left:0}.seg button:last-child{border-radius:0 6px 6px 0}
button[aria-pressed="true"]{background:#1e3a8a;border-color:#1e3a8a;color:#fff}
.tb-sep{width:1px;height:22px;background:#d1d5db}#f-count{color:#4b5563}
main{padding:20px 32px 48px;display:flex;flex-direction:column;gap:20px;max-width:1680px}
.sec-h{margin:8px 0 0;font-size:18px}.sec-p{margin:0}
.cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(440px,1fr));gap:20px}
.card{display:flex;flex-direction:column;background:#fff;border:1px solid #e5e7eb;border-radius:10px;overflow:hidden}
.card.is-head{border-color:#1e3a8a;box-shadow:0 0 0 1px #1e3a8a}.card.picked{border-color:#047857;box-shadow:0 0 0 2px #047857}
.card[hidden]{display:none}
.stage{position:relative;display:flex;justify-content:center;background:#d9dde3;border-bottom:1px solid #e5e7eb;overflow:hidden}
.frame{position:relative;flex:none;overflow:hidden;background:#fff;box-shadow:0 1px 3px #0003}
.frame iframe{position:absolute;left:0;top:0;border:0;transform-origin:0 0;background:#fff}
.stage .open{position:absolute;inset:0;width:100%;height:100%;border:0;border-radius:0;background:transparent;cursor:zoom-in}
.stage .open:hover{background:#1e3a8a14}.stage .open:focus-visible{outline:3px solid #1d4ed8;outline-offset:-3px}
.meta{padding:14px 18px 16px;display:flex;flex-direction:column;gap:8px}
.card-title{display:flex;gap:10px;align-items:baseline;flex-wrap:wrap}.card h3{margin:0;font-size:17px}
.tag{font-size:11.5px;color:#374151;background:#f3f4f6;border-radius:999px;padding:1px 9px}.tag.head{background:#1e3a8a;color:#fff}
.summary{margin:0;color:#374151}.fit{margin:0;font-size:12.5px;color:#4b5563}
.structure{list-style:none;padding:0;margin:0;display:flex;flex-wrap:wrap;gap:4px}
.structure li{font-size:12px;border:1px solid #d1d5db;border-radius:4px;padding:1px 7px;background:#f9fafb}.structure span{color:#4b5563;margin-right:5px}
.actions{display:flex;flex-wrap:wrap;gap:8px;align-items:center}.actions a{color:#1d4ed8;font-weight:600}
.cmp-l{display:inline-flex;gap:5px;align-items:center;font-size:13px}
.pick[aria-pressed="true"]{background:#047857;border-color:#047857}
.pick-box{position:sticky;top:58px;z-index:15;background:#ecfdf5;border:1px solid #047857;border-radius:8px;padding:8px 14px}.pick-box p{margin:4px 0}
.compare{background:#fff;border:1px solid #e5e7eb;border-radius:10px;padding:14px 18px}
.cmp-head{display:flex;gap:16px;align-items:center;flex-wrap:wrap}.cmp-head h2{margin:0;font-size:17px}.cmp-head p{margin:0;flex:1}
.cmp-cols{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:14px;margin-top:12px}
.cmp-col h3{margin:0 0 6px;font-size:14px}.cmp-col .stage{border:1px solid #e5e7eb;border-radius:6px}
.more>button{align-self:flex-start;margin:6px 0 10px}.more{display:flex;flex-direction:column;gap:6px}
.cand{background:#fff;border:1px solid #e5e7eb;border-radius:10px;padding:16px 20px}.cand h2{margin:0 0 8px;font-size:17px}
h3{font-size:14px;margin:12px 0 6px}
.more-info summary,.why summary{cursor:pointer;font-weight:600;color:#1d4ed8;font-size:13px}
.grid2{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:8px 28px}
.swatches{list-style:none;padding:0;margin:0;display:grid;grid-template-columns:repeat(auto-fill,minmax(190px,1fr));gap:3px 12px;font-size:12px}
.sw{display:inline-block;width:16px;height:16px;border-radius:3px;border:1px solid #9ca3af;vertical-align:-3px;margin-right:6px}
.facts{padding-left:18px;margin:0;font-size:12.5px}.sample{margin-left:8px;font-size:16px;font-weight:600}
.small{font-size:12.5px;color:#374151}.refs{font-size:12.5px;padding-left:18px}.url{color:#4b5563;word-break:break-all}
code{font-size:12px;background:#f3f4f6;padding:1px 4px;border-radius:3px}
.scroll{overflow-x:auto}table{border-collapse:collapse;font-size:12.5px}th,td{border-bottom:1px solid #e5e7eb;padding:5px 10px;text-align:left;white-space:nowrap}
thead th{background:#f9fafb}tr.differs th,tr.differs td{background:#fffbeb}.layer{font-weight:400;color:#6b7280;font-size:11px}
.noshot{display:flex;align-items:center;justify-content:center;min-height:150px;margin:0;padding:12px;border-bottom:1px dashed #9aa4b2;background:#f6f7f9;color:#334155;font-size:13px;text-align:center}
.why{margin:0;font-size:12.5px}.why ul{margin:4px 0 8px;padding-left:18px}
.fb{border:1px solid #d1d5db;border-radius:6px;margin:4px 0 0;padding:8px 12px;font-size:12.5px}.fb legend{font-weight:600;padding:0 4px}
.fb-reasons label{margin-right:10px;white-space:nowrap}.fb-note-l{display:block;margin:6px 0}.fb-note{width:min(420px,100%)}
.fb button[aria-pressed="true"]{background:#1d4ed8;color:#fff;border-color:#1d4ed8}
#fb-draft{width:100%;min-height:120px;font:12px/1.4 Consolas,monospace}.fb-scope{border:0;padding:0;margin:8px 0}
dialog#viewer{width:96vw;height:94vh;max-width:none;max-height:none;padding:0;border:0;border-radius:10px;display:none;flex-direction:column;background:#d9dde3}
dialog#viewer[open]{display:flex}dialog::backdrop{background:#0b1220cc}
.v-bar{display:flex;gap:10px;align-items:center;flex-wrap:wrap;padding:8px 14px;background:#fff;border-bottom:1px solid #d1d5db;font-size:13px}
.v-bar h2{margin:0;font-size:16px;min-width:180px}#v-close{margin-left:auto}#v-pick{background:#047857;border-color:#047857;color:#fff}
.v-stage{flex:1;display:flex;justify-content:center;align-items:flex-start;padding:12px;overflow:hidden}
.v-note{margin:0;padding:4px 14px 8px;font-size:12px;color:#1f2937;background:#d9dde3}
@media (max-width:700px){main,.g-head,.toolbar{padding-left:14px;padding-right:14px}.cards{grid-template-columns:1fr}}
@media (prefers-reduced-motion:reduce){*{scroll-behavior:auto}}
"""


GALLERY_JS = r"""/* MapleStruct Design Gallery (Phase 08). Live previews, viewer, comparison, filters; feedback draft (Phase 06).
   This page never saves anything: choices and feedback are copied to the agent, which confirms before writing. */
(function () {
  "use strict";
  var D = JSON.parse(document.getElementById("ade-gallery-data").textContent);
  var $ = function (s, r) { return (r || document).querySelector(s); }, $$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };

  // ---------- preview state shared by every frame ----------
  var cfg = window.ADE_SITE || {};
  var S = {page: "dashboard", device: "desktop", scenario: cfg.scenario || "procurement", lang: cfg.lang || "en"};
  var m = /[?&]page=([a-z]+)/.exec(location.search); if (m) S.page = m[1];
  if ($("#g-scenario")) { $("#g-scenario").value = S.scenario; $("#g-lang").value = S.lang; $("#g-page").value = S.page; }
  function url(card, page) {
    var kind = card.getAttribute("data-kind") === "library" ? "library" : "candidate";
    return D.site + "/index.html?" + kind + "=" + encodeURIComponent(card.getAttribute("data-key")) +
      "&scenario=" + S.scenario + "&lang=" + S.lang + "#/" + (page || S.page);
  }
  function fit(frame, maxH) {
    var ifr = frame.querySelector("iframe"), d = D.devices[S.device], stage = frame.parentNode;
    var cw = stage.clientWidth - (S.device === "desktop" ? 0 : 24);
    var s = Math.min(cw / d[0], (maxH || cw * d[1] / d[0]) / d[1]);
    if (!(s > 0)) return;
    ifr.width = d[0]; ifr.height = d[1];
    ifr.style.width = d[0] + "px"; ifr.style.height = d[1] + "px"; ifr.style.transform = "scale(" + s + ")";
    frame.style.width = Math.floor(d[0] * s) + "px"; frame.style.height = Math.floor(d[1] * s) + "px";
    stage.style.padding = S.device === "desktop" ? "0" : "12px 0";
  }
  function thumbMax(frame) { var w = frame.parentNode.clientWidth; return S.device === "desktop" ? w * 900 / 1440 : Math.min(460, w); }
  function load(card) {
    var ifr = card.querySelector(".frame iframe");
    if (!ifr) return;
    var want = url(card);
    if (ifr.getAttribute("src") !== want && (ifr.getAttribute("src") || !ifr.hasAttribute("data-src") || !card.closest("[hidden]"))) ifr.setAttribute("src", want);
    fit(ifr.parentNode, thumbMax(ifr.parentNode));
  }
  // re-fit whenever a stage really changes size (fonts, scrollbar, grid reflow) — a stale scale would crop the preview
  var RO = window.ResizeObserver && new ResizeObserver(function (es) {
    es.forEach(function (e) { var f = e.target.querySelector(".frame"); if (!f || e.target.closest("[hidden]")) return;
      fit(f, e.target.closest(".cmp-col") ? 560 : thumbMax(f)); });
  });
  function watch() { if (RO) $$(".stage").forEach(function (s) { if (!s.hasAttribute("data-ro")) { s.setAttribute("data-ro", "1"); RO.observe(s); } }); }
  function all() { watch(); $$(".card").forEach(load); $$(".cmp-col").forEach(function (c) { var f = c.querySelector(".frame"); f.querySelector("iframe").setAttribute("src", url(cardOf(c.getAttribute("data-for")))); fit(f, 560); }); if (V.open) showV(); }
  function cardOf(id) { return document.getElementById(id); }

  // ---------- toolbar ----------
  function on(id, ev, fn) { var el = document.getElementById(id); if (el) el.addEventListener(ev, fn); }
  on("g-page", "change", function (e) { S.page = e.target.value; all(); });
  on("g-scenario", "change", function (e) { S.scenario = e.target.value; all(); });
  on("g-lang", "change", function (e) { S.lang = e.target.value; all(); });
  function setDevice(dev) {
    S.device = dev;
    $$(".dev, .vdev").forEach(function (b) { b.setAttribute("aria-pressed", String(b.getAttribute("data-device") === dev)); });
    all();
  }
  $$(".dev").forEach(function (b) { b.addEventListener("click", function () { setDevice(b.getAttribute("data-device")); }); });

  // ---------- filters ----------
  function filter() {
    var th = $("#f-theme").value, ly = $("#f-layout").value, nv = $("#f-nav").value, shown = 0, total = 0;
    $$(".card").forEach(function (c) {
      var okc = (!th || c.getAttribute("data-theme") === th) && (!ly || c.getAttribute("data-layout") === ly) && (!nv || c.getAttribute("data-nav") === nv);
      c.hidden = !okc;
      if (!c.closest("#more-cards[hidden]")) { total++; if (okc) shown++; }
    });
    $("#f-count").textContent = (th || ly || nv) ? shown + " of " + total + " designs match" : total + " designs";
  }
  ["f-theme", "f-layout", "f-nav"].forEach(function (id) { on(id, "change", filter); });
  on("more-show", "click", function (e) {
    var box = $("#more-cards"), open = box.hidden;
    box.hidden = !open; e.currentTarget.setAttribute("aria-expanded", String(open));
    e.currentTarget.textContent = open ? "Hide more directions" : "Show more directions";
    if (open) $$(".card", box).forEach(load);
    filter();
  });

  // ---------- pick (choice is copied to the agent; nothing is saved here) ----------
  var pick = null;
  function setPick(card) {
    pick = card;
    $$(".card").forEach(function (c) { c.classList.toggle("picked", c === card); var b = c.querySelector(".pick"); if (b) b.setAttribute("aria-pressed", String(c === card)); });
    $("#pick-name").textContent = card ? card.getAttribute("data-name") : "none yet";
    $("#pick-box").hidden = !card;
    if (card) $("#pick-text").textContent = (card.getAttribute("data-kind") === "library" ?
      "You want to try “" + card.getAttribute("data-name") + "”. Ask your agent to add it as a candidate: " :
      "You picked “" + card.getAttribute("data-name") + "”. Ask your agent to select it (you confirm before it is approved): ") + card.getAttribute("data-cmd");
  }
  $$(".card .pick").forEach(function (b) { b.addEventListener("click", function () { var c = b.closest(".card"); setPick(pick === c ? null : c); }); });
  on("pick-clear", "click", function () { setPick(null); });
  on("pick-copy", "click", function () { copy($("#pick-text").textContent, $("#pick-text")); });
  function copy(text, statusEl) {
    var done = function () { statusEl.setAttribute("data-copied", "1"); };
    if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(text).then(done, function () {});
  }

  // ---------- comparison ----------
  function compare() {
    var sel = $$(".card .cmp").filter(function (x) { return x.checked; }).map(function (x) { return x.closest(".card"); });
    var box = $("#cmp-cols");
    while (box.firstChild) box.removeChild(box.firstChild);
    sel.forEach(function (c) {
      var col = document.createElement("div"); col.className = "cmp-col"; col.setAttribute("data-for", c.id);
      var hd = document.createElement("h3"); hd.textContent = c.getAttribute("data-name");
      var st = document.createElement("div"); st.className = "stage";
      var fr = document.createElement("div"); fr.className = "frame";
      var ifr = document.createElement("iframe"); ifr.title = "Comparison: " + c.getAttribute("data-name"); ifr.setAttribute("src", url(c));
      fr.appendChild(ifr); st.appendChild(fr); col.appendChild(hd); col.appendChild(st); box.appendChild(col);
    });
    $("#compare").hidden = sel.length < 2;
    $$(".cmp-col .frame").forEach(function (f) { fit(f, 560); });
    $$(".card .cmp").forEach(function (x) { x.disabled = !x.checked && sel.length >= 3; });
    return sel.length;
  }
  $$(".card .cmp").forEach(function (x) { x.addEventListener("change", function () { if (compare() >= 2) $("#compare").scrollIntoView({block: "start"}); }); });
  on("cmp-close", "click", function () { $$(".card .cmp").forEach(function (x) { x.checked = false; }); compare(); });

  // ---------- full-screen viewer ----------
  var V = {open: false, card: null}, dlg = $("#viewer");
  function visibleCards() { return $$(".card").filter(function (c) { return !c.hidden && !c.closest("[hidden]"); }); }
  function showV() {
    var c = V.card, stage = $("#v-stage");
    $("#v-name").textContent = c.getAttribute("data-name");
    $("#v-page").value = S.page;
    $$(".vdev").forEach(function (b) { b.setAttribute("aria-pressed", String(b.getAttribute("data-device") === S.device)); });
    $("#v-pick").textContent = c.getAttribute("data-kind") === "library" ? "Add to candidates" : "Choose this design";
    var fr = stage.querySelector(".frame");
    if (!fr) { fr = document.createElement("div"); fr.className = "frame"; fr.appendChild(document.createElement("iframe")); stage.appendChild(fr); }
    var ifr = fr.querySelector("iframe"); ifr.title = "Live preview: " + c.getAttribute("data-name");
    if (ifr.getAttribute("src") !== url(c)) ifr.setAttribute("src", url(c));
    fit(fr, stage.clientHeight - 24);
  }
  function openV(card) { V.card = card; V.open = true; if (dlg.showModal) dlg.showModal(); else dlg.setAttribute("open", ""); showV(); }
  function step(n) { var cs = visibleCards(), i = cs.indexOf(V.card); V.card = cs[(i + n + cs.length) % cs.length]; showV(); }
  $$(".card .open, .card .open-btn").forEach(function (b) { b.addEventListener("click", function () { openV(b.closest(".card")); }); });
  on("v-close", "click", function () { dlg.close(); });
  if (dlg) dlg.addEventListener("close", function () { V.open = false; var b = V.card && V.card.querySelector(".open-btn"); if (b) b.focus(); });
  on("v-prev", "click", function () { step(-1); });
  on("v-next", "click", function () { step(1); });
  on("v-page", "change", function (e) { S.page = e.target.value; $("#g-page").value = S.page; all(); });
  $$(".vdev").forEach(function (b) { b.addEventListener("click", function () { setDevice(b.getAttribute("data-device")); }); });
  on("v-pick", "click", function () { setPick(V.card); dlg.close(); });
  var rz; window.addEventListener("resize", function () { clearTimeout(rz); rz = setTimeout(all, 120); });

  // ---------- feedback draft (Phase 06; unchanged behaviour) ----------
  var draft = {schema: "ade.feedback-draft/1", createdAt: new Date().toISOString().slice(0, 19), page: "gallery", events: []};
  var out = document.getElementById("fb-draft"), status = document.getElementById("fb-status");
  function scope() {
    var r = document.querySelector('input[name="fb-scope"]:checked');
    var v = r ? r.value : "project";
    return v === "context" && !D.context.context ? "project" : v;
  }
  function subject() {
    var s = {user: D.context.user, org: D.context.org, project: D.context.project};
    if (D.context.context) s.context = D.context.context;
    return s;
  }
  function show() {
    out.value = JSON.stringify(draft, null, 1);
    status.textContent = draft.events.length + " item(s) in the draft" + (draft.settings ? " + a settings change" : "") + ".";
  }
  function add(ev) {
    draft.events.push(Object.assign({subject: subject(), source: "user", explicit: true, persistence: "long-term"}, ev));
    show();
  }
  $$(".fb").forEach(function (box) {
    var tid = box.getAttribute("data-template");
    function reasons() { return $$(".fb-r", box).filter(function (c) { return c.checked; }).map(function (c) { return c.value; }); }
    function send(type, btn) {
      var ev = {type: type, appliesTo: scope(), target: {templateId: tid, compared: D.candidates.slice()}};
      var r = reasons(), note = box.querySelector(".fb-note").value.trim();
      if (r.length) ev.reasonParams = r;
      if (note) ev.reason = note.slice(0, 300);
      add(ev);
      btn.setAttribute("aria-pressed", "true");
    }
    box.querySelector(".fb-fav").addEventListener("click", function (e) { send("template-favorited", e.currentTarget); });
    box.querySelector(".fb-no").addEventListener("click", function (e) { send("template-rejected", e.currentTarget); });
  });
  $$(".fb-revoke").forEach(function (b) {
    b.addEventListener("click", function () {
      var sc = JSON.parse(b.getAttribute("data-scope")), events = b.getAttribute("data-events").split(",").filter(Boolean);
      var ev = {type: "preference-revoked", appliesTo: sc.level === "org" ? "user" : sc.level};
      if (b.getAttribute("data-kind") === "explicit" && events.length === 1) ev.refs = {revokes: events[0]};
      else ev.refs = {item: {param: b.getAttribute("data-param"), scope: sc}};
      add(ev);
      b.disabled = true; b.textContent = "Revoked (in draft)";
    });
  });
  var lt = document.getElementById("fb-learning");
  if (lt) lt.addEventListener("click", function () {
    var next = lt.getAttribute("data-state") === "on" ? "off" : "on";
    draft.settings = {learning: next}; lt.setAttribute("data-state", next);
    lt.textContent = "Learning will be " + next + " (in draft)"; show();
  });
  document.getElementById("fb-clear").addEventListener("click", function () { draft.events = []; delete draft.settings; show(); });
  document.getElementById("fb-copy").addEventListener("click", function () {
    var text = "Please save this design feedback from the MapleStruct Gallery (show me what will be saved first):\n" + out.value;
    var done = function () { status.textContent = "Copied. Paste it into your conversation with the agent."; };
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(done, function () { out.select(); status.textContent = "Select-all is active: press Ctrl+C."; });
    } else { out.select(); status.textContent = "Select-all is active: press Ctrl+C."; }
  });
  document.getElementById("fb-download").addEventListener("click", function () {
    var a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([out.value], {type: "application/json"}));
    a.download = "gallery-feedback.json"; document.body.appendChild(a); a.click(); a.remove();
  });
  show();
  if (/[?&]why=open/.test(location.search)) $$("details.why").forEach(function (d) { d.open = true; });
  filter(); all();
  if (/[?&]compare=1/.test(location.search)) { $$(".card .cmp").slice(0, 3).forEach(function (x) { x.checked = true; }); compare(); }
  var vq = /[?&]view=([a-z0-9-]+)/.exec(location.search);
  if (vq && document.getElementById("candidate-" + vq[1])) openV(document.getElementById("candidate-" + vq[1]));
  var dq = /[?&]device=(desktop|tablet|phone)/.exec(location.search); if (dq) setDevice(dq[1]);

  // ---------- self-test (tests): feedback draft (Phase 06) + previews, filters, comparison, viewer (Phase 08) ----------
  if (/[?&]selftest=1/.test(location.search)) {
    var R = [], ok = function (n, c, i) { R.push({check: n, pass: !!c, info: i || ""}); };
    ok("no-events-before-click", draft.events.length === 0);
    var cards = $$("#cands .card");
    ok("one-live-preview-per-candidate", cards.length === D.candidates.length && cards.every(function (c) {
      var s = c.querySelector("iframe").getAttribute("src") || ""; return s.indexOf("candidate=" + c.getAttribute("data-key")) > 0; }));
    ok("no-broken-images", $$("img").every(function (i) { return i.complete && i.naturalWidth > 0; }), $$("img").length + " images");
    ok("thumbnails-fit-their-card", cards.every(function (c) {           // whole 1440 px page visible, nothing cropped
      var f = c.querySelector(".frame"), st = f.parentNode, i = f.querySelector("iframe");
      var sc = +(/scale\(([\d.]+)\)/.exec(i.style.transform) || [0, 0])[1];
      return f.getBoundingClientRect().width <= st.clientWidth + 1 && Math.abs(i.width * sc - f.getBoundingClientRect().width) <= 2; }),
      cards.map(function (c) { return c.querySelector(".frame").getBoundingClientRect().width.toFixed(0) + "/" + c.querySelector(".frame").parentNode.clientWidth; }).join(" "));
    ok("thumbnails-not-focusable", $$("#cands .frame").every(function (f) { return f.inert || f.hasAttribute("inert"); }));
    $("#g-scenario").value = "lab"; $("#g-scenario").dispatchEvent(new Event("change"));
    $("#g-lang").value = "zh"; $("#g-lang").dispatchEvent(new Event("change"));
    $("#g-page").value = "orders"; $("#g-page").dispatchEvent(new Event("change"));
    ok("toolbar-drives-all-previews", cards.every(function (c) { var s = c.querySelector("iframe").getAttribute("src"); return /scenario=lab/.test(s) && /lang=zh/.test(s) && /#\/orders$/.test(s); }));
    setDevice("phone");
    var f0 = cards[0].querySelector(".frame"), i0 = f0.querySelector("iframe");
    ok("device-switch", +i0.width === 390 && +i0.height === 844 && parseFloat(f0.style.height) > parseFloat(f0.style.width), i0.width + "x" + i0.height);
    setDevice("desktop");
    var themes = cards.map(function (c) { return c.getAttribute("data-theme"); });
    $("#f-theme").value = themes[0]; $("#f-theme").dispatchEvent(new Event("change"));
    ok("filter-hides-non-matching", cards.every(function (c) { return c.hidden === (c.getAttribute("data-theme") !== themes[0]); }), $("#f-count").textContent);
    $("#f-theme").value = ""; $("#f-theme").dispatchEvent(new Event("change"));
    var boxes = cards.slice(0, 2).map(function (c) { return c.querySelector(".cmp"); });
    boxes.forEach(function (x) { x.checked = true; });
    ok("compare-two", compare() === 2 && !$("#compare").hidden && $$(".cmp-col iframe").length === 2);
    boxes.forEach(function (x) { x.checked = false; }); compare();
    ok("compare-closed", $("#compare").hidden);
    openV(cards[1]);
    ok("viewer-opens", dlg.open && /candidate=/.test($("#v-stage iframe").getAttribute("src")) && $("#v-name").textContent === cards[1].getAttribute("data-name"));
    step(1); ok("viewer-next", V.card === cards[2 % cards.length]);
    dlg.close();
    cards[0].querySelector(".pick").click();
    ok("pick-is-local-only", !$("#pick-box").hidden && $("#pick-text").textContent.indexOf(cards[0].getAttribute("data-cmd")) > 0 && draft.events.length === 0);
    setPick(null);
    var more = $("#more-show");
    if (more) { more.click(); var lc = $$("#more-cards .card"); ok("more-directions-load", lc.length > 0 && lc.every(function (c) { return /library=/.test(c.querySelector("iframe").getAttribute("src") || ""); }), lc.length + " library designs"); more.click(); }
    // Phase 06 feedback checks
    var fbs = document.querySelectorAll(".fb");
    var b0 = fbs[0];
    b0.querySelector('.fb-r[value="layout"]').checked = true;
    b0.querySelector('.fb-r[value="nav"]').checked = true;
    b0.querySelector(".fb-note").value = "clear structure";
    var ctxRadio = document.querySelector('input[name="fb-scope"][value="' + (D.context.context ? "context" : "user") + '"]');
    ctxRadio.checked = true;
    b0.querySelector(".fb-fav").click();
    var e0 = draft.events[0];
    ok("favourite-recorded", e0 && e0.type === "template-favorited" && e0.target.templateId === b0.getAttribute("data-template"));
    ok("reasons-and-note", e0 && e0.reasonParams.join() === "layout,nav" && e0.reason === "clear structure");
    ok("scope-from-radio", e0 && e0.appliesTo === (D.context.context ? "context" : "user"));
    ok("compared-set", e0 && e0.target.compared.length === D.candidates.length);
    document.querySelector('input[name="fb-scope"][value="project"]').checked = true;
    fbs[1].querySelector(".fb-no").click();
    var e1 = draft.events[1];
    ok("dislike-without-reason", e1 && e1.type === "template-rejected" && !e1.reasonParams && e1.appliesTo === "project");
    var rv = document.querySelector(".fb-revoke");
    if (rv) { rv.click(); ok("revoke-added", draft.events[2] && draft.events[2].type === "preference-revoked" && !!draft.events[2].refs); }
    ok("draft-json", JSON.parse(out.value).events.length === draft.events.length);
    var pass = R.every(function (x) { return x.pass; });
    var pre = document.createElement("pre"); pre.id = "ade-selftest"; pre.setAttribute("data-result", pass ? "PASS" : "FAIL");
    pre.textContent = JSON.stringify({results: R, draft: draft}); document.body.appendChild(pre);
    document.title = "SELFTEST:" + (pass ? "PASS" : "FAIL");
  }
})();
"""
