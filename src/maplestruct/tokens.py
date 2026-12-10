"""Generate a design-system model from a design brief + effective preferences.

One in-memory model → DTCG tokens (2025.10 format: colour objects, dimension objects), CSS custom
properties, and a contrast report. This is NOT a general DTCG converter (deferred; Style Dictionary
is the planned converter). Accessibility minimums are hard constraints applied after preferences.
"""
from __future__ import annotations

from .color import components, contrast, darken_until, hex_to_rgb, mix

WHITE, INK = "#ffffff", "#0b0f19"
MIN_TEXT, MIN_UI = 4.5, 3.0  # WCAG 2.2 SC 1.4.3 (normal text) / SC 1.4.11 (non-text UI)
SEMANTIC_SEEDS = {"success": "#1f9d55", "warning": "#c27803", "danger": "#d64545", "info": "#2f6fdb"}
CHART_SEEDS = ["#3b5bdb", "#0ca678", "#e67700", "#ae3ec9", "#1098ad"]


def _scale(base: str) -> dict:
    """11-step tint/shade scale 50..950 around a base colour (500)."""
    stops = {50: .94, 100: .86, 200: .72, 300: .52, 400: .26}
    s = {k: mix(base, WHITE, t) for k, t in stops.items()}
    s[500] = base
    for k, t in {600: .16, 700: .32, 800: .48, 900: .62, 950: .74}.items():
        s[k] = mix(base, INK, t)
    return s


def build(brief: dict, prefs: dict) -> dict:
    accent = prefs.get("accent_hex") or brief.get("brand", {}).get("primary_hex", "#3b5bdb")
    hex_to_rgb(accent)  # validate
    neutral_seed = mix("#64748b", accent, 0.08)  # slate, faintly tinted toward the accent
    neutral, brand = _scale(neutral_seed), _scale(accent)
    density = prefs.get("density", brief.get("density", "comfortable"))
    radius_pref = prefs.get("radius", "small")
    motion = prefs.get("motion", "standard")

    bg, surface, subtle = mix(neutral[50], WHITE, .5), WHITE, neutral[50]
    color = {
        "bg": bg, "surface": surface, "surface-subtle": subtle, "surface-sunken": neutral[100],
        "border": neutral[200], "border-strong": neutral[300],
        "fg": neutral[950],
        "fg-muted": darken_until(neutral[500], subtle, MIN_TEXT, INK),
        "fg-subtle": darken_until(neutral[400], surface, MIN_UI, INK),
        "accent": darken_until(brand[500], surface, MIN_TEXT, INK),
        "accent-hover": None, "accent-subtle": brand[50], "accent-fg": WHITE,
        "focus": darken_until(brand[400], surface, MIN_UI, INK),
    }
    color["accent"] = darken_until(color["accent"], color["accent-subtle"], MIN_TEXT, INK)  # selected nav / events (Phase 03)
    color["accent-hover"] = mix(color["accent"], INK, .15)
    for name, seed in SEMANTIC_SEEDS.items():
        # Darken against the (darker) subtle badge background: passing there implies passing on white surfaces.
        color[f"{name}-subtle"] = mix(seed, WHITE, .9)
        color[name] = darken_until(seed, color[f"{name}-subtle"], MIN_TEXT, INK)
    chart = [darken_until(c, surface, MIN_UI, INK) for c in CHART_SEEDS]

    row = {"compact": 32, "comfortable": 40}[density]  # cf. research REF-CARBON-TABLE (sm 32 / md 40)
    radius = {"none": (0, 0, 0), "small": (4, 6, 8), "medium": (6, 10, 14)}[radius_pref]
    model = {
        "color": color, "neutral": neutral, "brand": brand, "chart": chart,
        "font": {"sans": ["Segoe UI", "system-ui", "-apple-system", "Roboto", "Helvetica Neue", "Arial", "sans-serif"],
                 "mono": ["Cascadia Code", "SFMono-Regular", "Consolas", "Menlo", "monospace"]},
        # rem-based scale, unitless line-heights on a 4px rhythm (cf. REF-PRIMER-TYPE); values are MapleStruct's own
        "type": {"xs": (12, 1.333, 400), "sm": (13, 1.385, 400), "md": (14, 1.429, 400), "lg": (16, 1.5, 500),
                 "xl": (20, 1.4, 600), "2xl": (24, 1.333, 600), "3xl": (32, 1.25, 600)},
        "weight": {"regular": 400, "medium": 500, "semibold": 600},
        "space": {str(k): k for k in (0, 2, 4, 8, 12, 16, 20, 24, 32, 40, 48, 64)},
        "radius": {"sm": radius[0], "md": radius[1], "lg": radius[2], "pill": 999},
        "size": {"row": row, "control": row, "toolbar": row + 8, "sidebar": 240, "content-max": 1280},
        "shadow": {"sm": "0 1px 2px rgba(11,15,25,.06)", "md": "0 4px 12px rgba(11,15,25,.08)",
                   "lg": "0 12px 32px rgba(11,15,25,.12)"},
        "motion": {"fast": 0 if motion == "reduced" else 120, "base": 0 if motion == "reduced" else 200,
                   "ease": "cubic-bezier(.2,0,0,1)"},
        "breakpoint": {"sm": 640, "md": 1024, "lg": 1280},
        "meta": {"density": density, "radius": radius_pref, "motion": motion, "accent": accent},
    }
    model["contrast"] = contrast_report(model)
    return model


def contrast_report(m: dict) -> list[dict]:
    c = m["color"]
    pairs = [("fg", "bg", MIN_TEXT), ("fg", "surface", MIN_TEXT), ("fg-muted", "surface", MIN_TEXT),
             ("fg-muted", "surface-subtle", MIN_TEXT), ("accent", "surface", MIN_TEXT), ("accent-fg", "accent", MIN_TEXT),
             ("fg-subtle", "surface", MIN_UI), ("focus", "surface", MIN_UI), ("border-strong", "surface", 1.0),
             ("accent", "accent-subtle", MIN_TEXT), ("fg-muted", "bg", MIN_TEXT)]  # last two added Phase 03
    pairs += [(n, "surface", MIN_TEXT) for n in SEMANTIC_SEEDS] + [(n, f"{n}-subtle", MIN_TEXT) for n in SEMANTIC_SEEDS]
    # Phase 03.1: accent/status text can sit directly on the page background (flat cards, dot/outline badges)
    pairs += [("accent", "bg", MIN_TEXT)] + [(n, "bg", MIN_TEXT) for n in SEMANTIC_SEEDS]
    out = [{"fg": a, "bg": b, "ratio": round(contrast(c[a], c[b]), 2), "min": t, "pass": contrast(c[a], c[b]) >= t}
           for a, b, t in pairs]
    out += [{"fg": f"chart-{i + 1}", "bg": "surface", "ratio": round(contrast(h, c["surface"]), 2), "min": MIN_UI,
             "pass": contrast(h, c["surface"]) >= MIN_UI} for i, h in enumerate(m["chart"])]
    return out


# ---------------- emitters (same model → two formats) ----------------
def _px(v):
    return {"value": v, "unit": "px"}


def _col(h):
    return {"colorSpace": "srgb", "components": components(h), "hex": h}


def to_dtcg(m: dict) -> dict:
    t = {"color": {k: {"$type": "color", "$value": _col(v)} for k, v in m["color"].items()},
         "palette": {"neutral": {str(k): {"$type": "color", "$value": _col(v)} for k, v in m["neutral"].items()},
                     "brand": {str(k): {"$type": "color", "$value": _col(v)} for k, v in m["brand"].items()}},
         "chart": {str(i + 1): {"$type": "color", "$value": _col(v)} for i, v in enumerate(m["chart"])},
         "font": {"family": {k: {"$type": "fontFamily", "$value": v} for k, v in m["font"].items()},
                  "weight": {k: {"$type": "fontWeight", "$value": v} for k, v in m["weight"].items()},
                  "size": {k: {"$type": "dimension", "$value": {"value": s / 16, "unit": "rem"}} for k, (s, _, _) in m["type"].items()},
                  "line-height": {k: {"$type": "number", "$value": lh} for k, (_, lh, _) in m["type"].items()}},
         "space": {k: {"$type": "dimension", "$value": _px(v)} for k, v in m["space"].items()},
         "radius": {k: {"$type": "dimension", "$value": _px(v)} for k, v in m["radius"].items()},
         "size": {k: {"$type": "dimension", "$value": _px(v)} for k, v in m["size"].items()},
         "duration": {k: {"$type": "duration", "$value": {"value": m["motion"][k], "unit": "ms"}} for k in ("fast", "base")},
         "easing": {"standard": {"$type": "cubicBezier", "$value": [0.2, 0, 0, 1]}}}
    t["$description"] = "Generated by ADE design core (ade.design-package/0.1). Semantic names under color.*; raw scales under palette.*."
    return t


def to_css(m: dict) -> str:
    L = ["/* Generated by ADE design core. Do not edit by hand; regenerate from design/brief.json + preferences. */", ":root {"]
    for k, v in m["color"].items():
        L.append(f"  --ade-color-{k}: {v};")
    for k, v in m["neutral"].items():
        L.append(f"  --ade-neutral-{k}: {v};")
    for i, v in enumerate(m["chart"]):
        L.append(f"  --ade-chart-{i + 1}: {v};")
    L.append(f"  --ade-font-sans: {', '.join(repr(f) if ' ' in f else f for f in m['font']['sans'])};".replace("'", '"'))
    L.append(f"  --ade-font-mono: {', '.join(repr(f) if ' ' in f else f for f in m['font']['mono'])};".replace("'", '"'))
    for k, (s, lh, w) in m["type"].items():
        L += [f"  --ade-text-{k}: {s / 16:g}rem;", f"  --ade-leading-{k}: {lh};", f"  --ade-weight-{k}: {w};"]
    for k, v in m["weight"].items():
        L.append(f"  --ade-weight-{k}: {v};")
    for k, v in m["space"].items():
        L.append(f"  --ade-space-{k}: {v}px;")
    for k, v in m["radius"].items():
        L.append(f"  --ade-radius-{k}: {v}px;")
    for k, v in m["size"].items():
        L.append(f"  --ade-size-{k}: {v}px;")
    for k, v in m["shadow"].items():
        L.append(f"  --ade-shadow-{k}: {v};")
    L += [f"  --ade-duration-fast: {m['motion']['fast']}ms;", f"  --ade-duration-base: {m['motion']['base']}ms;",
          f"  --ade-ease: {m['motion']['ease']};", "}",
          "@media (prefers-reduced-motion: reduce) {", "  :root { --ade-duration-fast: 0ms; --ade-duration-base: 0ms; }", "}", ""]
    return "\n".join(L)
