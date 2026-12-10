"""UI UX Pro Max adapter (Phase 03.1): reuse its curated dataset as a *candidate-rule source*, never as authority.

Integration shape (Reuse before Build): MapleStruct calls the reviewed, vendored Python scripts of ui-ux-pro-max-cli 2.15.0
(`third_party/vendor/ui-ux-pro-max/<version>/scripts/search.py`, MIT, standard library only, no network, no writes
unless --persist, which MapleStruct never passes) in a subprocess with `-E -s` (ignore PYTHON* env vars and user site) and an
empty temporary working directory. The installer CLI (`uipro init`) is not run: it can download release archives from
GitHub (`--legacy`) and writes into agent skill folders; MapleStruct does not need either.

Output conversion (all MapleStruct's own wording):
  research card  evidenceType "tool_dataset" (reference), one per query, with observations and derived rules
  rules          from the `ux` domain rows matching the brief's modules (Do / Don't → one rule)
  template       mapped onto the MapleStruct parameter registry; Google Fonts suggestions become a *system* font class
                 (MapleStruct ships no third-party fonts), colours must still pass MapleStruct's WCAG contrast gate
"""
from __future__ import annotations

import json
import pathlib
import re
import subprocess
import sys
import tempfile

from . import params as P
from .capture import font_class

ROOT = pathlib.Path(__file__).resolve().parents[2]
VENDOR = ROOT / "third_party" / "vendor" / "ui-ux-pro-max"
SOURCE_URL = "https://github.com/nextlevelbuilder/ui-ux-pro-max-skill"
MODULE_QUERIES = {"data-table": "table sorting filter bulk actions pagination", "form": "form validation error label input",
                  "dashboard": "dashboard kpi layout hierarchy", "calendar": "calendar date picker schedule",
                  "data-visualization": "chart axis legend color accessible"}
# style keyword → MapleStruct structural parameters (first match wins per parameter)
STYLE_HINTS = [
    (r"brutal", {"card": "brutal", "button": "block", "radius": "none", "heading": "heavy", "badge": "tag"}),
    (r"bento", {"layout": "bento", "radius": "large"}),
    (r"swiss|international|grid system|modular", {"layout": "panels", "card": "outline", "radius": "none", "heading": "heavy"}),
    (r"editorial|magazine|serif|academic", {"layout": "editorial", "card": "flat", "heading": "display"}),
    (r"glass|frosted", {"card": "floating", "backdrop": "glow", "radius": "large"}),
    (r"neumorph|soft ui", {"card": "floating", "radius": "large", "shadow": "elevated"}),
    (r"minimal|clean|flat", {"card": "outline", "shadow": "none"}),
    (r"dark|neon|cyber|terminal", {"theme": "dark"}),
    (r"dashboard|data-dense|enterprise", {"layout": "panels", "density": "compact"}),
]


def find(version: str | None = None) -> pathlib.Path | None:
    vs = sorted(VENDOR.glob("*/scripts/search.py")) if VENDOR.exists() else []
    if version:
        vs = [v for v in vs if v.parts[-3] == version]
    return vs[-1] if vs else None


def available() -> tuple[bool, str]:
    s = find()
    return (True, str(s.parents[1].name)) if s else (False, "UI UX Pro Max is an optional dataset and is not installed")


def _run(args: list[str], timeout=120) -> dict:
    script = find()
    if not script:
        raise RuntimeError("UI UX Pro Max not available")
    with tempfile.TemporaryDirectory(prefix="ade-uupm-") as cwd:
        p = subprocess.run([sys.executable, "-E", "-s", str(script), *args, "--json"], cwd=cwd, capture_output=True,
                           text=True, encoding="utf-8", timeout=timeout)
    if p.returncode != 0:
        raise RuntimeError(f"uupm exited {p.returncode}: {p.stderr[-400:]}")
    return json.loads(p.stdout)


def design_system(query: str, density: int | None = None) -> dict:
    args = [query, "--design-system"] + (["--density", str(density)] if density else [])
    return _run(args)["design_system"]


def ux(query: str, n: int = 4) -> list[dict]:
    return _run([query, "--domain", "ux", "-n", str(n)]).get("results", [])


def brief_query(brief: dict) -> str:
    kw = " ".join(brief.get("style", {}).get("keywords", []))
    return " ".join(x for x in [brief.get("productType", "").replace("-", " "), " ".join(brief.get("modules", [])),
                                re.sub(r"[^a-zA-Z ]", " ", kw)] if x)[:300]


def to_params(ds: dict, brief: dict | None = None) -> dict:
    p: dict = {}
    style_text = " ".join(str(ds.get("style", {}).get(k, "")) for k in ("id", "name", "keywords", "effects")).lower()
    for pat, hint in STYLE_HINTS:
        if re.search(pat, style_text):
            for k, v in hint.items():
                p.setdefault(k, v)
    col = ds.get("colors", {})
    if re.fullmatch(r"#[0-9a-fA-F]{6}", col.get("primary", "")):
        p["accent"] = col["primary"].lower()
    bg = col.get("background", "")
    if re.fullmatch(r"#[0-9a-fA-F]{6}", bg):
        r, g, b = (int(bg[i:i + 2], 16) for i in (1, 3, 5))
        if (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255 < 0.25:
            p["theme"] = "dark"
    typ = ds.get("typography", {})
    if typ.get("body"):
        p["font"] = font_class(typ["body"])
    if typ.get("heading"):
        h = font_class(typ["heading"])
        if h != p.get("font"):
            p["heading_font"] = h
    dial = (ds.get("dials") or {}).get("density")
    if dial:
        p["density"] = "compact" if dial >= 7 else "spacious" if dial <= 3 else "comfortable"
    return {k: v for k, v in p.items() if k in P.REGISTRY}


def card(query: str, ds: dict, ux_rows: dict[str, list[dict]], ref_id: str, accessed: str, version: str) -> dict:
    st, col, typ = ds.get("style", {}), ds.get("colors", {}), ds.get("typography", {})
    obs = [f"Dataset category for the query: {ds.get('category')}; recommended page pattern '{ds.get('pattern', {}).get('name')}'",
           f"Style suggestion: {st.get('name')} ({st.get('keywords', '')[:120]})",
           f"Palette suggestion: primary {col.get('primary')}, background {col.get('background')}, text {col.get('foreground')}, accent/CTA {col.get('cta') or col.get('accent')}",
           f"Type pairing suggestion: {typ.get('heading')} / {typ.get('body')} (web fonts; ADE maps these to system font classes "
           f"{font_class(typ.get('heading', ''))} / {font_class(typ.get('body', ''))} and ships no font files)",
           f"Anti-patterns listed: {ds.get('anti_patterns')}",
           f"Accessibility note from the style row: {st.get('accessibility')}"]
    rules, i = [], 1
    for module, rows in ux_rows.items():
        for row in rows:
            do, dont = (row.get("Do") or "").strip(), (row.get("Don't") or "").strip()
            if not do:
                continue
            rules.append({"ruleId": f"R-UUPM-{i:02d}", "text": f"[{module}] {row.get('Issue')}: {do}" + (f" — avoid: {dont}" if dont else ""),
                          "severity": row.get("Severity")})
            i += 1
    return {"refId": ref_id, "url": SOURCE_URL, "title": f"UI UX Pro Max {version} dataset — '{query[:60]}'", "accessedAt": accessed,
            "evidenceType": "tool_dataset", "sourceType": "tool-dataset", "retrievedBy": f"maplestruct design uupm (vendored search.py {version}, offline BM25)",
            "modules": sorted(ux_rows), "observations": obs, "derivedRules": rules,
            "license": "MIT (ui-ux-pro-max-cli package metadata); dataset rows are suggestions — font/icon/brand rights checked separately",
            "usage": "reference", "notes": "Machine-curated dataset, not observed practice; ADE treats it as candidate evidence (lower weight than measured pages)."}


def research(brief: dict, ref_id: str, accessed: str, density: int | None = None) -> dict:
    q = brief_query(brief)
    ds = design_system(q, density)
    ux_rows = {m: ux(MODULE_QUERIES[m], 3) for m in brief.get("modules", []) if m in MODULE_QUERIES}
    version = find().parents[1].name
    return {"query": q, "designSystem": ds, "card": card(q, ds, ux_rows, ref_id, accessed, version), "params": to_params(ds, brief)}
