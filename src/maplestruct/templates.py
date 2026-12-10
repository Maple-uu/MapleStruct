"""Template library, recommendation (relevance + visual diversity), mixing and new-candidate generation.

Templates are data files (`templates/*.json`, schema ade.template/0.1); nothing about their number or style is
hard-coded here. Recommendation is deterministic:
  score = .35·purpose + .20·audience + .25·module coverage + .20·preference fit
then greedy maximal-marginal-relevance selection: pick argmax .7·score + .3·min_distance(selected), skipping any
template closer than MIN_DISTANCE to one already chosen. Distance is visually weighted (params.VISUAL_WEIGHT): page
composition, containers, navigation, headings and theme count far more than accent colour, so "same layout in another
colour" is not treated as a different style (Phase 03.1).
"""
from __future__ import annotations

import json
import pathlib

from . import params as P
from . import theme

WEIGHTS = {"purpose": .35, "audience": .20, "modules": .25, "prefs": .20}
PREF_WEIGHT_RANGE = (0.0, 0.5)          # Phase 07 (D-071): configurable, validated; default 0.20 = WEIGHTS unchanged


def check_pref_weight(w) -> float:
    """Validate a configured preference weight: a number in [0, 0.5]. Above 0.5 taste would outweigh the brief."""
    if isinstance(w, bool) or not isinstance(w, (int, float)):
        raise ValueError(f"preference weight must be a number, got {w!r}")
    lo, hi = PREF_WEIGHT_RANGE
    if not lo <= float(w) <= hi:
        raise ValueError(f"preference weight {w} outside the allowed range [{lo}, {hi}]")
    return float(w)


def weights(pref_weight=None) -> dict:
    """Score weights for a preference weight w: prefs = w, the three relevance weights keep their proportions and
    share 1 − w. None or 0.20 → exactly WEIGHTS (the Phase 03/06 behaviour)."""
    if pref_weight is None or float(pref_weight) == WEIGHTS["prefs"]:
        return dict(WEIGHTS)
    w = check_pref_weight(pref_weight)
    k = (1 - w) / (1 - WEIGHTS["prefs"])
    return {"purpose": WEIGHTS["purpose"] * k, "audience": WEIGHTS["audience"] * k, "modules": WEIGHTS["modules"] * k, "prefs": w}
MIN_DISTANCE = 0.35
LAMBDA = 0.7
REQUIRED = ("templateId", "name", "version", "summary", "suitableFor", "params", "layout", "components", "references",
            "strengths", "limitations", "license")
ACCENT_POOL = ["#3b5bdb", "#0b7285", "#b4532a", "#7048e8", "#2b8a3e", "#c2255c", "#1f5f8b", "#e67700", "#22b8cf"]


def load(directory, _seen=None) -> list[dict]:
    """All templates in `directory` plus any libraries it includes.

    A library may contain `library.json` = {"schema": "ade.template-library/0.1", "include": ["../other-dir", ...]}:
    research-derived, imported (OpenDesign, UI UX Pro Max) or third-party style packs live in their own directories and
    are added or removed by editing that list — the core library is never rewritten. Later duplicates of a templateId
    are reported by `validate`.
    """
    d = pathlib.Path(directory).resolve()
    seen = _seen if _seen is not None else set()
    if d in seen:
        return []
    seen.add(d)
    out = []
    for f in sorted(d.glob("*.json")):
        if f.name == "library.json":
            continue
        t = json.loads(f.read_text(encoding="utf-8-sig"))
        out.append(t)
    lib = d / "library.json"
    if lib.exists():
        for inc in json.loads(lib.read_text(encoding="utf-8-sig")).get("include", []):
            out += load(d / inc, seen)
    return out


def validate(templates: list[dict], known_refs: set[str] | None = None) -> list[str]:
    p, ids = [], set()
    for t in templates:
        tid = t.get("templateId")
        for k in REQUIRED:
            if t.get(k) in (None, "", []) and not (k == "references" and (t.get("origin", "").startswith("ade-generated") or t.get("provenance"))):
                p.append(f"{tid}: missing {k}")
        if tid in ids:
            p.append(f"duplicate templateId {tid}")
        ids.add(tid)
        try:
            prm = P.normalize(t.get("params", {}))
            bad = [r for r in theme.build(prm)["contrast"] if not r["pass"]]
            if bad:
                p.append(f"{tid}: contrast failures {bad[:2]}")
        except ValueError as e:
            p.append(f"{tid}: {e}")
        for r in t.get("references", []):
            if known_refs is not None and r.get("refId") not in known_refs:
                p.append(f"{tid}: reference {r.get('refId')} not in research cards")
    return p


def _overlap(want, have):
    want = set(want or [])
    return len(want & set(have or [])) / len(want) if want else 0.0


def score(t: dict, brief: dict, prefs: dict, W: dict | None = None) -> dict:
    W = W or WEIGHTS
    rec = brief.get("recommendation", {})
    s = t["suitableFor"]
    norm = P.normalize(t["params"])
    pref_items = [(P.LEGACY.get(k, k), v) for k, v in prefs.items() if P.LEGACY.get(k, k) in P.REGISTRY]
    pref_fit = (sum(norm[k] == (P.normalize({k: v})[k]) for k, v in pref_items) / len(pref_items)) if pref_items else 0.0
    f = {"purpose": _overlap(rec.get("purposeTags"), s.get("purposes")),
         "audience": _overlap(rec.get("audienceTags"), s.get("audiences")),
         "modules": _overlap(brief.get("modules"), s.get("modules")),
         "prefs": pref_fit}
    return {"templateId": t["templateId"], "score": round(sum(W[k] * v for k, v in f.items()), 3),
            "features": {k: round(v, 3) for k, v in f.items()}}


def apply_brand(params: dict, brand: dict) -> dict:
    """Organisation brand constraints (locked org preferences) override every candidate."""
    return {**params, **{P.LEGACY.get(k, k): v for k, v in brand.items() if P.LEGACY.get(k, k) in P.REGISTRY}}


def recommend(templates: list[dict], brief: dict, prefs: dict | None = None, brand: dict | None = None,
              count: int | None = None, pref_weight=None) -> dict:
    prefs, brand, W = prefs or {}, brand or {}, weights(pref_weight)
    scored = sorted((score(t, brief, prefs, W) for t in templates), key=lambda s: (-s["score"], s["templateId"]))
    return _select(scored, {t["templateId"]: t for t in templates}, brief, brand, count)


def _want(brief, count):
    want = count or brief.get("recommendation", {}).get("count", 4)
    return max(3, min(6, int(want)))


def _select(scored, by_id, brief, brand, count, adjusted_label="brandAdjusted"):
    """Greedy maximal-marginal-relevance selection (relevance vs. visual difference), shared by both rankers."""
    want = _want(brief, count)
    chosen, skipped = [], []
    pool = list(scored)
    while pool and len(chosen) < want:
        best, best_val = None, None
        # Phase 08 (D-081): page compositions are covered first. A template whose composition (layout) is already
        # among the picks is considered only when no eligible template with a new composition is left; otherwise
        # strong relevance kept selecting several near-relatives of the best match (user feedback 2026-12-06).
        used = {P.normalize(c["params"])["layout"] for c in chosen}
        for fresh_only in (True, False):
            for s in pool:
                prm = apply_brand(by_id[s["templateId"]]["params"], brand)
                if fresh_only and P.normalize(prm)["layout"] in used:
                    continue
                dmin = min((P.distance(prm, c["params"]) for c in chosen), default=1.0)
                if dmin < MIN_DISTANCE:
                    continue
                val = LAMBDA * s["score"] + (1 - LAMBDA) * dmin
                if best_val is None or val > best_val + 1e-9:
                    best, best_val, best_d = s, val, dmin
            if best is not None:
                break
        if best is None:
            break
        pool.remove(best)
        t = by_id[best["templateId"]]
        chosen.append({"candidateId": t["templateId"], "templateId": t["templateId"], "name": t["name"], "rank": len(chosen) + 1,
                       "score": best["score"], "features": best["features"], "mmr": round(best_val, 3),
                       "minDistance": round(best_d, 3), adjusted_label: sorted(k for k in brand if P.LEGACY.get(k, k) in P.REGISTRY),
                       "params": P.normalize(apply_brand(t["params"], brand))})
    for s in pool:
        prm = apply_brand(by_id[s["templateId"]]["params"], brand)
        dmin = min((P.distance(prm, c["params"]) for c in chosen), default=1.0)
        val = round(LAMBDA * s["score"] + (1 - LAMBDA) * dmin, 3)
        skipped.append({"templateId": s["templateId"], "score": s["score"], "mmr": val, "minDistance": round(dmin, 3),
                        "reason": "too similar to a chosen candidate" if dmin < MIN_DISTANCE else
                        "same page composition as a chosen candidate ("
                        + P.normalize(prm)["layout"] + "); compositions not yet shown came first"
                        if P.normalize(prm)["layout"] in {P.normalize(c["params"])["layout"] for c in chosen} else
                        f"count reached; its relevance+diversity value {val} is below the last pick "
                        f"({chosen[-1]['mmr'] if chosen else '-'}) because it shares many parameters with an earlier pick"})
    return {"requested": want, "returned": len(chosen), "candidates": chosen, "notRecommended": skipped,
            "note": None if len(chosen) >= 3 else "fewer than 3 visually distinct templates in library; generate more"}


# ------------------------------------------------------------------------------------------------ Phase 06
FAVORITE_BONUS, DISLIKE_PENALTY = 0.05, 0.25
EXPLORE_DISTANCE = 0.5


def personal_fit(norm: dict, eff: dict) -> dict:
    """Weighted agreement of one template's parameters with the effective preferences:
    fit = (Σ w·[match] − Σ w·[uses a disliked value]) / Σ w, in [−1, 1], w = c × visual weight of the parameter
    (params.VISUAL_WEIGHT: composition 4, theme 2.5, containers 3 … motion 0.25 — the same weights as the visual distance);
    c = 1 for explicit/organisation values, the learned confidence for inferred ones. A template is chosen for its
    structure; fine parameters (density, radius, motion) can be tuned after selection, so they count less.
    Enforced brand/lock values are excluded (every candidate gets them)."""
    num = den = 0.0
    matches, mismatches, avoided = [], [], []
    for k, it in eff["values"].items():
        if k not in P.REGISTRY or it["kind"] in ("brand", "design-lock"):
            continue
        c = it["confidence"] * P.VISUAL_WEIGHT.get(k, 1.0)
        den += c
        row = {"param": k, "preferred": it["value"], "template": norm[k], "source": it["kind"], "level": it["level"],
               "confidence": it["confidence"], "weight": round(c, 3)}
        if norm[k] == it["value"]:
            num += c
            matches.append(row)
        else:
            mismatches.append(row)
    for k, items in eff["avoid"].items():
        for a in items:
            c = a["confidence"] * P.VISUAL_WEIGHT.get(k, 1.0)
            den += c
            if norm.get(k) == a["value"]:
                num -= c
                avoided.append({"param": k, "value": a["value"], "source": a["kind"], "level": a["level"], "confidence": a["confidence"]})
    return {"fit": round(num / den, 3) if den else 0.0, "matches": matches, "mismatches": mismatches, "avoided": avoided}


def personalize(templates: list[dict], brief: dict, eff: dict, *, legacy_prefs: dict | None = None, brand: dict | None = None,
                locks: list[dict] | None = None, count: int | None = None, cards: list[dict] | None = None,
                pref_weight=None) -> dict:
    """Personalized, explained recommendation (Phase 06, D-069; preference weight configurable since Phase 07).

    Cold start (no personal preference applies to this context): exactly `recommend()` — same candidates, same order —
    plus explanations. Otherwise the preference feature uses `personal_fit` and template signals (favorite +0.05,
    dislike −0.25), relevance features are unchanged, and the same relevance/diversity selection runs. Finally one slot
    is reserved for exploration: if every pick agrees with the preferences, the last pick is replaced by the most relevant
    template that is visually far (≥ 0.5) from the best-fitting pick and not disliked, so one style never takes over.
    Brand rules and global Design Locks adjust every candidate and are never overridden."""
    enforce = dict(brand or {}) | {lk["param"]: lk["value"] for lk in (locks or []) if lk.get("scope", "global") == "global"}
    by_id = {t["templateId"]: t for t in templates}
    W = weights(pref_weight)
    if not eff.get("personal"):
        rec = recommend(templates, brief, legacy_prefs, enforce, count, pref_weight)
        mode = "cold-start" if not legacy_prefs else "organisation-defaults-only"
    else:
        scored = []
        for t in templates:
            s = score(t, brief, {}, W)
            f = personal_fit(P.normalize(t["params"]), eff)
            adj = (FAVORITE_BONUS if t["templateId"] in eff["templates"]["favorite"] else 0.0) - (
                DISLIKE_PENALTY if t["templateId"] in eff["templates"]["dislike"] else 0.0)
            feats = dict(s["features"], prefs=f["fit"])
            total = round(sum(W[k] * v for k, v in feats.items()) + adj, 3)
            scored.append({"templateId": t["templateId"], "score": total, "features": feats | {"templateSignal": adj}})
        scored.sort(key=lambda s: (-s["score"], s["templateId"]))
        rec = _select(scored, by_id, brief, enforce, count)
        mode = "personalized"
        _explore(rec, scored, by_id, eff, enforce)
    for c in rec["candidates"]:
        c["explanation"] = explain(by_id[c["templateId"]], brief, eff, c, enforce, cards, W)
    for n in rec["notRecommended"]:
        n["explanation"] = _short(by_id[n["templateId"]], eff)
    rec["mode"] = mode
    rec["weights"] = {k: round(v, 4) for k, v in W.items()}
    rec["profile"] = {"dataClass": eff.get("dataClass"), "learning": eff.get("learning"), "conflicts": eff["conflicts"],
                      "notUsed": eff["notUsed"], "applied": {k: {x: v[x] for x in ("value", "kind", "level", "confidence")}
                                                             for k, v in eff["values"].items()}}
    return rec


def _explore(rec, scored, by_id, eff, enforce):
    cands = rec["candidates"]
    if len(cands) < 3:
        return
    top = cands[0]
    far = [c for c in cands[1:] if P.distance(c["params"], top["params"]) >= EXPLORE_DISTANCE]
    if far:                                     # the selection already contains a clearly different style
        far[-1]["exploration"] = True
        return
    chosen = {c["templateId"] for c in cands}
    for s in scored:
        tid = s["templateId"]
        prm = P.normalize(apply_brand(by_id[tid]["params"], enforce))
        if tid in chosen or tid in eff["templates"]["dislike"]:
            continue
        if P.distance(prm, top["params"]) >= EXPLORE_DISTANCE and all(P.distance(prm, c["params"]) >= MIN_DISTANCE for c in cands[:-1]):
            out = cands.pop()
            rec["notRecommended"].insert(0, {"templateId": out["templateId"], "score": out["score"], "mmr": out["mmr"],
                                             "minDistance": out["minDistance"], "reason": "replaced by an exploration candidate (keeps the choice diverse)"})
            rec["notRecommended"] = [n for n in rec["notRecommended"] if n["templateId"] != tid]
            t = by_id[tid]
            cands.append({"candidateId": tid, "templateId": tid, "name": t["name"], "rank": len(cands) + 1, "score": s["score"],
                          "features": s["features"], "mmr": None, "minDistance": round(min(P.distance(prm, c["params"]) for c in cands), 3),
                          "brandAdjusted": sorted(k for k in enforce if P.LEGACY.get(k, k) in P.REGISTRY), "params": prm, "exploration": True})
            return


def explain(t: dict, brief: dict, eff: dict, cand: dict, enforce: dict, cards: list[dict] | None = None, W: dict | None = None) -> dict:
    W = W or WEIGHTS
    """Why this template was recommended, what fits and what may not, and how strong the evidence is."""
    rec, s = brief.get("recommendation", {}), t["suitableFor"]
    norm = P.normalize(t["params"])
    f = personal_fit(norm, eff)
    purpose = sorted(set(rec.get("purposeTags") or []) & set(s.get("purposes") or []))
    audience = sorted(set(rec.get("audienceTags") or []) & set(s.get("audiences") or []))
    modules = sorted(set(brief.get("modules") or []) & set(s.get("modules") or []))
    missing = sorted(set(brief.get("modules") or []) - set(s.get("modules") or []))
    why = []
    if purpose:
        why.append(f"fits the site purpose: {', '.join(purpose)}")
    if audience:
        why.append(f"suits the audience: {', '.join(audience)}")
    if modules:
        why.append(f"covers {len(modules)}/{len(brief.get('modules') or [])} required modules: {', '.join(modules)}")
    if f["matches"]:
        why.append("matches your preferences: " + ", ".join(f"{m['param']}={m['preferred']} ({m['source']}, {m['level']})" for m in f["matches"]))
    if not why:
        why.append("kept for visual variety: little overlap with the brief")
    limits = list(t.get("limitations", []))
    if missing:
        limits.append(f"not designed for: {', '.join(missing)}")
    if not purpose:
        limits.append("not made for this site purpose (" + ", ".join(rec.get("purposeTags") or ["unspecified"]) + ")")
    adjusted = sorted(k for k in enforce if P.LEGACY.get(k, k) in P.REGISTRY and P.normalize({k: enforce[k]})[P.LEGACY.get(k, k)] != norm[P.LEGACY.get(k, k)])
    if adjusted:
        limits.append(f"brand rules / Design Locks change {', '.join(adjusted)}; the result differs from the template's own preview")
    uncertain = [u for u in eff["notUsed"] if u["param"] in norm and u["value"] == norm[u["param"]]]
    refs = {c["refId"]: c for c in (cards or [])}
    quality = {"contrast": "all WCAG contrast checks of the generated palette pass (enforced by the generator)",
               "license": t.get("license", "unknown"), "origin": t.get("origin", "unknown"),
               "references": [{"refId": r["refId"], "license": refs.get(r["refId"], {}).get("license", "unknown"),
                               "sourceType": refs.get(r["refId"], {}).get("sourceType", "unknown")} for r in t.get("references", [])]}
    return {"why": why, "matches": f["matches"], "mayNotFit": f["mismatches"], "usesDisliked": f["avoided"],
            "insufficientEvidence": uncertain, "limitations": limits,
            "templateSignal": ("you marked it as a favourite" if t["templateId"] in eff["templates"]["favorite"] else
                               "you marked it 'not for me' in this context" if t["templateId"] in eff["templates"]["dislike"] else None),
            "conflicts": [c for c in eff["conflicts"]], "exploration": bool(cand.get("exploration")),
            "explorationNote": ("included to keep the choice diverse: it differs visually from your best-matching candidate"
                                if cand.get("exploration") else None), "quality": quality,
            "scoreParts": {k: round(W[k] * v, 3) for k, v in cand["features"].items() if k in W}}


def _short(t, eff):
    f = personal_fit(P.normalize(t["params"]), eff)
    return {"matches": [m["param"] for m in f["matches"]], "mayNotFit": [m["param"] for m in f["mismatches"]],
            "usesDisliked": [a["param"] for a in f["avoided"]]}


def generate(existing: list[dict], seed: int = 0, brand: dict | None = None, name: str | None = None) -> dict:
    """New candidate as far as possible from existing ones: per parameter, the least-used allowed value."""
    params = {}
    for i, (k, spec) in enumerate(P.REGISTRY.items()):
        values = ACCENT_POOL if spec[0] == "hex" else list(spec[0])
        used = [P.normalize(c["params"])[k] for c in existing]
        rot = values[(seed + i) % len(values):] + values[:(seed + i) % len(values)]
        params[k] = min(rot, key=lambda v: (used.count(v), rot.index(v)))
    if params["heading_font"] == params["font"]:
        params["heading_font"] = "same"
    params = P.normalize(apply_brand(params, brand or {}))
    theme.build(params)  # raises if no accessible palette exists
    gid = name or f"gen-{seed + 1}"
    return {"candidateId": gid, "templateId": gid, "name": f"Generated variation ({gid})", "rank": None, "score": None,
            "origin": "ade-generated (no external reference)",
            "minDistance": round(min((P.distance(params, c["params"]) for c in existing), default=1.0), 3),
            "params": params, "summary": describe(params)}


def mix(base: dict, takes: list[tuple[dict, list[str]]]) -> dict:
    """Base template params with selected parameters taken from other templates (template fusion).
    Keys may be parameter ids, layer names (visual, layout, component, interaction) or component groups
    (colors, type, nav, table, kpi, chart, form, calendar, ...; see params.groups()). Later takes win.
    Compatibility and contrast are checked when the result is compiled (session.select → theme.compile)."""
    out = dict(P.normalize(base))
    for src, keys in takes:
        srcn = P.normalize(src)
        for k in P.expand(keys):
            out[k] = srcn[k]
    return out


def describe(p: dict) -> str:
    p = P.normalize(p)
    return (f"{p['layout'].capitalize()} composition, {p['card']} containers, {p['nav']} navigation ({p['nav_style']}), "
            f"{p['heading']} headings, {p['button']} buttons, {p['badge']} badges, {p['backdrop']} background. "
            f"{p['theme'].capitalize()} theme, {p['neutral']} neutrals with accent {p['accent']}; {p['font']} type at "
            f"{p['font_size']}px{'' if p['heading_font'] == 'same' else ', ' + p['heading_font'] + ' headings'}; "
            f"{p['spacing']} spacing, {p['radius']} radius, {p['shadow']} shadow, {p['density']} density; "
            f"{p['nav']} navigation, {p['card']} cards, {p['table']} tables, {p['chart']} charts, {p['icon']} icons, "
            f"{p['motion']} motion.")
