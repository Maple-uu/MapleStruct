"""OpenDesign design-package adapter (Phase 03.1) — file contract only: no OpenDesign install, daemon, account or model.

export: MapleStruct design-system directory (tokens.css with --ade-* variables, DESIGN.md, design-config.json)
        → `<dest>/<id>/` laid out as an OpenDesign "design system project" (schema od-design-system-project/v1):
          manifest.json, DESIGN.md (OpenDesign-discoverable header + colour bullets, then MapleStruct's DESIGN.md verbatim),
          tokens.css (OpenDesign variable names such as --bg/--fg/--accent/--radius-md, values from MapleStruct), USAGE.md,
          source/evidence.md, source/ade-tokens.css (the original MapleStruct token file, unchanged).
        design-tokens.json / tailwind-v4.css / components.html are *not* written: OpenDesign derives those from its own
        TOKEN_SCHEMA contract, which MapleStruct does not claim to satisfy.
import: OpenDesign package folder (manifest.json optional; DESIGN.md + tokens.css) → MapleStruct template candidate
        (ade.template/0.1, origin "opendesign-import"), parameters mapped from tokens.css and the DESIGN.md category.
Compatibility is verified with OpenDesign's own validator and discovery functions (`tools/js/od_check.mjs`).
"""
from __future__ import annotations

import datetime
import json
import pathlib
import re

from . import params as P
from .capture import font_class

SCHEMA = "od-design-system-project/v1"
# OpenDesign token name → MapleStruct variable (first that exists wins)
OD_FROM_ADE = [
    ("--bg", ["--ade-color-bg"]), ("--surface", ["--ade-color-surface"]), ("--surface-warm", ["--ade-color-surface-subtle"]),
    ("--fg", ["--ade-color-fg"]), ("--fg-2", ["--ade-color-fg-muted"]), ("--muted", ["--ade-color-fg-subtle", "--ade-color-fg-muted"]),
    ("--meta", ["--ade-color-accent"]), ("--border", ["--ade-color-border"]), ("--border-soft", ["--ade-color-surface-sunken"]),
    ("--accent", ["--ade-color-accent"]), ("--accent-on", ["--ade-color-accent-fg"]), ("--accent-hover", ["--ade-color-accent-hover"]),
    ("--success", ["--ade-color-success"]), ("--warn", ["--ade-color-warning"]), ("--danger", ["--ade-color-danger"]),
    ("--font-display", ["--ade-font-heading", "--ade-font-sans"]), ("--font-body", ["--ade-font-sans"]), ("--font-mono", ["--ade-font-mono"]),
    ("--text-xs", ["--ade-text-xs"]), ("--text-sm", ["--ade-text-sm"]), ("--text-base", ["--ade-text-md"]), ("--text-lg", ["--ade-text-lg"]),
    ("--text-xl", ["--ade-text-xl"]), ("--text-2xl", ["--ade-text-2xl"]), ("--text-3xl", ["--ade-text-3xl"]),
    ("--space-1", ["--ade-space-4"]), ("--space-2", ["--ade-space-8"]), ("--space-3", ["--ade-space-12"]), ("--space-4", ["--ade-space-16"]),
    ("--space-5", ["--ade-space-20"]), ("--space-6", ["--ade-space-24"]), ("--space-8", ["--ade-space-32"]), ("--space-12", ["--ade-space-48"]),
    ("--radius-sm", ["--ade-radius-sm"]), ("--radius-md", ["--ade-radius-md"]), ("--radius-lg", ["--ade-radius-lg"]), ("--radius-pill", ["--ade-radius-pill"]),
    ("--elev-raised", ["--ade-shadow-md"]), ("--container-max", ["--ade-size-content-max"]),
]


def css_vars(text: str) -> dict[str, str]:
    """First declaration of each custom property in the first :root block (later scoped overrides are ignored)."""
    m = re.search(r":root\s*\{(.*?)\}", text, re.S)
    out: dict[str, str] = {}
    for name, val in re.findall(r"(--[a-zA-Z0-9-]+)\s*:\s*([^;]+);", m.group(1) if m else text):
        out.setdefault(name, val.strip())
    return out


def _slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-") or "maplestruct-design"


def export(ds_dir, dest_root, pkg_id: str | None = None, name: str | None = None, category: str = "MapleStruct Export") -> dict:
    ds = pathlib.Path(ds_dir)
    tokens_text = (ds / "tokens.css").read_text(encoding="utf-8-sig")
    ade = css_vars(tokens_text)
    cfg = json.loads((ds / "design-config.json").read_text(encoding="utf-8-sig")) if (ds / "design-config.json").exists() else {}
    design_md = (ds / "DESIGN.md").read_text(encoding="utf-8-sig") if (ds / "DESIGN.md").exists() else ""
    name = name or (re.search(r"^#\s+(.+)$", design_md, re.M).group(1).strip() if re.search(r"^#\s+(.+)$", design_md, re.M) else "MapleStruct design")
    pkg_id = _slug(pkg_id or name)
    out = pathlib.Path(dest_root) / pkg_id
    (out / "source").mkdir(parents=True, exist_ok=True)
    od, missing = {}, []
    for od_name, candidates in OD_FROM_ADE:
        v = next((ade[c] for c in candidates if c in ade), None)
        if v is None:
            missing.append(od_name)
        else:
            od[od_name] = v
    lines = [f"/* {pkg_id}/tokens.css — exported by MapleStruct (`maplestruct design export-opendesign`).",
             " * OpenDesign variable names; values come from MapleStruct's approved design. The original MapleStruct tokens are in",
             " * source/ade-tokens.css. Accessibility: MapleStruct's build gate checked WCAG 2.2 AA contrast for these values. */", "", ":root {"]
    lines += [f"  {k}: {v};" for k, v in od.items()] + ["}", ""]
    (out / "tokens.css").write_text("\n".join(lines), encoding="utf-8")
    (out / "source" / "ade-tokens.css").write_text(tokens_text, encoding="utf-8")
    version = cfg.get("versionId", "unversioned")
    confirmed = cfg.get("userConfirmed")
    summary = (f"Design system exported from MapleStruct (version {version}, "
               f"{'user-confirmed' if confirmed else 'NOT user-confirmed'}). Tokens checked for WCAG 2.2 AA contrast by MapleStruct.")
    colour_rows = [("Background", "--bg"), ("Surface", "--surface"), ("Text", "--fg"), ("Muted text", "--fg-2"), ("Border", "--border"),
                   ("Primary", "--accent"), ("Success", "--success"), ("Warning", "--warn"), ("Danger", "--danger")]
    head = [f"# {name}", "", f"> Category: {category}", "> Surface: web", "", summary, "", "## Color", ""]
    head += [f"- **{label}:** `{od[var]}`" for label, var in colour_rows if var in od and re.fullmatch(r"#[0-9a-fA-F]{3,8}", od[var])]
    head += ["", "## MapleStruct design specification", "", "The section below is MapleStruct's DESIGN.md, unchanged.", ""]
    body = re.sub(r"^#\s+.+$", lambda m: "#" + m.group(0), design_md, count=1, flags=re.M)  # demote MapleStruct's H1
    (out / "DESIGN.md").write_text("\n".join(head) + "\n" + body, encoding="utf-8")
    (out / "USAGE.md").write_text(
        f"# Using {name}\n\n1. Link `tokens.css`; build components only with its variables.\n"
        "2. Read `DESIGN.md` for layout, component and accessibility rules (the MapleStruct section is normative).\n"
        "3. Do not change colours without re-running MapleStruct's contrast gate (`python scripts/maplestruct.py design build`).\n", encoding="utf-8")
    (out / "source" / "evidence.md").write_text(
        f"# Evidence\n\n- Exported {datetime.date.today().isoformat()} from MapleStruct design-system `{ds.as_posix()}` (version {version}).\n"
        f"- userConfirmed: {confirmed}\n- Research sources: see MapleStruct RESEARCH_REPORT.md (reference-only; nothing copied).\n", encoding="utf-8")
    manifest = {"schemaVersion": SCHEMA, "id": pkg_id, "name": name, "category": category, "description": summary,
                "source": {"type": "bundled", "origin": f"MapleStruct export ({version})"},
                "files": {"design": "DESIGN.md", "tokens": "tokens.css"}, "usage": "USAGE.md", "importMode": "normalized",
                "craft": {"applies": [], "suggested": ["accessibility-baseline"], "exemptions": []},
                "sourceFiles": {"evidence": "source/evidence.md", "tokens": "source/ade-tokens.css"}}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return {"package": str(out), "id": pkg_id, "tokensMapped": len(od), "tokensMissing": missing}


def _px(v: str | None) -> float | None:
    if not v:
        return None
    m = re.match(r"\s*([\d.]+)(px|rem)?", v)
    if not m:
        return None
    return float(m.group(1)) * (16 if m.group(2) == "rem" else 1)


def _hex(v: str | None) -> str | None:
    if not v:
        return None
    m = re.fullmatch(r"#([0-9a-fA-F]{6})", v.strip())
    return "#" + m.group(1).lower() if m else None


def _lum(h: str) -> float:
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))
    f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4  # noqa: E731
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


LAYOUT_BY_CATEGORY = [(r"layout|bento|grid", "bento"), (r"editorial|publication|magazine|content", "editorial"),
                      (r"data|dashboard|developer|enterprise|corporate|professional", "panels"), (r"minimal|mono", "stack")]


def to_params(tokens: dict, design_md: str, category: str) -> dict:
    p: dict = {}
    bg, acc = _hex(tokens.get("--bg")), _hex(tokens.get("--accent"))
    if bg:
        p["theme"] = "dark" if _lum(bg) < 0.2 else "light"
    if acc:
        p["accent"] = acc
    if tokens.get("--font-body"):
        p["font"] = font_class(tokens["--font-body"].split(",")[0].strip("'\" "))
    if tokens.get("--font-display"):
        h = font_class(tokens["--font-display"].split(",")[0].strip("'\" "))
        if h != p.get("font"):
            p["heading_font"] = h
    r = _px(tokens.get("--radius-md"))
    if r is not None:
        p["radius"] = "none" if r <= 1 else "small" if r <= 6 else "medium" if r <= 12 else "large"
    elev = tokens.get("--elev-raised", "")
    p["shadow"] = "none" if elev in ("", "none") else "elevated" if re.search(r"\b(2\d|3\d|4\d|5\d)px", elev) else "subtle"
    base = _px(tokens.get("--text-base"))
    if base:
        p["font_size"] = min((13, 14, 15, 16), key=lambda x: abs(x - base))
    s4 = _px(tokens.get("--space-4"))
    if s4:
        p["spacing"] = "tight" if s4 < 14 else "airy" if s4 > 20 else "normal"
    text = (category + " " + design_md[:1500]).lower()
    for pat, lay in LAYOUT_BY_CATEGORY:
        if re.search(pat, text):
            p["layout"] = lay
            break
    if re.search(r"brutal", text):
        p.update({"card": "brutal", "button": "block", "radius": "none"})
    elif p.get("shadow") == "none":
        p["card"] = "outline"
    return {k: v for k, v in p.items() if k in P.REGISTRY}


def import_package(pkg_dir) -> dict:
    d = pathlib.Path(pkg_dir)
    manifest = json.loads((d / "manifest.json").read_text(encoding="utf-8-sig")) if (d / "manifest.json").exists() else {}
    design_md = (d / "DESIGN.md").read_text(encoding="utf-8-sig")
    tokens = css_vars((d / "tokens.css").read_text(encoding="utf-8-sig")) if (d / "tokens.css").exists() else {}
    title = manifest.get("name") or (re.search(r"^#\s+(.+)$", design_md, re.M) or [None, d.name])[1]
    title = re.sub(r"^Design System (Inspired by|for)\s+", "", title).strip()
    cat_m = re.search(r"^>\s*Category:\s*(.+?)\s*$", design_md, re.M | re.I)
    category = manifest.get("category") or (cat_m.group(1) if cat_m else "Uncategorized")
    prm = to_params(tokens, design_md, category)
    brand_like = bool(re.search(r"inspired by", design_md[:400], re.I))
    tid = "od-" + _slug(manifest.get("id") or d.name)
    return {"templateId": tid, "name": f"{title} (OpenDesign import)", "version": "0.1.0",
            "origin": f"opendesign-import ({manifest.get('schemaVersion', 'DESIGN.md-only')})",
            "summary": (manifest.get("description") or f"Imported from OpenDesign package '{d.name}' ({category}).")[:240],
            "suitableFor": {"purposes": ["internal-operations", "daily-use"], "audiences": ["staff", "admins"],
                            "modules": ["dashboard", "data-table", "form", "calendar", "data-visualization"]},
            "params": prm,
            "layout": f"Mapped from OpenDesign category '{category}' → MapleStruct layout '{prm.get('layout', 'cards (default)')}'.",
            "components": "MapleStruct components with tokens mapped from the package's tokens.css (radius, elevation, type, colour).",
            "references": [], "strengths": ["Reuses a curated OpenDesign package as a starting point"],
            "limitations": ["Only token-level properties are mapped; OpenDesign component fixtures are not imported",
                            "Category → layout mapping is a heuristic"] + (["Package is a brand-inspired style: reference only, do not ship brand look-alikes"] if brand_like else []),
            "license": "OpenDesign package files: Apache-2.0 (OpenDesign repository); third-party brand names/looks are not licensed — reference only.",
            "schema": "ade.template/0.1", "provenance": {"source": "opendesign", "sourceType": "design-system-package", "package": d.name, "category": category,
                                                       "tokensRead": sorted(k for k in tokens if k in dict(OD_FROM_ADE))}}
