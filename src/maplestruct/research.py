"""Design research records: reference cards, explainable candidate ranking, research report.

Card fields: refId, url, title, accessedAt, evidenceType, retrievedBy, modules[], observations[],
derivedRules[{ruleId, text}], license, usage ("reference" only for third-party pages), notes.
Observations are what the source says; derivedRules are MapleStruct's own abstractions (never copied code/CSS).
Ranking: S(card, brief) = Σ w_i f_i with published, non-negative, normalised weights; missing evidence → 0.
"""
from __future__ import annotations

from .url_policy import check_url

# Phase 03.2 (D-052): what kind of SOURCE a card comes from decides which design conclusions it may support.
# A documentation site's own fonts, colours and layout are the docs chrome, not the documented product's style.
SOURCE_TYPES = {
    "design-documentation": {
        "label": "Design documentation (guidelines, specs, token tables, usage rules)",
        "supports": ["principles", "rules", "stated-tokens", "component-specs", "accessibility-guidance", "content-guidance"],
        "notSupports": ["page-layout", "navigation", "visual-style", "typography-style", "colour-style"],
        "styleParams": []},
    "component-demo": {
        "label": "Component demo / example (Storybook, library examples)",
        "supports": ["component-anatomy", "component-states", "interaction", "density", "component-visuals"],
        "notSupports": ["page-layout", "navigation", "page-background"],
        "styleParams": ["card", "radius", "shadow", "button", "badge", "table", "density", "font", "font_size", "heading"]},
    "live-application": {
        "label": "Live application in real use",
        "supports": ["page-layout", "navigation", "density", "visual-style", "interaction", "component-visuals"],
        "notSupports": [],
        "styleParams": "*"},
    "template-gallery": {
        "label": "Template / theme demo or gallery (showcase content)",
        "supports": ["page-layout", "navigation", "visual-style", "composition", "component-visuals"],
        "notSupports": ["real-task-flows", "content-strategy"],
        "styleParams": "*"},
    "asset-repository": {
        "label": "Asset repository (icons, fonts, illustrations)",
        "supports": ["licensed-assets"],
        "notSupports": ["page-layout", "navigation", "visual-style", "rules"],
        "styleParams": []},
    "design-system-package": {
        "label": "Design-system package with machine-readable tokens (e.g. an OpenDesign package)",
        "supports": ["stated-tokens", "visual-style", "typography-style", "colour-style"],
        "notSupports": ["page-layout-evidence"],
        "styleParams": "*"},
    "tool-dataset": {
        "label": "Curated design dataset of a tool (e.g. UI UX Pro Max)",
        "supports": ["style-suggestions", "rules"],
        "notSupports": ["measured-evidence"],
        "styleParams": "*"},
}
LEGACY_KIND = {"design-system-docs": "design-documentation", "docs": "design-documentation", "live-demo": "template-gallery",
               "component-demo": "component-demo", "live-app": "live-application", "gallery": "template-gallery",
               "assets": "asset-repository"}
LEGACY_EVIDENCE = {"documentation_text": "design-documentation", "tool_dataset": "tool-dataset"}


def classify(record: dict) -> dict:
    """{sourceType, supports, notSupports, styleParams, basis}. Explicit `sourceType` wins; legacy `kind` /
    `evidenceType` are mapped (basis = inferred); otherwise unclassified, which supports no design conclusion."""
    st, basis = record.get("sourceType"), "declared"
    if st not in SOURCE_TYPES:
        st = LEGACY_KIND.get(record.get("kind")) or LEGACY_EVIDENCE.get(record.get("evidenceType"))
        basis = "inferred-from-legacy-fields" if st else "unclassified"
    if not st:
        return {"sourceType": "unclassified", "supports": [], "notSupports": ["*"], "styleParams": [], "basis": basis}
    spec = SOURCE_TYPES[st]
    return {"sourceType": st, "supports": spec["supports"], "notSupports": spec["notSupports"],
            "styleParams": spec["styleParams"], "basis": basis}


def allowed_style_params(record: dict, params: dict) -> tuple[dict, list[str]]:
    """Keep only the measured parameters this source type can support; return (kept, dropped)."""
    allowed = classify(record)["styleParams"]
    if allowed == "*":
        return dict(params), []
    kept = {k: v for k, v in params.items() if k in allowed}
    return kept, sorted(set(params) - set(kept))


EVIDENCE_STRENGTH = {"documentation_text": 1.0, "screenshot_observed": 0.8, "dom_css_observed": 1.0,
                     "user_supplied": 0.6, "tool_dataset": 0.5, "recalled_unverified": 0.0}
WEIGHTS = {"module_relevance": 0.5, "evidence": 0.3, "license_clarity": 0.2}
REQUIRED = ("refId", "url", "title", "accessedAt", "evidenceType", "retrievedBy", "modules", "observations",
            "derivedRules", "license", "usage")


def validate(cards: list[dict]) -> list[str]:
    p, ids, rule_ids = [], set(), set()
    for c in cards:
        rid = c.get("refId")
        cls = classify(c)
        for k in REQUIRED:
            if c.get(k) in (None, "", []) and not (k == "derivedRules" and c.get("sourceType") and not cls["styleParams"]
                                                   and c.get("evidenceType") == "dom_css_observed"):
                p.append(f"{rid}: missing {k}")
        if rid in ids:
            p.append(f"duplicate refId {rid}")
        ids.add(rid)
        ok, why = check_url(c.get("url", ""))
        if not ok:
            p.append(f"{rid}: url rejected by policy ({why})")
        if c.get("evidenceType") not in EVIDENCE_STRENGTH:
            p.append(f"{rid}: unknown evidenceType {c.get('evidenceType')!r}")
        if c.get("sourceType") is not None and c["sourceType"] not in SOURCE_TYPES and c["sourceType"] != "unclassified":
            p.append(f"{rid}: unknown sourceType {c['sourceType']!r} ({', '.join(SOURCE_TYPES)})")
        if c.get("usage") != "reference":
            p.append(f"{rid}: third-party research pages are reference-only")
        for r in c.get("derivedRules", []):
            if r.get("ruleId") in rule_ids:
                p.append(f"{rid}: duplicate ruleId {r.get('ruleId')}")
            rule_ids.add(r.get("ruleId"))
    return p


def score(card: dict, brief: dict) -> dict:
    wanted = set(brief.get("modules", []))
    have = set(card.get("modules", []))
    f = {"module_relevance": len(wanted & have) / len(wanted) if wanted else 0.0,
         "evidence": EVIDENCE_STRENGTH.get(card.get("evidenceType"), 0.0),
         "license_clarity": 0.5 if str(card.get("license") or "not stated").lower().startswith("not stated") else 1.0}
    total = round(sum(WEIGHTS[k] * v for k, v in f.items()), 3)
    cls = classify(card)
    return {"refId": card["refId"], "score": total, "features": {k: round(v, 3) for k, v in f.items()},
            "matchedModules": sorted(wanted & have), "sourceType": cls["sourceType"], "supports": cls["supports"]}


def rank(cards: list[dict], brief: dict) -> list[dict]:
    return sorted((score(c, brief) for c in cards), key=lambda s: (-s["score"], s["refId"]))


def report(cards: list[dict], brief: dict) -> str:
    ranked = rank(cards, brief)
    by_id = {c["refId"]: c for c in cards}
    L = [f"# Design Research Report — {brief.get('project', {}).get('name', 'project')}", "",
         "Generated by `ade design research`. Third-party pages are **reference only**: observations are paraphrased; "
         "derived rules are MapleStruct's own abstractions. No code, CSS, imagery or branding was copied.", "",
         f"Ranking: S = Σ wᵢfᵢ, weights {WEIGHTS}. Scores rank evidence usefulness for this brief, not design quality.", "",
         "|Rank|Ref|Score|Modules matched|Evidence|Licence/terms|", "|---|---|---|---|---|---|"]
    for i, s in enumerate(ranked, 1):
        c = by_id[s["refId"]]
        L.append(f"|{i}|[{c['refId']}]({c['url']})|{s['score']}|{', '.join(s['matchedModules']) or '-'}|{c['evidenceType']}|{c['license']}|")
    for s in ranked:
        c = by_id[s["refId"]]
        L += ["", f"## {c['refId']} — {c['title']}", f"Source: {c['url']} · accessed {c['accessedAt']} · via {c['retrievedBy']}", "",
              "Observations (source):"] + [f"- {o}" for o in c["observations"]] + ["", "Derived ADE rules:"]
        L += [f"- **{r['ruleId']}** {r['text']}" for r in c["derivedRules"]]
        if c.get("notes"):
            L += ["", f"Notes: {c['notes']}"]
    return "\n".join(L) + "\n"
