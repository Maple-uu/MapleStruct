"""Compile a design configuration (template params + scoped overrides) into tokens, CSS and a contrast report.

config = {"template": id, "global": {param: value}, "pages": {page: {param: value}}, "components": {comp: {...}}}

* Global params → `:root` custom properties (a superset of the Phase 02 tokens.css variables).
* Page / component overrides → the same variables re-declared under `[data-page="x"]` / `[data-component="y"]`.
  CSS inheritance then confines a local change to that subtree: it cannot leak to other pages or components.
* Accessibility minimums (WCAG 2.2 AA) are enforced for every scope; a failing scope makes compile() raise.
Light-theme colour derivation is identical to tokens.build (Phase 02), so the baseline template reproduces it.
"""
from __future__ import annotations

import functools
import json
import re

from . import params as P
from . import tokens
from .color import contrast, darken_until, mix
from .tokens import CHART_SEEDS, INK, MIN_TEXT, MIN_UI, SEMANTIC_SEEDS, WHITE, _scale, contrast_report

# Lookup tables come from the parameter registry (registry/design-params.json, css.table) — the same data the JS engine
# reads from the Studio state, so the two cannot drift. Refreshed when the registry is (re)activated.
TYPE_STEPS = {"xs": (-2, 1.333, 400), "sm": (-1, 1.385, 400), "md": (0, 1.429, 400), "lg": (2, 1.5, 500),
              "xl": (10 / 7, 1.4, 600), "2xl": (12 / 7, 1.333, 600), "3xl": (16 / 7, 1.25, 600)}
NEUTRAL_SEEDS = FONTS = SPACING = RADIUS = ROW = MOTION = SHADOW = CARD = CONTENT_MAX = HEADING = BUTTON = BADGE = BACKDROP = None
TABLE = CHART = ICON = None


def _load_tables():
    global NEUTRAL_SEEDS, FONTS, SPACING, RADIUS, ROW, MOTION, SHADOW, CARD, CONTENT_MAX, HEADING, BUTTON, BADGE, BACKDROP
    global TABLE, CHART, ICON
    T = P.table
    NEUTRAL_SEEDS, FONTS, SPACING, RADIUS, ROW, MOTION = T("neutral"), T("font"), T("spacing"), T("radius"), T("density"), T("motion")
    SHADOW, CARD, CONTENT_MAX, HEADING, BUTTON, BADGE = T("shadow"), T("card"), T("layout"), T("heading"), T("button"), T("badge")
    BACKDROP, TABLE, CHART, ICON = T("backdrop"), T("table"), T("chart"), T("icon")
    _build_cached.cache_clear()
    _affected_cached.cache_clear()


def _colors_light(seed_neutral: str, accent: str):
    neutral_seed = mix(seed_neutral, accent, 0.08)
    neutral, brand = _scale(neutral_seed), _scale(accent)
    bg, surface, subtle = mix(neutral[50], WHITE, .5), WHITE, neutral[50]
    c = {"bg": bg, "surface": surface, "surface-subtle": subtle, "surface-sunken": neutral[100],
         "border": neutral[200], "border-strong": neutral[300], "fg": neutral[950],
         "fg-muted": darken_until(neutral[500], subtle, MIN_TEXT, INK),
         "fg-subtle": darken_until(neutral[400], surface, MIN_UI, INK),
         "accent": darken_until(brand[500], surface, MIN_TEXT, INK),
         "accent-hover": None, "accent-subtle": brand[50], "accent-fg": WHITE,
         "focus": darken_until(brand[400], surface, MIN_UI, INK)}
    c["accent"] = darken_until(c["accent"], c["accent-subtle"], MIN_TEXT, INK)
    c["accent-hover"] = mix(c["accent"], INK, .15)
    for name, seed in SEMANTIC_SEEDS.items():
        c[f"{name}-subtle"] = mix(seed, WHITE, .9)
        c[name] = darken_until(seed, c[f"{name}-subtle"], MIN_TEXT, INK)
    chart = [darken_until(x, surface, MIN_UI, INK) for x in [accent] + CHART_SEEDS[1:]]
    return c, neutral, brand, chart


def _colors_dark(seed_neutral: str, accent: str):
    """R-THEME-01/02: same roles, swapped values; surfaces lighten as they rise; text/accent lightened to pass."""
    neutral, brand = _scale(mix(seed_neutral, accent, 0.08)), _scale(accent)
    bg = mix(neutral[950], "#000000", .35)
    surface = mix(neutral[950], neutral[900], .35)
    subtle = mix(surface, neutral[700], .30)
    c = {"bg": bg, "surface": surface, "surface-subtle": subtle, "surface-sunken": mix(surface, neutral[700], .55),
         "border": mix(surface, neutral[500], .38), "border-strong": mix(surface, neutral[400], .62), "fg": neutral[50],
         "fg-muted": darken_until(neutral[300], subtle, MIN_TEXT, WHITE),
         "fg-subtle": darken_until(neutral[500], surface, MIN_UI, WHITE)}
    acc_subtle = mix(brand[500], surface, .78)
    acc = darken_until(brand[400], subtle, MIN_TEXT, WHITE)
    for i in range(41):  # accent must also carry readable text on top of it and stay readable on its tint
        cand = mix(acc, WHITE, i / 40)
        fg = INK if contrast(INK, cand) >= contrast(WHITE, cand) else WHITE
        if contrast(fg, cand) >= MIN_TEXT and contrast(cand, surface) >= MIN_TEXT and contrast(cand, acc_subtle) >= MIN_TEXT:
            acc, accent_fg = cand, fg
            break
    else:
        raise ValueError(f"no accessible dark accent for {accent}")
    c.update({"accent": acc, "accent-hover": mix(acc, WHITE, .14), "accent-subtle": acc_subtle,
              "accent-fg": accent_fg, "focus": darken_until(brand[300], surface, MIN_UI, WHITE)})
    for name, seed in SEMANTIC_SEEDS.items():
        c[f"{name}-subtle"] = mix(seed, surface, .80)
        c[name] = darken_until(seed, c[f"{name}-subtle"], MIN_TEXT, WHITE)
    chart = [darken_until(x, surface, MIN_UI, WHITE) for x in [accent] + CHART_SEEDS[1:]]
    return c, neutral, brand, chart


@functools.lru_cache(maxsize=512)
def _build_cached(frozen: str, full: bool = False) -> str:
    return json.dumps(_build(json.loads(frozen), full))


def build(params: dict, full: bool = False) -> dict:
    """params → token model (same shape as tokens.build) + 'extra' variables + 'meta'."""
    p = P.normalize(params)
    return json.loads(_build_cached(json.dumps(p, sort_keys=True), full))


def _backdrop(c: dict, brand: dict, dark: bool) -> None:
    """backdrop=tint: tint the page background with the accent and keep muted text readable on it."""
    toward = WHITE if dark else INK
    c["bg"] = mix(c["bg"], brand[900], .35) if dark else mix(c["bg"], brand[100], .45)
    # text inks that can sit directly on the page (flat/transparent containers, dot/outline badges) stay readable on
    # the tinted page — gap found by axe-core in Phase 03.1 (atelier: accent badge text on the tinted page, 4.2:1)
    for k in ("fg-muted", "accent", "success", "warning", "danger", "info"):
        c[k] = darken_until(c[k], c["bg"], MIN_TEXT, toward)


def _nav(style: str, dark: bool, c: dict, neutral: dict) -> dict:
    """Navigation colours (hex). Every text/background pair is contrast-checked in _build."""
    if style in ("soft", "line"):
        n = {"bg": c["surface"], "fg": c["fg"], "muted": c["fg-muted"], "hover": c["surface-subtle"],
             "active-bg": c["accent-subtle"] if style == "soft" else c["surface"], "active-fg": c["accent"],
             "border": c["border"], "indicator": "transparent" if style == "soft" else c["accent"]}
    elif style == "contrast":
        bg = mix(c["bg"], "#000000", .5) if dark else c["fg"]
        ink = WHITE
        n = {"bg": bg, "fg": c["fg"] if dark else WHITE, "muted": darken_until(neutral[400] if dark else neutral[300], bg, MIN_TEXT, ink),
             "hover": mix(bg, WHITE, .08 if dark else .10), "active-bg": c["accent"], "active-fg": c["accent-fg"],
             "border": mix(bg, WHITE, .08) if dark else bg, "indicator": "transparent"}
    else:  # accent
        bg, fg = c["accent"], c["accent-fg"]
        n = {"bg": bg, "fg": fg, "muted": darken_until(mix(fg, bg, .3), bg, MIN_TEXT, fg), "hover": c["accent-hover"],
             "active-bg": c["surface"], "active-fg": c["accent"], "border": bg, "indicator": "transparent"}
    return n


def _build(p: dict, full: bool = False) -> dict:
    color, neutral, brand, chart = (_colors_dark if p["theme"] == "dark" else _colors_light)(NEUTRAL_SEEDS[p["neutral"]], p["accent"])
    if p["backdrop"] == "tint":
        _backdrop(color, brand, p["theme"] == "dark")
    nav = _nav(p["nav_style"], p["theme"] == "dark", color, neutral)
    b, f = p["font_size"], SPACING[p["spacing"]]
    row = ROW[p["density"]]
    r = RADIUS[p["radius"]]
    sh = SHADOW[p["theme"]][p["shadow"]]
    heading = FONTS[p["font"] if p["heading_font"] == "same" else p["heading_font"]]
    m = {"color": color, "neutral": neutral, "brand": brand, "chart": chart,
         "font": {"sans": FONTS[p["font"]], "mono": FONTS["mono"]},
         "type": {k: (b + d if k in ("xs", "sm", "md", "lg") else round(b * d), lh, w) for k, (d, lh, w) in TYPE_STEPS.items()},
         "weight": {"regular": 400, "medium": 500, "semibold": 600},
         "space": {str(k): round(k * f) for k in (0, 2, 4, 8, 12, 16, 20, 24, 32, 40, 48, 64)},
         "radius": {"sm": r[0], "md": r[1], "lg": r[2], "pill": 999},
         "size": {"row": row, "control": row, "toolbar": row + 8, "sidebar": 72 if p["nav"] == "rail" else 240,
                  "content-max": CONTENT_MAX[p["layout"]]},
         "shadow": {"sm": sh[0], "md": sh[1], "lg": sh[2]},
         "motion": {"fast": MOTION[p["motion"]][0], "base": MOTION[p["motion"]][1], "ease": "cubic-bezier(.2,0,0,1)"},
         "breakpoint": {"sm": 640, "md": 1024, "lg": 1280},
         "meta": {"density": p["density"], "radius": p["radius"], "motion": p["motion"], "accent": p["accent"], "params": p}}
    card, tbl, ch = CARD[p["card"]], TABLE[p["table"]], CHART[p["chart"]]
    m["extra"] = {"font-heading": _stack(heading), "color-scheme": p["theme"], "layout-nav": p["nav"],
                  "card-border-color": card[0], "card-shadow": card[1],
                  "table-rule": tbl[0], "table-stripe": tbl[1], "table-head-bg": tbl[2],
                  "chart-bar-radius": ch[0], "chart-grid-dash": ch[1], "chart-grid-opacity": ch[2], "chart-line-width": ch[3],
                  "icon-stroke": str(ICON[p["icon"]])}
    # Phase 03.1 structural style variables (appended so the Phase 03 variable order is unchanged)
    hd, bt, bd, bk = HEADING[p["heading"]], BUTTON[p["button"]], BADGE[p["badge"]], BACKDROP[p["backdrop"]]
    size = lambda v: v if isinstance(v, str) else f"{round(b * v)}px"  # noqa: E731
    m["extra"].update({
        "card-bg": card[2], "card-border-width": card[3], "card-pad-x": card[4], "card-radius": card[5],
        "layout": p["layout"],
        **{f"nav-{k}": v for k, v in nav.items()},
        "h1-size": size(hd[0]), "h1-weight": str(hd[1]), "h1-tracking": hd[2], "h1-transform": hd[3],
        "h2-size": size(hd[4]), "h2-weight": str(hd[5]), "h2-tracking": hd[6], "h2-transform": hd[7],
        "label-transform": hd[8], "label-tracking": hd[9], "kpi-size": size(hd[10]), "kpi-weight": str(hd[11]),
        "btn-radius": bt[0], "btn-border-width": bt[1], "btn-shadow": bt[2], "btn-transform": bt[3], "btn-tracking": bt[4],
        "btn-pad-x": bt[5], "btn-primary-bg": bt[6], "btn-primary-fg": bt[7], "btn-primary-border": bt[8],
        "btn-border-color": bt[9], "btn-primary-hover-bg": bt[10], "btn-primary-hover-fg": bt[11],
        "badge-bg": bd[0], "badge-border-width": bd[1], "badge-radius": bd[2], "badge-dot": bd[3], "badge-pad-x": bd[4],
        "badge-transform": bd[5], "badge-tracking": bd[6], "badge-weight": str(bd[7]),
        "backdrop-image": bk[0], "backdrop-size": bk[1]})
    # Phase 03.2: declarative parameters (css.mode map/value) need no engine code — appended in registry order.
    # Phase 08: a parameter with css.emitDefault=false is left out of the :root block while it has its default value,
    # so designs that never use it compile to exactly the same CSS as before (exported packages stay valid).
    # Scoped blocks and the affected-variable probe use full=True: a scope can re-declare the default explicitly.
    for k in P.ORDER:
        css = P.SPEC[k]["css"]
        if not full and css.get("emitDefault", True) is False and p[k] == P.SPEC[k]["default"]:
            continue
        if css["mode"] == "map":
            m["extra"].update({var: str(tbl[str(p[k])]) for var, tbl in css["vars"].items()})
        elif css["mode"] == "value":
            m["extra"].update({var: str(fmt).replace("{value}", str(p[k])) for var, fmt in css["vars"].items()})
    m["contrast"] = contrast_report(m) + [
        {"fg": f"nav-{a}", "bg": f"nav-{bg}", "ratio": round(contrast(nav[a], nav[bg]), 2), "min": MIN_TEXT,
         "pass": contrast(nav[a], nav[bg]) >= MIN_TEXT} for a, bg in (("fg", "bg"), ("muted", "bg"), ("active-fg", "active-bg"))]
    return m


def _stack(fonts):
    return ", ".join(f'"{x}"' if " " in x else x for x in fonts)


def css_vars(m: dict) -> dict:
    """Ordered {--name: value} for the :root block (Phase 02 variables first, then Phase 03 extras)."""
    root = tokens.to_css(m).split("}\n@media")[0]
    out = dict(re.findall(r"^\s*(--ade-[\w-]+): (.+);$", root, re.M))
    out.update({f"--ade-{k}": v for k, v in m["extra"].items()})
    return out


def resolve(config: dict, scope: str = "global") -> dict:
    """Effective params at a scope (global ← page|component overrides). Older configs are upgraded at read time."""
    config = P.upgrade(config)
    g = dict(config.get("global", {}))
    if scope == "global":
        return P.normalize(g)
    kind, _, name = scope.partition(":")
    over = config.get("pages" if kind == "page" else "components", {}).get(name, {})
    return P.normalize({**g, **over})


@functools.lru_cache(maxsize=64)
def _affected_cached(param: str, base_json: str) -> tuple:
    base = json.loads(base_json)
    ref = css_vars(build(base, full=True))
    probe = ["#0ca678", "#d6336c", "#1c7ed6"] if P.REGISTRY[param][0] == "hex" else list(P.REGISTRY[param][0])
    names = set()
    for v in probe:
        cur = css_vars(build({**base, param: v}, full=True))
        names |= {k for k in ref if cur.get(k) != ref[k]}
    return tuple(k for k in ref if k in names)


def affected_vars(param: str, base: dict) -> list[str]:
    """CSS variables a parameter controls (so a scoped override re-declares all of them, not just today's diff)."""
    return list(_affected_cached(param, json.dumps(P.normalize(base), sort_keys=True)))


def selector(scope: str) -> str:
    kind, _, name = scope.partition(":")
    return f'[data-{kind}="{name}"]'


def scopes(config: dict) -> list[str]:
    return ([f"page:{k}" for k in sorted(config.get("pages", {})) if config["pages"][k]] +
            [f"component:{k}" for k in sorted(config.get("components", {})) if config["components"][k]])


def _referencing(gvars: dict, names: set) -> set:
    """Variables whose value is var(--x) of a re-declared variable. A custom property resolves var() where it is
    declared (:root), so a scope must re-declare these too or they keep the global value (e.g. a page-scoped accent
    would not reach --ade-btn-primary-bg)."""
    out, grow = set(), True
    while grow:
        grow = False
        for n, v in gvars.items():
            if n not in names and n not in out and any(r in names or r in out for r in re.findall(r"var\((--ade-[\w-]+)", v)):
                out.add(n)
                grow = True
    return out


def compile(config: dict) -> dict:
    g = resolve(config)
    gm = build(g)
    gvars = css_vars(gm)
    contrast_rows = [dict(r, scope="global") for r in gm["contrast"]]
    blocks = []
    for sc in scopes(config):
        kind, _, name = sc.partition(":")
        over = config["pages" if kind == "page" else "components"][name]
        for k, v in over.items():
            if P.check_op({"scope": sc, "param": k, "value": v}):
                raise ValueError("; ".join(P.check_op({"scope": sc, "param": k, "value": v})))
        sm = build(resolve(config, sc), full=True)
        svars = css_vars(sm)
        names = {n for n in svars if any(n in affected_vars(k, g) for k in over)}
        names |= _referencing(gvars, names)
        blocks.append((sc, {n: svars[n] for n in svars if n in names}))
        contrast_rows += [dict(r, scope=sc) for r in sm["contrast"]]
    for sc in ["global"] + scopes(config):
        if (bad := P.check_compat(resolve(config, sc))):
            raise ValueError(f"{sc}: " + "; ".join(bad))
    failed = [r for r in contrast_rows if not r["pass"]]
    if failed:
        raise ValueError(f"contrast hard constraint failed: {failed[:3]}")
    L = ["/* Generated by ADE (theme compiler). Do not edit by hand: change the design config and recompile. */",
         f"/* template: {config.get('template', '-')} */", ":root {"]
    L += [f"  {k}: {v};" for k, v in gvars.items()]
    L += ["}", "@media (prefers-reduced-motion: reduce) {", "  :root { --ade-duration-fast: 0ms; --ade-duration-base: 0ms; }", "}"]
    for sc, vs in blocks:
        L += [f"/* scope {sc} */", f"{selector(sc)} {{"] + [f"  {k}: {v};" for k, v in vs.items()] + ["}"]
    css = "\n".join(L) + "\n"
    dtcg = tokens.to_dtcg(gm)
    dtcg["extra"] = {k: {"$type": "string", "$value": v} for k, v in gm["extra"].items()}
    dtcg["$extensions"] = {"ade.scopes": {sc: {"selector": selector(sc), "variables": vs} for sc, vs in blocks},
                           "ade.params": g}
    return {"model": gm, "params": g, "css": css, "dtcg": dtcg, "contrast": contrast_rows, "scoped": dict(blocks)}


_load_tables()
P.on_change(_load_tables)
