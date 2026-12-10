"""Visual evaluation engine (Phase 05, D-060).

Pipeline: a job (local pages × viewports) → tools/js/visual_eval.mjs measures the rendered pages in Edge (raw.json:
layout geometry, computed styles, tokens in effect, axe-core, real Tab key walk, layout-shift entries, failed requests,
screenshots and crops) → this module classifies the raw measurements into structured issues (`ade.visual-issue/1`)
and writes report.json + REPORT.md.

Every issue says HOW it was found (`method`): measured (deterministic geometry/style measurement), axe-core,
heuristic (measured data + a rule of thumb that can be wrong), agent-visual-judgement (the host agent looked at the
screenshots) or human. Subjective quality (category D) is never scored automatically: the report carries descriptive
metrics and a review sheet; judgements are added explicitly with `record_review`. Passing the automated checks is
not WCAG conformance.
"""
from __future__ import annotations

import datetime
import hashlib
import json
import pathlib
import re
import subprocess

from . import capture, session, theme

ROOT = pathlib.Path(__file__).resolve().parents[2]
SEVERITIES = ("critical", "serious", "moderate", "minor", "info")
CATEGORIES = ("technical", "accessibility", "consistency", "subjective")
METHODS = ("measured", "axe-core", "heuristic", "agent-visual-judgement", "human")
STATUSES = ("open", "proposed", "fixed-in-preview", "accepted", "rejected", "wont-fix", "false-positive", "approved-exception")
DIMENSIONS = {
    "information-hierarchy": "Is the most important information/task the most prominent? Do headings, size and position agree?",
    "visual-balance": "Is visual weight distributed deliberately (no unintended empty or crowded regions)?",
    "whitespace": "Does spacing group related items and separate unrelated ones?",
    "readability": "Line length, type size, contrast and density for sustained reading/scanning.",
    "information-density": "Right amount of information per screen for the task and audience?",
    "visual-cohesion": "Do components look like one system (shape, colour, type, elevation)?",
    "task-orientation": "Are the user's primary tasks visible and directly actionable?",
}
NOT_EVALUATED = [
    "Form error messages and recovery (needs a failed-submission flow per form; check manually or add a host test)",
    "Screen-reader output and reading order as announced (needs assistive technology)",
    "Zoom to 400 % / text spacing overrides (WCAG 1.4.10, 1.4.12) beyond the measured viewport widths",
    "Motion, animation and time limits",
    "Contrast of text over images or gradients (counted as 'contrastUnknown' per page)",
]
LIMITATIONS = [
    "Automated checks cover a subset of WCAG 2.2 A/AA; passing them is not a conformance claim.",
    "Overlap, alignment, spacing and cross-page rules are heuristics: review the crop before acting.",
    "The keyboard walk presses Tab only (no Enter/Escape/arrow keys) and is bounded per page.",
    "Only the installed Edge (Chromium) is measured; other engines are not covered.",
    "Focus inside the segments of native date/time inputs is drawn by the browser and is not measured.",
    "Text inside closed <details>, visually-hidden (sr-only) and aria-hidden content is excluded from layout checks.",
]

# raw finding kind → (category, rule id, severity, method, confidence, expected behaviour, design rule, fix kind)
RULES = {
    "page-overflow-x": ("technical", "T-PAGE-OVERFLOW-X", "serious", "measured", "high",
                        "No horizontal page scrolling; wide content wraps or scrolls inside its own labelled region.",
                        "responsive layout (registry: layout, nav)", "css"),
    "content-escapes": ("technical", "T-CONTENT-ESCAPES", "moderate", "measured", "medium",
                        "Content stays inside its visible container (wrap, shrink or scroll inside it).", "container (registry: card)", "css"),
    "clipped": ("technical", "T-CLIPPED", "moderate", "measured", "medium",
                "Text is not cut off by an overflow:hidden box (no fixed height/width that is too small).", "container sizing", "css"),
    "overlap": ("technical", "T-OVERLAP", "serious", "heuristic", "medium",
                "Text and controls do not overlap unless the overlap is decorative (aria-hidden / data-decorative).", "layout", "css"),
    "missing-image": ("technical", "T-MISSING-RESOURCE", "serious", "measured", "high",
                      "Every referenced resource loads.", "asset manifest", "manual"),
    "control-collapsed": ("technical", "T-HIDDEN-CONTROL", "serious", "measured", "high",
                          "Focusable controls have a visible box.", "component", "css"),
    "control-offscreen": ("technical", "T-HIDDEN-CONTROL", "serious", "measured", "high",
                          "Focusable controls are on the page, not positioned off-screen.", "component", "css"),
    "control-obscured": ("technical", "T-OBSCURED-CONTROL", "serious", "measured", "medium",
                         "Nothing covers the centre of a visible control.", "layering", "css"),
    "offcanvas-focusable": ("accessibility", "A-OFFCANVAS-FOCUS", "serious", "measured", "high",
                            "Closed off-canvas panels are removed from the tab order (inert / visibility:hidden) until opened.",
                            "navigation pattern (registry: nav)", "css"),
    "control-not-clickable": ("technical", "T-HIDDEN-CONTROL", "moderate", "measured", "high",
                              "Visible controls receive pointer input.", "component", "css"),
    "low-contrast": ("accessibility", "A-CONTRAST", "serious", "measured", "high",
                     "Text contrast ≥ 4.5:1 (≥ 3:1 for large text), WCAG 1.4.3.", "colour tokens (registry: accent, neutral, theme)", "token"),
    "small-text": ("accessibility", "A-SMALL-TEXT", "minor", "heuristic", "medium",
                   "Body and UI text ≥ 12 px.", "type scale (registry: font_size)", "token"),
    "small-target": ("accessibility", "A-TARGET-SIZE", "moderate", "measured", "high",
                     "Pointer targets ≥ 24×24 CSS px or spaced so a 24 px circle does not overlap another target (WCAG 2.5.8).",
                     "control size (registry: density)", "css"),
    "positive-tabindex": ("accessibility", "A-POSITIVE-TABINDEX", "moderate", "measured", "high",
                          "Tab order follows the DOM (no tabindex > 0).", "markup", "html"),
    "misaligned": ("consistency", "C-MISALIGNED", "minor", "heuristic", "low",
                   "Vertically stacked siblings share a left edge.", "layout grid (registry: spacing)", "css"),
}
FIX = {
    "T-PAGE-OVERFLOW-X": "Constrain {sel}: max-width:100% / min-width:0 on its grid or flex parent, overflow-wrap:anywhere for long text, "
                         "or move wide content into a keyboard-focusable scroll region.",
    "T-CONTENT-ESCAPES": "Give {sel} min-width:0 (flex/grid child) or overflow-wrap:anywhere; or let its container scroll.",
    "T-CLIPPED": "Remove the fixed size or overflow:hidden on {sel}, or show the full text (title/expand) if truncation is intended.",
    "T-OVERLAP": "Check positioning, negative margins or fixed heights around {sel}; restore normal flow.",
    "T-MISSING-RESOURCE": "Restore the asset or correct its path; record it in the asset manifest.",
    "T-HIDDEN-CONTROL": "Make {sel} visible when focusable, or remove it from the tab order with the element.",
    "T-OBSCURED-CONTROL": "Fix stacking (z-index/position) so {sel} is not covered by {by}.",
    "A-OFFCANVAS-FOCUS": "While {sel} is closed, hide it from focus: visibility:hidden (with the transform) or the inert attribute, "
                         "toggled together with the open state.",
    "A-TARGET-SIZE": "Give {sel} min-height/min-width 24 px (e.g. padding from the spacing scale) or more space between targets.",
    "A-POSITIVE-TABINDEX": "Remove tabindex>0 from {sel}; reorder the DOM instead.",
    "A-SMALL-TEXT": "Use a type token ≥ 12 px for {sel}.",
    "C-MISALIGNED": "Align {sel} to its siblings' left edge (same padding/margin token).",
}


def _sev(s):
    return SEVERITIES.index(s)


def _id(*parts) -> str:
    return "VI-" + hashlib.sha1("|".join(map(str, parts)).encode()).hexdigest()[:8]


# --------------------------------------------------------------------------------------------- colour helpers
def _rgb(v: str):
    v = (v or "").strip()
    m = re.fullmatch(r"#([0-9a-fA-F]{6})", v)
    if m:
        h = m.group(1)
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    m = re.match(r"rgba?\(([^)]+)\)", v)
    if m:
        p = [float(x) for x in re.split(r"[ ,/]+", m.group(1).strip()) if x]
        return tuple(p[:3])
    return None


def _lum(c):
    f = [x / 255 for x in c]
    f = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in f]
    return 0.2126 * f[0] + 0.7152 * f[1] + 0.0722 * f[2]


def contrast(a, b) -> float:
    x, y = sorted((_lum(a), _lum(b)), reverse=True)
    return (x + 0.05) / (y + 0.05)


def _color_tokens(root_tokens: dict) -> dict:
    return {k: _rgb(v) for k, v in root_tokens.items() if _rgb(v) and re.match(r"--ade-color-(fg|text|accent|danger|success|warning|info)", k)}


def _px(v: str):
    m = re.fullmatch(r"([\d.]+)(px|rem)", (v or "").strip())
    return float(m.group(1)) * (16 if m.group(2) == "rem" else 1) if m else None


class ToolUnavailable(RuntimeError):
    """An optional tool (Node.js, browser, tools/js packages) is missing: CLI exit 3, not an input error."""


# --------------------------------------------------------------------------------------------- run + classify
def run(job: dict, out_dir) -> dict:
    """Measure (Node + Edge) and classify. job: {origin, pages, viewports, login?, keyboardWidths?, exceptions?,
    expectedTokens?, session?, target?}. Returns the report (also written to out_dir)."""
    out = pathlib.Path(out_dir)
    ok, why = capture.available()
    if not ok:
        raise ToolUnavailable(f"visual evaluation unavailable: {why}")
    out.mkdir(parents=True, exist_ok=True)
    js = dict(job, edge=capture.find_browser(), outDir=str(out.resolve()))
    jf = out / "job.json"
    jf.write_text(json.dumps({k: v for k, v in js.items() if k not in ("expectedTokens", "sessionState", "config")}, indent=1), encoding="utf-8")
    p = subprocess.run([capture.find_node(), str(ROOT / "tools" / "js" / "visual_eval.mjs"), str(jf)], cwd=str(ROOT / "tools" / "js"),
                       capture_output=True, text=True, encoding="utf-8", timeout=job.get("timeout", 900))
    jf.unlink(missing_ok=True)
    if p.returncode != 0:
        raise RuntimeError("visual_eval.mjs failed: " + p.stderr[-1500:])
    raw = json.loads((out / "raw.json").read_text(encoding="utf-8"))
    rep = classify(raw, job)
    write(rep, out)
    return rep


def classify(raw: dict, job: dict) -> dict:
    issues: dict[str, dict] = {}

    def put(page, vp, rule_id, category, severity, method, confidence, selector, component, observed, expected, design_rule,
            fix, evidence, key_extra="", data=None):
        iid = _id(page, rule_id, selector or component, key_extra)
        w = vp[0] if vp else None
        if iid in issues:
            it = issues[iid]
            if w and w not in it["viewports"]:
                it["viewports"].append(w)
            if evidence.get("crop") and not it["evidence"].get("crop"):
                it["evidence"].update(evidence)
            if _sev(severity) < _sev(it["severity"]):
                it["severity"] = severity
            return it
        issues[iid] = it = {"schema": "ade.visual-issue/1", "issueId": iid, "page": page, "viewports": [w] if w else [],
                            "component": component, "selector": selector, "category": category, "rule": rule_id,
                            "severity": severity, "method": method, "confidence": confidence, "evidence": evidence,
                            "observed": observed, "expected": expected, "designRule": design_rule, "suggestedFix": fix,
                            "status": "open"}
        if data is not None:
            it["data"] = data   # structured measurement for fixers (iteration.py); prose fields are for people
        return it

    pages_out = []
    for run_ in raw["runs"]:
        page, vp, r = run_["page"], run_["viewport"], run_["raw"]
        shot = {"screenshot": r.get("screenshot"), "viewport": vp}
        pages_out.append({"page": page, "viewport": vp, "screenshot": r.get("screenshot"), "metrics": r.get("metrics"),
                          "contrastUnknown": r.get("stats", {}).get("contrastUnknown", 0), "axeViolations": len(r.get("axe", [])),
                          "tabbable": (r.get("keyboard") or {}).get("tabbable")})
        color_tokens = _color_tokens(r.get("rootTokens", {}))
        for f in r["findings"]:
            kind = f["kind"]
            if kind == "scroll-region":
                if not f["keyboard"] or not f["named"]:
                    # unreachable by keyboard = WCAG 2.1.1 failure; reachable but unnamed = best practice only
                    put(page, vp, "A-SCROLL-REGION", "accessibility", *(("serious", "measured", "high") if not f["keyboard"] else ("minor", "heuristic", "medium")),
                        f["selector"], f["component"],
                        f"Scrollable region ({f['scrollWidth']} px content in {f['clientWidth']} px) is "
                        + ("not keyboard-reachable" if not f["keyboard"] else "unnamed"),
                        "Intentional scroll regions are focusable (tabindex=0 or focusable content) and named.", "markup", {
                            "kind": "html", "change": f"Add tabindex=\"0\" and an aria-label to {f['selector']}"}, dict(shot, rect=f["rect"]))
                continue      # an intentional, accessible scroll region is normal design behaviour, not a defect
            cat, rid, sev, method, conf, expected, rule, fixkind = RULES[kind]
            sel = f["selector"]
            if kind == "low-contrast":
                fg, bg = _rgb(f["color"]), _rgb(f["background"])
                cands = sorted(((contrast(c, bg), k) for k, c in color_tokens.items() if contrast(c, bg) >= f["required"]),
                               key=lambda x: (abs(_lum(color_tokens[x[1]]) - _lum(fg)), x[1]))
                observed = f"Text \"{f['text'][:30]}\" {f['color']} on {f['background']}: {f['ratio']}:1 (needs {f['required']}:1, {f['fontSize']} px)."
                fix = {"kind": "token", "target": sel, "change": f"Use {cands[0][1]} ({round(cands[0][0], 2)}:1) for this text"
                       if cands else "Use a foreground colour token with sufficient contrast; none of the current colour tokens qualifies"}
                if cands:
                    f = dict(f, data={"token": cands[0][1]})
            elif kind == "page-overflow-x":
                observed = f"{sel} ends at {f['right']} px; the viewport is {f['viewportWidth']} px wide, so the whole page scrolls sideways."
                fix = {"kind": fixkind, "target": sel, "change": FIX[rid].format(sel=sel)}
            elif kind == "overlap":
                observed = f"\"{f['text'][:30]}\" ({sel}) overlaps \"{f['otherText'][:30]}\" ({f['other']}) by {f['area']} px²."
                sev = "serious" if f.get("controls") else "moderate"
                fix = {"kind": fixkind, "target": sel, "change": FIX[rid].format(sel=sel)}
            elif kind == "small-target":
                observed = f"Target \"{f['text'][:30]}\" is {f['size'][0]}×{f['size'][1]} px and another target lies within its 24 px circle."
                fix = {"kind": fixkind, "target": sel, "change": FIX[rid].format(sel=sel)}
            elif kind == "control-obscured":
                observed = f"The centre of {sel} is covered by {f['by']}."
                fix = {"kind": fixkind, "target": sel, "change": FIX[rid].format(sel=sel, by=f["by"])}
            elif kind == "content-escapes":
                observed = f"{sel} extends {f['by']} px past its bordered/filled container {f['container']}."
                fix = {"kind": fixkind, "target": sel, "change": FIX[rid].format(sel=sel)}
            elif kind == "clipped":
                observed = f"{sel} hides content: scroll size {f['scroll']} > visible {f['client']}."
                fix = {"kind": fixkind, "target": sel, "change": FIX[rid].format(sel=sel)}
            elif kind == "small-text":
                observed = f"{sel} renders at {f['fontSize']} px."
                fix = {"kind": fixkind, "target": sel, "change": FIX[rid].format(sel=sel)}
            elif kind == "offcanvas-focusable":
                observed = (f"{sel} is positioned off-screen ({f['transform']}) but its {f['count']} control(s) stay in the tab order "
                            f"(e.g. {', '.join(f['examples'][:2])}); keyboard users tab into an invisible panel.")
                fix = {"kind": fixkind, "target": sel, "change": FIX[rid].format(sel=sel)}
            elif kind == "missing-image":
                observed = f"Image {f['src']} did not load."
                fix = {"kind": "manual", "target": f["src"], "change": FIX[rid]}
            else:
                observed = f"{sel}: {kind.replace('-', ' ')}" + (f" (tabindex {f['tabindex']})" if "tabindex" in f else "")
                fix = {"kind": fixkind, "target": sel, "change": FIX.get(rid, "Review").format(sel=sel, by=f.get("by", ""))}
            put(page, vp, rid, cat, sev, method, conf, sel, f["component"], observed, expected, rule, fix,
                dict(shot, rect=f.get("rect"), crop=f.get("crop")), data=f.get("data"))
        for res in r.get("resources", []):
            put(page, vp, "T-MISSING-RESOURCE", "technical", "serious", "measured", "high", res["url"], "document",
                f"Request {res['url']} failed ({res.get('status') or res.get('error')}).", "Every referenced resource loads.",
                "asset manifest", {"kind": "manual", "target": res["url"], "change": FIX["T-MISSING-RESOURCE"]}, shot)
        for u in r.get("blocked", []):
            put(page, vp, "T-EXTERNAL-REQUEST", "technical", "minor", "measured", "high", u, "document",
                f"The page requested an external resource ({u}); it was blocked during evaluation.",
                "Local pages do not depend on third-party resources unless declared.", "asset manifest",
                {"kind": "manual", "target": u, "change": "Vendor and declare the asset, or remove the reference."}, shot)
        for e in r.get("pageErrors", []):
            put(page, vp, "T-SCRIPT-ERROR", "technical", "serious", "measured", "high", e[:60], "document",
                f"Uncaught script error: {e}", "No uncaught errors.", "host code", {"kind": "manual", "target": "page script",
                                                                                     "change": "Fix the error in the host code (outside MapleStruct's scope)."}, shot)
        cls = sum(x["value"] for x in r.get("layoutShift", []))
        if cls > 0.1:
            srcs = sorted({s for x in r["layoutShift"] for s in x["sources"]})
            put(page, vp, "T-LAYOUT-SHIFT", "technical", "serious" if cls > 0.25 else "moderate", "measured", "high", ",".join(srcs[:3]),
                "document", f"Cumulative layout shift {round(cls, 3)} during load (sources: {', '.join(srcs[:4]) or 'unknown'}).",
                "Cumulative layout shift ≤ 0.1.", "layout", {"kind": "css", "target": ",".join(srcs[:3]),
                                                               "change": "Reserve space for late content (min-height / aspect-ratio) or insert it below the fold."}, shot)
        for v in r.get("axe", []):
            if v["id"] == "color-contrast" and any(i["rule"] == "A-CONTRAST" and i["page"] == page for i in issues.values()):
                pass   # same defect already measured with the token suggestion; keep axe as corroboration below
            sev = {"critical": "critical", "serious": "serious", "moderate": "moderate", "minor": "minor"}.get(v["impact"], "moderate")
            target = v["nodes"][0]["target"] if v["nodes"] else ""
            put(page, vp, "A-AXE-" + v["id"], "accessibility", sev, "axe-core", "high", target, "axe", f"{v['help']} ({len(v['nodes'])}+ nodes; e.g. {target})",
                "No axe-core violations (WCAG 2.x A/AA + best practice).", "accessibility", {"kind": "manual", "target": target,
                                                                                               "change": v["nodes"][0]["summary"] if v["nodes"] else v["help"]}, shot)
        kb = r.get("keyboard")
        if kb:
            steps = kb["steps"]
            for i, s in enumerate(steps):
                if s.get("lost"):
                    if s.get("after", -2) == s.get("total", -1) - 1:
                        break      # focus left the last control: the natural end of the sequence, not a lost focus
                    put(page, vp, "A-FOCUS-LOST", "accessibility", "serious", "measured", "high", f"after step {i}", "document",
                        f"Tab press {i + 1} of {kb['tabbable']} left focus on <body>.", "Focus moves to the next control; it is never lost.",
                        "markup", {"kind": "html", "target": "page", "change": "Find the control after the last focused one; remove focus traps/blur handlers."}, shot)
                    break
                if s["indicator"] == "none" and s.get("same") and s.get("type") in ("date", "time", "datetime-local", "month", "week"):
                    continue   # Tab between the segments of a native date/time field: the browser's own segment highlight is not measurable here
                if s["indicator"] == "none":
                    put(page, vp, "A-FOCUS-INVISIBLE", "accessibility", "serious", "measured", "high", s["selector"], "keyboard",
                        f"Focused \"{s['text'][:30]}\" ({s['selector']}) shows no outline, shadow or style change.",
                        "Every focused control has a visible indicator (WCAG 2.4.7).", "focus ring (accent token)", {
                            "kind": "css", "target": s["selector"], "change": f"{s['selector']}:focus-visible {{ outline:2px solid var(--ade-color-accent); outline-offset:2px; }}"},
                        dict(shot, rect=s["rect"]), data={"selector": s["selector"]})
                if not s["visible"] or s["obscured"]:
                    put(page, vp, "A-FOCUS-HIDDEN", "accessibility", "serious", "measured", "medium", s["selector"], "keyboard",
                        f"Focus reached \"{s['text'][:30]}\" ({s['selector']}) but it is "
                        + ("off-screen" if s.get("offscreen") else "invisible" if not s["visible"] else "covered") + ".",
                        "A focused control is visible and not obscured (WCAG 2.4.11).", "layering", {
                            "kind": "css", "target": s["selector"], "change": "Keep focused controls visible (scroll-padding / z-index / no off-screen positioning)."},
                        dict(shot, rect=s["rect"]))
            order = [s for s in steps if not s.get("lost") and s.get("index", -1) >= 0]
            for a, b in zip(order, order[1:]):
                if b["rect"]["y"] + b["rect"]["h"] < a["rect"]["y"] - 40 and b["rect"]["x"] <= a["rect"]["x"]:
                    put(page, vp, "A-FOCUS-ORDER", "accessibility", "minor", "heuristic", "low", b["selector"], "keyboard",
                        f"Tab moves from \"{a['text'][:24]}\" up and left to \"{b['text'][:24]}\": visual and focus order may disagree.",
                        "Focus order follows the visual reading order (WCAG 2.4.3).", "layout (CSS order / grid placement)", {
                            "kind": "html", "target": b["selector"], "change": "Make DOM order match the visual order instead of reordering with CSS."},
                        dict(shot, rect=b["rect"]))
                    break
        for comp, s in (r.get("smallText") or {}).items():
            put(page, vp, "A-SMALL-TEXT", "accessibility", "minor", "heuristic", "medium", None, comp,
                f"{s['count']} text element(s) render below 12 px ({', '.join(f'{x} px' for x in sorted(s['sizes']))}; e.g. {s['example']}).",
                RULES["small-text"][5], RULES["small-text"][6], {"kind": "token", "target": s["example"], "change": FIX["A-SMALL-TEXT"].format(sel=s["example"])},
                dict(shot, rect=s.get("rect")))
        cons = r.get("consistency", {})
        for key, rid, what, fixtxt in (("fontOffScale", "C-TYPE-SCALE", "font size", "Use the nearest --ade-text-* token"),
                                       ("colorOffPalette", "C-PALETTE", "colour", "Use a colour token (semantic --ade-color-*)"),
                                       ("spacingOffScale", "C-SPACING-SCALE", "spacing", "Use the nearest --ade-space-* token")):
            groups: dict[str, list] = {}
            for k, v in cons.get(key, {}).items():
                val, comp = k.split("|", 1)
                groups.setdefault(comp, []).append((val, v))
            for comp, vals in groups.items():
                vals.sort(key=lambda x: -x[1]["count"])
                ex = vals[0][1]["examples"][0]
                put(page, vp, rid, "consistency", "minor", "heuristic", "medium" if key != "spacingOffScale" else "low", None, comp,
                    f"{sum(v['count'] for _, v in vals)} element(s) use {what} values outside the design tokens in effect: "
                    + ", ".join(f"{val} ×{v['count']}" for val, v in vals[:4]) + f" (e.g. {ex}).",
                    f"{what.capitalize()} values come from the approved token scale, or are recorded as approved exceptions.",
                    "design tokens (registry: font_size / accent / neutral / spacing)", {"kind": "token", "target": ex, "change": fixtxt + "."},
                    shot, data={"values": [{"value": val, "count": v["count"], "examples": v["examples"]} for val, v in vals]})
        same = {}
        for state, looks in (r.get("statusStyles") or {}).items():
            if len(looks) > 1:
                put(page, vp, "C-STATUS-SEMANTICS", "consistency", "moderate", "measured", "high", state, "status",
                    f"Status \"{state}\" is rendered with {len(looks)} different colour treatments.", "One status, one treatment.",
                    "badge / semantic colour tokens", {"kind": "css", "target": state, "change": "Map each status value to one semantic token."}, shot)
            for look in looks:
                same.setdefault(look, []).append(state)
        for look, states in same.items():
            if len(states) > 1:
                put(page, vp, "C-STATUS-SEMANTICS", "consistency", "minor", "heuristic", "medium", "|".join(sorted(states)), "status",
                    f"Different states {sorted(states)} share one colour treatment; only the text distinguishes them.",
                    "Distinct states use distinct semantic tokens (success / warning / info), with text kept.",
                    "badge (registry) + semantic colour tokens", {"kind": "css", "target": ".status", "change":
                    "Give each state a semantic modifier using --ade-color-{success,warning,info}(-subtle); text stays the primary cue."},
                    shot, key_extra="shared")
        m = r.get("metrics") or {}
        if m.get("maxLineChars", 0) > 95:
            put(page, vp, "D-LINE-LENGTH", "subjective", "minor", "heuristic", "low", None, "main",
                f"Longest text block averages {m['maxLineChars']} characters per line.", "About 45–90 characters per line for reading text.",
                "readability (registry: font_size, layout)", {"kind": "css", "target": "main", "change": "Constrain reading width (max-width in ch)."}, shot)
        hs = m.get("headings") or []
        if hs and (hs.count(1) != 1 or any(b - a > 1 for a, b in zip(hs, hs[1:]))):
            put(page, vp, "D-HEADING-OUTLINE", "subjective", "minor", "heuristic", "medium", None, "document",
                f"Heading levels in order: {hs}.", "One h1 and no skipped levels.", "information hierarchy",
                {"kind": "html", "target": "headings", "change": "Adjust heading levels in the template."}, shot)
    _cross_page(raw, put)
    _spec_checks(raw, job, put)
    for it in issues.values():   # keyboard symptom of a closed off-canvas panel: point to the root-cause issue
        if it["rule"] == "A-FOCUS-HIDDEN":
            root = [o["issueId"] for o in issues.values() if o["rule"] == "A-OFFCANVAS-FOCUS" and o["page"] == it["page"]]
            if root:
                it["relatedTo"] = root
                it["observed"] += f" Same cause as {root[0]} (closed off-canvas panel)."
    for it in issues.values():
        for ex in job.get("exceptions", []):
            if it["rule"] == ex["rule"] and ex.get("page", it["page"]) in (it["page"], "*") and ex.get("match", "") in (
                    (it["selector"] or "") + " " + it["component"] + " " + it["observed"]):
                it["status"], it["exception"] = "approved-exception", ex["reason"]
    ordered = sorted(issues.values(), key=lambda i: (_sev(i["severity"]), CATEGORIES.index(i["category"]), i["page"], i["rule"]))
    open_ = [i for i in ordered if i["status"] == "open"]
    return {"schema": "ade.visual-report/1", "generatedAt": datetime.datetime.now().isoformat(timespec="seconds"),
            "target": job.get("target", job.get("origin")), "browser": raw.get("browser"), "axe": raw.get("axe"),
            "viewports": sorted({tuple(r_["viewport"]) for r_ in raw["runs"]}), "pages": pages_out,
            "summary": {"open": len(open_), "exceptions": len(ordered) - len(open_),
                        "byCategory": {c: sum(1 for i in open_ if i["category"] == c) for c in CATEGORIES},
                        "bySeverity": {s: sum(1 for i in open_ if i["severity"] == s) for s in SEVERITIES},
                        "byMethod": {m_: sum(1 for i in open_ if i["method"] == m_) for m_ in METHODS},
                        "objectiveBlocking": sum(1 for i in open_ if i["method"] in ("measured", "axe-core") and _sev(i["severity"]) <= 1)},
            "issues": ordered, "review": {d: {"question": q, "status": "not-evaluated", "entries": []} for d, q in DIMENSIONS.items()},
            "notEvaluated": NOT_EVALUATED, "limitations": LIMITATIONS}


def _cross_page(raw, put):
    """Same component signature key styled differently on different pages (desktop width only)."""
    widest = max((r["viewport"][0] for r in raw["runs"]), default=0)
    seen: dict[str, dict[str, list]] = {}
    for r in raw["runs"]:
        if r["viewport"][0] != widest:
            continue
        for key, sigs in (r["raw"].get("signatures") or {}).items():
            for sig in sigs:
                seen.setdefault(key, {}).setdefault(sig, []).append(r["page"])
    for key, sigs in seen.items():
        pages = {p for ps in sigs.values() for p in ps}
        if len(sigs) > 1 and len(pages) > 1 and all(len(set(ps)) < len(pages) for ps in sigs.values()):
            desc = "; ".join(f"{sorted(set(ps))}: {s.split('|')[0]} {s.split('|')[1]} radius {s.split('|')[7]} bg {s.split('|')[4]}" for s, ps in sigs.items())
            put("*", [widest], "C-CROSS-PAGE", "consistency", "moderate", "measured", "medium", key, key,
                f"Component {key} looks different across pages — {desc}.",
                "A component looks the same on every page unless an approved page/component scope says otherwise.",
                "component tokens + scopes", {"kind": "css", "target": key, "change": "Unify the component's tokens or record the page scope as an approved exception."},
                {"viewport": [widest]})


def _resolve(vars_: dict) -> dict:
    out = {}
    for k in vars_:
        v, guard = str(vars_[k]), 0
        while "var(--" in v and guard < 10:
            v = re.sub(r"var\((--[\w-]+)\)", lambda m: str(vars_.get(m.group(1), m.group(0))), v)
            guard += 1
        out[k] = re.sub(r"\s+", " ", v).strip()
    return out


def _spec_checks(raw, job, put):
    """Rendered tokens must equal the approved design's compiled tokens; the config must respect the session's locks."""
    exp = job.get("expectedTokens")
    if exp:
        expected = _resolve(exp)
        for r in raw["runs"][:1]:
            got = r["raw"].get("rootTokens", {})
            same = lambda g, e: g.lower() == e.lower() or (e.lower() == "initial" and g == "")   # 'initial' = guaranteed-invalid → ""
            drift = [(k, expected[k], re.sub(r"\s+", " ", got[k])) for k in sorted(expected) if k in got and
                     not same(re.sub(r"\s+", " ", got[k]), expected[k])]
            missing = [k for k in sorted(expected) if k not in got]
            if drift or missing:
                put("*", None, "C-TOKEN-DRIFT", "consistency", "moderate", "measured", "high", None, ":root",
                    f"{len(drift)} rendered token(s) differ from the approved design and {len(missing)} are missing; e.g. "
                    + "; ".join(f"{k}: {g} (approved {e})" for k, e, g in drift[:3]) + (f"; missing {missing[:3]}" if missing else ""),
                    "Rendered :root tokens equal the approved design's compiled tokens.", "approved design version", {
                        "kind": "config", "target": ":root", "change": "Re-export the approved version (session export) or record the override as a design change."},
                    {"screenshot": r["raw"].get("screenshot")})
    if (job.get("session") or job.get("sessionState")) and job.get("config") is not None:
        st = job.get("sessionState") or session.load(job["session"])
        for c in session.check_locks(st, job["config"]):
            put("*", None, "C-LOCK", "consistency", "serious", "measured", "high", None, c["scope"],
                f"Lock {c['lockId']} pins {c['param']}={c['locked']} at {c['scope']}, but the evaluated design has {c['proposed']}.",
                "Locked parameters keep their locked values.", f"Design Lock {c['lockId']}", {
                    "kind": "config", "target": c["param"], "change": f"Restore {c['param']}={c['locked']} at {c['scope']} (or the owner unlocks it)."}, {})


# --------------------------------------------------------------------------------------------- output, review, compare
def markdown(rep: dict) -> str:
    s = rep["summary"]
    L = [f"# Visual evaluation — {rep['target']}", "",
         f"Browser {rep['browser']} · axe-core {rep['axe']} · viewports {', '.join(f'{w}×{h}' for w, h in rep['viewports'])} · {rep['generatedAt']}", "",
         f"**Open issues: {s['open']}** (approved exceptions: {s['exceptions']}) — by severity {s['bySeverity']}; by method {s['byMethod']}. "
         f"Objective blocking (measured/axe, critical+serious): **{s['objectiveBlocking']}**.", "",
         "Methods: *measured* = deterministic measurement; *axe-core* = rule engine; *heuristic* = measurement + rule of thumb (may be wrong); "
         "*agent-visual-judgement* / *human* = recorded opinion. Automated passing is not WCAG conformance.", "",
         "|ID|Sev|Cat|Rule|Page|Widths|Component / selector|Observed|Suggested fix|Method/conf.|Status|", "|---|---|---|---|---|---|---|---|---|---|---|"]
    for i in rep["issues"]:
        esc = lambda t: str(t).replace("|", "/").replace("\n", " ")
        crop = f" [crop]({i['evidence']['crop']})" if i["evidence"].get("crop") else ""
        L.append(f"|{i['issueId']}|{i['severity']}|{i['category']}|{i['rule']}|{i['page']}|{','.join(map(str, i['viewports']))}|"
                 f"{esc(i['component'])}<br>`{esc(i['selector'] or '')}`{crop}|{esc(i['observed'])}|{esc(i['suggestedFix']['change'])}|"
                 f"{i['method']}/{i['confidence']}|{i['status']}{' — ' + esc(i['exception']) if i.get('exception') else ''}|")
    L += ["", "## Subjective review (D)", "", "Not scored automatically. Entries are added with `maplestruct design evaluate review`.", ""]
    for d, v in rep["review"].items():
        L.append(f"- **{d}** — {v['status']}" + "".join(f"\n  - {e['by']} ({e['method']}): {e['finding']}" for e in v["entries"]))
    L += ["", "## Page metrics (descriptive)", "", "|Page|Width|Text coverage|Chars/10k px²|Font sizes|Headings|Centroid offset|Max chars/line|Contrast not measurable|",
          "|---|---|---|---|---|---|---|---|---|"]
    for p in rep["pages"]:
        m = p["metrics"] or {}
        L.append(f"|{p['page']}|{p['viewport'][0]}|{m.get('textCoverage')}|{m.get('charsPer10kPx')}|{m.get('distinctFontSizes')}|{m.get('headings')}|"
                 f"{m.get('centroidOffset')}|{m.get('maxLineChars')}|{p['contrastUnknown']}|")
    L += ["", "## Not evaluated automatically", ""] + [f"- {x}" for x in rep["notEvaluated"]]
    L += ["", "## Limitations", ""] + [f"- {x}" for x in rep["limitations"]]
    return "\n".join(L) + "\n"


def write(rep: dict, out_dir) -> None:
    out = pathlib.Path(out_dir)
    (out / "report.json").write_text(json.dumps(rep, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    (out / "REPORT.md").write_text(markdown(rep), encoding="utf-8", newline="\n")


def record_review(report_path, page: str, dimension: str, by: str, method: str, finding: str, *, severity="minor",
                  suggestion: str = "", evidence: str = "", rating: int | None = None) -> dict:
    """Add a subjective (D) judgement. Only 'agent-visual-judgement' or 'human' — never generated by the engine."""
    if dimension not in DIMENSIONS:
        raise ValueError(f"unknown dimension {dimension!r}: {', '.join(DIMENSIONS)}")
    if method not in ("agent-visual-judgement", "human"):
        raise ValueError("subjective entries come from the host agent's visual review or a human")
    if rating is not None and not 1 <= int(rating) <= 5:
        raise ValueError("rating is optional and 1–5")
    p = pathlib.Path(report_path)
    rep = json.loads(p.read_text(encoding="utf-8"))
    entry = {"by": by, "method": method, "page": page, "finding": finding, "rating": rating, "at": datetime.datetime.now().isoformat(timespec="seconds")}
    rep["review"][dimension]["entries"].append(entry)
    rep["review"][dimension]["status"] = "reviewed"
    iid = _id(page, "D-" + dimension, finding[:40])
    rep["issues"].append({"schema": "ade.visual-issue/1", "issueId": iid, "page": page, "viewports": [], "component": page, "selector": None,
                          "category": "subjective", "rule": "D-" + dimension.upper(), "severity": severity, "method": method,
                          "confidence": "medium" if method == "agent-visual-judgement" else "reported", "evidence": {"screenshot": evidence or None},
                          "observed": finding, "expected": DIMENSIONS[dimension], "designRule": dimension,
                          "suggestedFix": {"kind": "proposal", "target": page, "change": suggestion or "—"}, "status": "open"})
    write(rep, p.parent)
    return entry


def compare(before: dict, after: dict) -> dict:
    """Issue-level diff between two reports (same IDs = same rule on the same element of the same page)."""
    b = {i["issueId"]: i for i in before["issues"] if i["status"] == "open"}
    a = {i["issueId"]: i for i in after["issues"] if i["status"] == "open"}
    return {"resolved": sorted(set(b) - set(a)), "new": sorted(set(a) - set(b)), "persisting": sorted(set(a) & set(b)),
            "newBlocking": sorted(k for k in set(a) - set(b) if _sev(a[k]["severity"]) <= _sev("moderate") and a[k]["method"] != "heuristic"),
            "before": before["summary"]["open"], "after": after["summary"]["open"]}


def design_tokens(config: dict) -> dict:
    """Global tokens the approved config compiles to (used as expectedTokens)."""
    return {k: str(v) for k, v in theme.css_vars(theme.build(theme.resolve(config, "global"))).items()}
