"""Structured page layout, decorations and sketches (Phase 08.1).

A layout is part of the design config (key ``layout``), so it is versioned, proposed, locked and approved exactly like
design parameters. It never stores absolute positions for business components: every mapped component lives in a
container (grid of 12 columns, horizontal row or vertical stack) with an order, a column span per device, optional
min/max width, alignment and visibility. Decorations are the only free-positioned elements; they are placed in
percent of an anchor component (so they scale with it), are drawn behind content by default and never receive
pointer events.

Security: decorations are data, not markup. Path data is checked against the SVG path grammar, colours against hex
or design-token names, numbers against bounds. Imported SVG text is parsed with an element/attribute allow-list and
converted to the same data; scripts, event handlers, links, styles, foreign content and entity declarations are
refused. The site renders decorations with createElementNS/setAttribute only.
"""
from __future__ import annotations

import copy
import math
import re
import xml.etree.ElementTree as ET

SCHEMA = "ade.layout/0.1"
SKETCH_SCHEMA = "ade.sketch/0.1"
DEVICES = ("desktop", "tablet", "mobile")
BREAKPOINTS = {"tablet": 1023, "mobile": 639}          # max-width media queries (the site's own breakpoints); desktop is the base
CONTAINER_TYPES = ("grid", "row", "stack")             # 12-column grid, horizontal stack (flex row), vertical stack
ALIGN = ("stretch", "start", "center", "end")
COLUMNS = 12
ID_RE = re.compile(r"^[a-z][a-z0-9-]{0,30}(\.[a-z0-9][a-z0-9-]{0,30}){0,3}$")
TOKENS = ("accent", "accent-subtle", "fg", "fg-muted", "fg-subtle", "border", "border-strong", "surface", "surface-subtle",
          "success", "warning", "danger", "info", "chart-1", "chart-2", "chart-3", "chart-4", "chart-5")
HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
_NUM = r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?"
PATH_RE = re.compile(r"^(?:[MmLlHhVvCcSsQqTtAaZz]|" + _NUM + r"|[\s,])*$")
TRANSFORM_RE = re.compile(r"^(?:\s*(?:translate|scale|rotate|matrix|skewX|skewY)\(\s*(?:" + _NUM + r"[\s,]*){1,6}\)\s*)*$")
MAX_PATH = 20000
MAX_DECORATIONS = 40


class LayoutError(ValueError):
    pass


# ---------------------------------------------------------------------------------------------------------------
# Component manifest of the MapleStruct preview site. The site tags these elements with data-ade-id (app.js); the ids are
# semantic (page.component), never DOM positions. Pages without an entry are preview-only ("not mapped").
# ---------------------------------------------------------------------------------------------------------------
_CARD = ["order", "span", "minWidth", "maxWidth", "minHeight", "align", "hidden", "locked"]
_PROTECTED = ["content", "data binding", "behaviour", "accessible name"]


def _node(kind, label, parent, scope=None, container=None):
    return {"kind": kind, "label": label, "parent": parent, "scope": scope, "container": container,
            "editable": _CARD + (["type", "gap", "columns"] if container else []), "protected": list(_PROTECTED)}


MANIFEST = {
    "schema": "ade.site-manifest/0.1", "site": "ade-preview-site",
    "pages": {
        "dashboard": {"label": "Dashboard", "root": "dashboard", "nodes": {
            "dashboard": _node("page", "Dashboard page", None, "page:dashboard", "grid"),
            "dashboard.head": _node("header", "Page header", "dashboard"),
            "dashboard.kpis": _node("group", "Key figures", "dashboard", "component:kpi", "grid"),
            "dashboard.kpi-1": _node("kpi", "Key figure 1", "dashboard.kpis", "component:kpi"),
            "dashboard.kpi-2": _node("kpi", "Key figure 2", "dashboard.kpis", "component:kpi"),
            "dashboard.kpi-3": _node("kpi", "Key figure 3", "dashboard.kpis", "component:kpi"),
            "dashboard.kpi-4": _node("kpi", "Key figure 4", "dashboard.kpis", "component:kpi"),
            "dashboard.periods": _node("summary", "Period summary", "dashboard", "component:card"),
            "dashboard.pair": _node("group", "Lists", "dashboard", None, "grid"),
            "dashboard.recent": _node("list", "Recent records", "dashboard.pair", "component:card"),
            "dashboard.upcoming": _node("list", "Upcoming", "dashboard.pair", "component:card"),
            "dashboard.chart": _node("chart", "Spend chart", "dashboard", "component:chart"),
        }},
        "analytics": {"label": "Analytics", "root": "analytics", "nodes": {
            "analytics": _node("page", "Analytics page", None, "page:analytics", "grid"),
            "analytics.head": _node("header", "Page header", "analytics"),
            "analytics.spend": _node("chart", "Spend vs budget", "analytics", "component:chart"),
            "analytics.pair": _node("group", "Trend and categories", "analytics", None, "grid"),
            "analytics.trend": _node("chart", "Trend chart", "analytics.pair", "component:chart"),
            "analytics.categories": _node("list", "Spend by category", "analytics.pair", "component:card"),
        }},
    },
}
# Default spans (desktop, tablet, mobile) in twelfths of the parent; mirrors the default rendering of the site.
_DEFAULT_SPAN = {"dashboard.kpi-1": (3, 6, 12), "dashboard.kpi-2": (3, 6, 12), "dashboard.kpi-3": (3, 6, 12),
                 "dashboard.kpi-4": (3, 6, 12), "dashboard.recent": (8, 12, 12), "dashboard.upcoming": (4, 12, 12),
                 "analytics.trend": (8, 12, 12), "analytics.categories": (4, 12, 12)}


def page_nodes(page, manifest=None):
    m = (manifest or MANIFEST)["pages"].get(page)
    if not m:
        raise LayoutError(f"page {page!r} has no component mapping: it can be previewed but not edited")
    return m


def default_page(page, manifest=None) -> dict:
    """Layout that reproduces the mapped page's default structure."""
    m = page_nodes(page, manifest)
    containers, items, order = {}, {}, {}
    for nid, n in m["nodes"].items():
        if n["container"]:
            containers[nid] = {"type": n["container"], "gap": 24 if nid == m["root"] else 16, "align": "stretch"}
        if n["parent"]:
            k = order.get(n["parent"], 0)
            order[n["parent"]] = k + 1
            sp = _DEFAULT_SPAN.get(nid, (12, 12, 12))
            items[nid] = {"parent": n["parent"], "order": k, "span": dict(zip(DEVICES, sp)),
                          "hidden": {d: False for d in DEVICES}, "minWidth": None, "maxWidth": None, "align": "stretch", "locked": False}
    return {"root": m["root"], "containers": containers, "items": items, "decorations": []}


def default_layout(pages=None, manifest=None) -> dict:
    man = manifest or MANIFEST
    return {"schema": SCHEMA, "pages": {p: default_page(p, man) for p in (pages or man["pages"])}}


# ---------------------------------------------------------------------------------------------------------------
# validation
# ---------------------------------------------------------------------------------------------------------------
def _int(v, lo, hi):
    return isinstance(v, int) and not isinstance(v, bool) and lo <= v <= hi


def _num(v, lo, hi):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and lo <= v <= hi


def colour_ok(c) -> bool:
    return c in (None, "none", "currentColor") or (isinstance(c, str) and (bool(HEX_RE.match(c)) or c.startswith("token:") and c[6:] in TOKENS))


def path_ok(d) -> bool:
    return isinstance(d, str) and 0 < len(d) <= MAX_PATH and bool(PATH_RE.match(d)) and d.lstrip()[:1] in ("M", "m")


def validate_decoration(dec) -> list[str]:
    p = []
    if not isinstance(dec, dict):
        return ["decoration must be an object"]
    did = dec.get("id")
    if not (isinstance(did, str) and ID_RE.match(did)):
        p.append(f"decoration id {did!r} invalid")
    allowed = {"id", "name", "anchor", "box", "rotate", "opacity", "layer", "viewBox", "paths", "locked", "hidden", "source", "aspect"}
    if extra := set(dec) - allowed:
        p.append(f"{did}: unknown keys {sorted(extra)}")
    box = dec.get("box")
    if not (isinstance(box, dict) and set(box) == {"x", "y", "w", "h"} and all(_num(box[k], -50, 150) for k in "xy")
            and all(_num(box[k], 0.5, 200) for k in "wh")):
        p.append(f"{did}: box must be {{x,y,w,h}} in percent of the anchor (x,y −50…150, w,h 0.5…200)")
    if not _num(dec.get("rotate", 0), -360, 360):
        p.append(f"{did}: rotate out of range")
    if not _num(dec.get("opacity", 1), 0.05, 1):
        p.append(f"{did}: opacity 0.05…1")
    if dec.get("layer", "back") not in ("back", "front"):
        p.append(f"{did}: layer back|front")
    vb = dec.get("viewBox")
    if not (isinstance(vb, list) and len(vb) == 4 and all(_num(x, -100000, 100000) for x in vb) and vb[2] > 0 and vb[3] > 0):
        p.append(f"{did}: viewBox [x, y, w, h]")
    paths = dec.get("paths")
    if not (isinstance(paths, list) and 1 <= len(paths) <= 64):
        p.append(f"{did}: 1…64 paths")
        paths = []
    for i, pa in enumerate(paths):
        if not isinstance(pa, dict) or set(pa) - {"d", "fill", "stroke", "strokeWidth", "opacity", "cap", "transform"}:
            p.append(f"{did}.paths[{i}]: unknown keys")
            continue
        if not path_ok(pa.get("d")):
            p.append(f"{did}.paths[{i}]: d is not valid SVG path data")
        for k in ("fill", "stroke"):
            if not colour_ok(pa.get(k)):
                p.append(f"{did}.paths[{i}]: {k} must be #rrggbb, none or token:<{'|'.join(TOKENS[:4])}…>")
        if not _num(pa.get("strokeWidth", 1), 0, 200) or not _num(pa.get("opacity", 1), 0, 1):
            p.append(f"{did}.paths[{i}]: strokeWidth/opacity out of range")
        if pa.get("cap", "round") not in ("round", "butt", "square"):
            p.append(f"{did}.paths[{i}]: cap round|butt|square")
        if "transform" in pa and not (isinstance(pa["transform"], str) and len(pa["transform"]) < 300 and TRANSFORM_RE.match(pa["transform"])):
            p.append(f"{did}.paths[{i}]: transform not allowed")
    return p


def validate_page(page, pl, manifest=None) -> list[str]:
    try:
        m = page_nodes(page, manifest)
    except LayoutError as e:
        return [str(e)]
    nodes, p = m["nodes"], []
    if not isinstance(pl, dict) or set(pl) - {"root", "containers", "items", "decorations"}:
        return [f"{page}: layout must have root, containers, items, decorations"]
    if pl.get("root") != m["root"]:
        p.append(f"{page}: root must be {m['root']!r}")
    cons, items = pl.get("containers", {}), pl.get("items", {})
    for cid, c in cons.items():
        if cid not in nodes or not nodes[cid]["container"]:
            p.append(f"{page}: {cid!r} is not a container of this page")
            continue
        if not isinstance(c, dict) or set(c) - {"type", "gap", "align", "justify", "rowGap"}:
            p.append(f"{cid}: unknown container keys")
            continue
        if c.get("type") not in CONTAINER_TYPES:
            p.append(f"{cid}: type must be one of {CONTAINER_TYPES}")
        if not _int(c.get("gap", 16), 0, 96) or not _int(c.get("rowGap", c.get("gap", 16)), 0, 96):
            p.append(f"{cid}: gap 0…96 px")
        if c.get("align", "stretch") not in ALIGN or c.get("justify", "start") not in ("start", "center", "end", "space-between"):
            p.append(f"{cid}: align/justify value")
    missing = [n for n, v in nodes.items() if v["parent"] and n not in items]
    if missing:
        p.append(f"{page}: mapped components missing from the layout: {missing} (hide them instead of removing)")
    for iid, it in items.items():
        if iid not in nodes or not nodes[iid]["parent"]:
            p.append(f"{page}: unknown component {iid!r}")
            continue
        if not isinstance(it, dict) or set(it) - {"parent", "order", "span", "hidden", "minWidth", "maxWidth", "minHeight", "align", "locked"}:
            p.append(f"{iid}: unknown item keys")
            continue
        par = it.get("parent")
        if par not in cons:
            p.append(f"{iid}: parent {par!r} is not a container in this layout")
        if not _int(it.get("order"), 0, 999):
            p.append(f"{iid}: order 0…999")
        sp = it.get("span", {})
        if not (isinstance(sp, dict) and set(sp) == set(DEVICES) and all(_int(sp[d], 1, COLUMNS) for d in DEVICES)):
            p.append(f"{iid}: span needs desktop/tablet/mobile 1…12")
        hd = it.get("hidden", {})
        if not (isinstance(hd, dict) and set(hd) <= set(DEVICES) and all(isinstance(v, bool) for v in hd.values())):
            p.append(f"{iid}: hidden per device true/false")
        for k in ("minWidth", "maxWidth"):
            if it.get(k) is not None and not _int(it.get(k), 40, 2400):
                p.append(f"{iid}: {k} 40…2400 px or null")
        if it.get("minHeight") is not None and not _int(it.get("minHeight"), 24, 3000):
            p.append(f"{iid}: minHeight 24…3000 px or null")
        if it.get("minWidth") and it.get("maxWidth") and it["minWidth"] > it["maxWidth"]:
            p.append(f"{iid}: minWidth > maxWidth")
        if it.get("align", "stretch") not in ALIGN or not isinstance(it.get("locked", False), bool):
            p.append(f"{iid}: align/locked value")
    # hierarchy: every chain must reach the root without cycles; a component cannot be its own ancestor
    for iid in items:
        seen, cur = set(), iid
        while cur in items and cur not in seen:
            seen.add(cur)
            cur = items[cur].get("parent")
        if cur != m["root"]:
            p.append(f"{iid}: parent chain does not reach {m['root']!r} (cycle or detached)")
    decs = pl.get("decorations", [])
    if not isinstance(decs, list) or len(decs) > MAX_DECORATIONS:
        p.append(f"{page}: at most {MAX_DECORATIONS} decorations")
        decs = []
    ids = set()
    for d in decs:
        p += validate_decoration(d)
        if isinstance(d, dict):
            if d.get("id") in ids:
                p.append(f"duplicate decoration id {d.get('id')!r}")
            ids.add(d.get("id"))
            if d.get("anchor") not in nodes:
                p.append(f"{d.get('id')}: anchor must be a mapped component of {page}")
    return p


def validate(layout, manifest=None) -> list[str]:
    if layout is None:
        return []
    if not isinstance(layout, dict) or layout.get("schema") != SCHEMA or not isinstance(layout.get("pages"), dict):
        return [f"layout must be {{schema: {SCHEMA!r}, pages: {{...}}}}"]
    if set(layout) - {"schema", "pages"}:
        return ["layout: unknown top-level keys"]
    out = []
    for page, pl in layout["pages"].items():
        out += validate_page(page, pl, manifest)
    return out


def check(layout, manifest=None):
    probs = validate(layout, manifest)
    if probs:
        raise LayoutError("; ".join(probs[:8]) + (f" (+{len(probs) - 8} more)" if len(probs) > 8 else ""))
    return layout


# ---------------------------------------------------------------------------------------------------------------
# CSS (the site applies it; the export writes design-system/layout.css)
# ---------------------------------------------------------------------------------------------------------------
def _sel(page, nid, root):
    base = f'#app #view[data-page="{page}"]'
    return base if nid == root else f'{base} [data-ade-id="{nid}"]'


def css(layout) -> str:
    """Deterministic CSS for a layout. Containers override the template's composition only on mapped pages."""
    if not layout:
        return "/* ADE layout: none (template composition applies) */\n"
    L = ["/* Generated by ADE (layout compiler). Do not edit by hand: change the layout in the design session. */"]
    media = {d: [] for d in DEVICES}
    for page in sorted(layout["pages"]):
        pl = layout["pages"][page]
        root, cons, items = pl["root"], pl["containers"], pl["items"]
        kids = {c: sorted([i for i, it in items.items() if it["parent"] == c], key=lambda i: (items[i]["order"], i)) for c in cons}
        for cid in sorted(cons):
            c = cons[cid]
            gap, rgap = c.get("gap", 16), c.get("rowGap", c.get("gap", 16))
            rule = {"grid": f"display: grid; grid-template-columns: repeat({COLUMNS}, minmax(0, 1fr)); grid-auto-flow: row;",
                    "row": "display: flex; flex-direction: row; flex-wrap: wrap;",
                    "stack": "display: flex; flex-direction: column;"}[c["type"]]
            al = {"stretch": "stretch", "start": "start", "center": "center", "end": "end"}[c.get("align", "stretch")]
            ju = {"start": "start", "center": "center", "end": "end", "space-between": "space-between"}[c.get("justify", "start")]
            empty = (" margin: 0;" + (" display: none;" if not kids[cid] else "")) if cid != root else ""  # root keeps its centring
            L.append(f"{_sel(page, cid, root)} {{ {rule} column-gap: {gap}px; row-gap: {rgap}px; align-items: {al}; "
                     f"justify-content: {ju};{empty} }}")
        for iid in sorted(items):
            it = items[iid]
            ptype = cons[it["parent"]]["type"]
            for d in DEVICES:
                sp = it["span"][d]
                parts = []
                if it.get("hidden", {}).get(d):
                    parts.append("display: none;")
                elif d != "desktop" and it.get("hidden", {}).get("desktop"):
                    parts.append("display: revert;")
                if ptype == "grid":
                    parts.append(f"grid-column: span {sp} / span {sp};")
                elif ptype == "row":
                    parts.append(f"flex: {sp} 1 0%;")
                if d == "desktop":
                    parts.append(f"order: {it['order']}; min-width: 0; margin: 0;")
                    if it.get("minWidth"):
                        parts.append(f"min-width: min({it['minWidth']}px, 100%);")
                    if it.get("maxWidth"):
                        parts.append(f"max-width: {it['maxWidth']}px;")
                    if it.get("minHeight"):
                        parts.append(f"min-height: {it['minHeight']}px;")
                    if it.get("align", "stretch") != "stretch":
                        parts.append(f"align-self: {it['align']}; justify-self: {it['align']};")
                    if ptype == "row" and it.get("minWidth"):
                        parts.append(f"flex-basis: {it['minWidth']}px;")
                    L.append(f"{_sel(page, iid, root)} {{ {' '.join(parts)} }}")
                else:
                    media[d].append(f"  {_sel(page, iid, root)} {{ {' '.join(parts)} }}")
    for d in ("tablet", "mobile"):
        if media[d]:
            L.append(f"@media (max-width: {BREAKPOINTS[d]}px) {{")
            L += media[d]
            L.append("}")
    return "\n".join(L) + "\n"


HOST_SEL_RE = re.compile(r"\.[a-z][\w-]*(?:\.[a-z][\w-]*)*")


def host_css(layout, adapter) -> str:
    """Design-to-Code adapter for a *mapped* host page (Phase 08.1 Case F).

    adapter = {"page": "dashboard", "root": ".overview", "map": {"dashboard.kpis": ".summary", ...}}
    The host keeps its own HTML, so the MapleStruct structure is flattened onto the host's one grid: a nested item gets the share
    of its group's width (span × group span / 12) and a depth-first order. Only class selectors are accepted; the rules
    contain no comments, resources or at-rules other than @media, so they pass the integration CSS veto.
    CSS `order` changes the visual order only — the plan records that as a reading-order risk (`host_order_changes`).
    """
    page = adapter.get("page")
    root_sel, mapping = adapter.get("root", ""), adapter.get("map") or {}
    if not (layout and page in layout.get("pages", {})):
        raise LayoutError(f"the approved design has no layout for page {page!r}")
    if not HOST_SEL_RE.fullmatch(root_sel) or not mapping or not all(HOST_SEL_RE.fullmatch(s or "") for s in mapping.values()):
        raise LayoutError("host adapter: root and every mapped target must be simple class selectors")
    pl = layout["pages"][page]
    items, cons, root = pl["items"], pl["containers"], pl["root"]
    unknown = [i for i in mapping if i not in items]
    if unknown:
        raise LayoutError(f"host adapter maps unknown components: {', '.join(sorted(unknown))}")
    flat = []  # (path, id, spans, hidden)

    def walk(cid, path, share, hidden):
        kids = sorted([i for i, it in items.items() if it["parent"] == cid], key=lambda i: (items[i]["order"], i))
        for i in kids:
            it = items[i]
            sp = {d: max(1, min(COLUMNS, round(share[d] * it["span"][d] / COLUMNS))) for d in DEVICES}
            hd = {d: hidden[d] or bool(it.get("hidden", {}).get(d)) for d in DEVICES}
            if i in mapping:
                flat.append((path + (it["order"],), i, sp, hd))
            if i in cons:
                walk(i, path + (it["order"],), sp, hd)

    walk(root, (), {d: COLUMNS for d in DEVICES}, {d: False for d in DEVICES})
    c = cons[root]
    gap, rgap = c.get("gap", 16), c.get("rowGap", c.get("gap", 16))
    L = [f"{root_sel} {{ display: grid; grid-template-columns: repeat({COLUMNS}, minmax(0, 1fr)); column-gap: {gap}px; "
         f"row-gap: {rgap}px; align-items: {c.get('align', 'stretch')}; }}"]
    media = {d: [] for d in ("tablet", "mobile")}
    for k, (_, i, sp, hd) in enumerate(sorted(flat)):
        sel = mapping[i]
        L.append(f"{root_sel} > {sel} {{ grid-column: span {sp['desktop']} / span {sp['desktop']}; order: {k}; min-width: 0; margin: 0;"
                 + (" display: none;" if hd["desktop"] else "") + " }")
        for d in media:
            media[d].append(f"  {root_sel} > {sel} {{ grid-column: span {sp[d]} / span {sp[d]};"
                            + (" display: none;" if hd[d] else (" display: revert;" if hd["desktop"] else "")) + " }")
    for d in media:
        L.append(f"@media (max-width: {BREAKPOINTS[d]}px) {{")
        L += media[d]
        L.append("}")
    return "\n".join(L) + "\n"


def host_order_changes(layout, adapter, dom_order) -> list[str]:
    """Mapped components whose visual position differs from the host's DOM order (a reading/focus-order risk)."""
    css_text = host_css(layout, adapter)
    pos = {}
    for i, sel in (adapter.get("map") or {}).items():
        m = re.search(re.escape(f"> {sel} {{") + r"[^}]*order: (\d+);", css_text)
        if m:
            pos[sel] = int(m.group(1))
    visual = sorted(pos, key=pos.get)
    dom = [s for s in dom_order if s in pos]
    return [] if visual == dom else [f"visual order {' → '.join(visual)} differs from DOM order {' → '.join(dom)}"]


def site_js(layout) -> str:
    """design-system/layout.js: the structure and decorations for the site (data only, read by app.js)."""
    import json
    return "/* Generated by ADE. Layout data for the site (structure + decorations). */\nwindow.ADE_LAYOUT = " + \
        json.dumps(layout, sort_keys=True, ensure_ascii=False) + ";\n"


# ---------------------------------------------------------------------------------------------------------------
# edits used by the CLI and tests (the GUI performs the same operations client-side and saves the whole layout)
# ---------------------------------------------------------------------------------------------------------------
def move(layout, page, item, parent=None, index=None) -> dict:
    lay = copy.deepcopy(layout)
    pl = lay["pages"][page]
    it = pl["items"][item]
    if it.get("locked"):
        raise LayoutError(f"{item} is locked in the layout")
    parent = parent or it["parent"]
    sib = sorted([i for i, x in pl["items"].items() if x["parent"] == parent and i != item], key=lambda i: (pl["items"][i]["order"], i))
    sib.insert(len(sib) if index is None else max(0, min(index, len(sib))), item)
    it["parent"] = parent
    for k, i in enumerate(sib):
        pl["items"][i]["order"] = k
    old = sorted([i for i, x in pl["items"].items() if x["parent"] != parent], key=lambda i: (pl["items"][i]["parent"], pl["items"][i]["order"]))
    for par in {pl["items"][i]["parent"] for i in old}:
        for k, i in enumerate([i for i in old if pl["items"][i]["parent"] == par]):
            pl["items"][i]["order"] = k
    return check(lay)


def summary_diff(a, b) -> list[dict]:
    """Human-readable layout changes between two layouts (for session diff / history)."""
    out = []
    pa, pb = (a or {}).get("pages", {}), (b or {}).get("pages", {})
    for page in sorted(set(pa) | set(pb)):
        x, y = pa.get(page) or default_page(page) if page in MANIFEST["pages"] else {}, pb.get(page) or {}
        if not y:
            out.append({"scope": f"layout:{page}", "param": "layout", "from": "custom", "to": "template default"})
            continue
        for iid in sorted(set(x.get("items", {})) | set(y.get("items", {}))):
            ix, iy = x.get("items", {}).get(iid), y.get("items", {}).get(iid)
            if ix != iy:
                keys = sorted(k for k in set(ix or {}) | set(iy or {}) if (ix or {}).get(k) != (iy or {}).get(k))
                out.append({"scope": f"layout:{iid}", "param": ",".join(keys),
                            "from": {k: (ix or {}).get(k) for k in keys}, "to": {k: (iy or {}).get(k) for k in keys}})
        for cid in sorted(set(x.get("containers", {})) | set(y.get("containers", {}))):
            if x.get("containers", {}).get(cid) != y.get("containers", {}).get(cid):
                out.append({"scope": f"layout:{cid}", "param": "container", "from": x.get("containers", {}).get(cid),
                            "to": y.get("containers", {}).get(cid)})
        dx = {d["id"]: d for d in x.get("decorations", [])}
        dy = {d["id"]: d for d in y.get("decorations", [])}
        for did in sorted(set(dx) | set(dy)):
            if dx.get(did) != dy.get(did):
                out.append({"scope": f"decoration:{page}.{did}", "param": "decoration",
                            "from": "absent" if did not in dx else "changed" if did in dy else "present",
                            "to": "removed" if did not in dy else "added" if did not in dx else "changed"})
    return out


# ---------------------------------------------------------------------------------------------------------------
# SVG import (Agent output or user file) → decoration data. Allow-list parser; nothing is passed through as markup.
# ---------------------------------------------------------------------------------------------------------------
_SVG_NS = "{http://www.w3.org/2000/svg}"
_SHAPES = {"path", "circle", "ellipse", "rect", "line", "polyline", "polygon"}
_OK_ATTR = {"d", "cx", "cy", "r", "rx", "ry", "x", "y", "width", "height", "x1", "y1", "x2", "y2", "points", "fill", "stroke",
            "stroke-width", "stroke-linecap", "stroke-linejoin", "opacity", "fill-opacity", "stroke-opacity", "transform",
            "viewBox", "xmlns", "version", "fill-rule", "id", "aria-hidden", "focusable", "role"}


def _f(el, k, default=0.0):
    v = el.get(k, default)
    try:
        x = float(str(v).replace("px", ""))
    except ValueError:
        raise LayoutError(f"attribute {k}={v!r} is not a number")
    if not math.isfinite(x):
        raise LayoutError(f"attribute {k} is not finite")
    return x


def _shape_d(el, tag) -> str:
    g = lambda k, d=0.0: _f(el, k, d)  # noqa: E731
    if tag == "path":
        return el.get("d", "")
    if tag == "line":
        return f"M{g('x1'):g} {g('y1'):g}L{g('x2'):g} {g('y2'):g}"
    if tag in ("polyline", "polygon"):
        nums = re.findall(_NUM, el.get("points", ""))
        if len(nums) < 4 or len(nums) % 2:
            raise LayoutError(f"{tag}: points must be coordinate pairs")
        pts = [f"{float(nums[i]):g} {float(nums[i + 1]):g}" for i in range(0, len(nums), 2)]
        return "M" + "L".join(pts) + ("Z" if tag == "polygon" else "")
    if tag == "rect":
        x, y, w, h = g("x"), g("y"), g("width"), g("height")
        return f"M{x:g} {y:g}H{x + w:g}V{y + h:g}H{x:g}Z"
    if tag in ("circle", "ellipse"):
        cx, cy = g("cx"), g("cy")
        rx = g("r") if tag == "circle" else g("rx")
        ry = g("r") if tag == "circle" else g("ry")
        return f"M{cx - rx:g} {cy:g}A{rx:g} {ry:g} 0 1 0 {cx + rx:g} {cy:g}A{rx:g} {ry:g} 0 1 0 {cx - rx:g} {cy:g}Z"
    raise LayoutError(f"element <{tag}> is not allowed")


def sanitize_svg(text: str, *, dec_id="imported", anchor=None, box=None) -> dict:
    """Parse SVG text with an allow-list and return a decoration. Raises LayoutError listing every refused part."""
    if not isinstance(text, str) or len(text) > 200000:
        raise LayoutError("SVG must be text up to 200 kB")
    low = text.lower()
    bad = [w for w in ("<!doctype", "<!entity", "<?xml-stylesheet", "<script", "javascript:", "<foreignobject", "<style", "href",
                       "<iframe", "<image", "<use", "data:", "@import", "url(") if w in low]
    if re.search(r"\son[a-z]+\s*=", low):
        bad.append("event handler attribute")
    if bad:
        raise LayoutError(f"SVG refused: contains {sorted(set(bad))}")
    try:
        root = ET.fromstring(text)
    except ET.ParseError as e:
        raise LayoutError(f"SVG is not well-formed XML: {e}")
    tag = lambda el: el.tag.replace(_SVG_NS, "")  # noqa: E731
    if tag(root) != "svg":
        raise LayoutError("root element must be <svg>")
    vb = root.get("viewBox")
    if vb:
        nums = [float(x) for x in re.findall(_NUM, vb)]
        if len(nums) != 4:
            raise LayoutError("viewBox must have four numbers")
    else:
        nums = [0, 0, _f(root, "width", 100), _f(root, "height", 100)]
    problems, paths = [], []

    def walk(el, inherited):
        for ch in el:
            t = tag(ch)
            extra = [a for a in ch.attrib if a.replace("{http://www.w3.org/XML/1998/namespace}", "") not in _OK_ATTR]
            if extra:
                problems.append(f"<{t}> attributes {extra}")
                continue
            if t in ("g",):
                walk(ch, {**inherited, **{k: v for k, v in ch.attrib.items() if k in ("fill", "stroke", "stroke-width", "opacity")}})
            elif t in _SHAPES:
                a = {**inherited, **ch.attrib}
                try:
                    d = _shape_d(ch, t)
                except LayoutError as e:
                    problems.append(str(e))
                    continue
                pa = {"d": d, "fill": _colour(a.get("fill", "none" if t in ("line", "polyline") else "#000000")),
                      "stroke": _colour(a.get("stroke", "none")), "strokeWidth": float(a.get("stroke-width", 1) or 1),
                      "opacity": float(a.get("opacity", 1) or 1), "cap": a.get("stroke-linecap", "round") if a.get("stroke-linecap") in ("round", "butt", "square") else "round"}
                if ch.get("transform"):
                    pa["transform"] = ch.get("transform")
                paths.append(pa)
            elif t in ("title", "desc", "metadata"):
                continue
            else:
                problems.append(f"element <{t}> is not allowed")
    walk(root, {})
    if problems:
        raise LayoutError("SVG refused: " + "; ".join(problems[:6]))
    if not paths:
        raise LayoutError("SVG contains no drawable shapes")
    dec = {"id": dec_id, "name": "Imported SVG", "anchor": anchor, "box": box or {"x": 60, "y": 0, "w": 40, "h": 100},
           "rotate": 0, "opacity": 1, "layer": "back", "viewBox": nums, "paths": paths, "locked": False, "hidden": False,
           "source": {"method": "svg-import"}}
    probs = validate_decoration(dec)
    if probs:
        raise LayoutError("SVG refused: " + "; ".join(probs[:6]))
    return dec


def _colour(c):
    c = (c or "none").strip()
    if c in ("none", "currentColor") or HEX_RE.match(c) or c.startswith("token:"):
        return c.lower() if HEX_RE.match(c) else c
    if re.fullmatch(r"#[0-9a-fA-F]{3}", c):
        return "#" + "".join(ch * 2 for ch in c[1:]).lower()
    raise LayoutError(f"colour {c!r} not allowed (use #rrggbb, none or token:<name>)")


# ---------------------------------------------------------------------------------------------------------------
# Sketches: raw vector strokes as drawn (kept unchanged) + deterministic local interpretations.
# ---------------------------------------------------------------------------------------------------------------
SKETCH_TOOLS = ("pen", "rect", "ellipse", "line", "arrow", "text")


def validate_sketch(sk) -> list[str]:
    p = []
    if not isinstance(sk, dict) or sk.get("schema") != SKETCH_SCHEMA:
        return [f"sketch must have schema {SKETCH_SCHEMA!r}"]
    if not isinstance(sk.get("page"), str) or not ID_RE.match(sk["page"]):
        p.append("sketch page id")
    strokes = sk.get("strokes")
    if not isinstance(strokes, list) or not 1 <= len(strokes) <= 500:
        return p + ["sketch needs 1…500 strokes"]
    for i, s in enumerate(strokes):
        if not isinstance(s, dict) or s.get("tool") not in SKETCH_TOOLS:
            p.append(f"stroke {i}: tool must be one of {SKETCH_TOOLS}")
            continue
        pts = s.get("points", [])
        if not (isinstance(pts, list) and 1 <= len(pts) <= 5000 and all(
                isinstance(q, list) and 2 <= len(q) <= 3 and all(_num(v, -20000, 20000) for v in q) for q in pts)):
            p.append(f"stroke {i}: points [[x, y, pressure?], …] (1…5000)")
        if s["tool"] == "text" and not (isinstance(s.get("text"), str) and 0 < len(s["text"]) <= 200):
            p.append(f"stroke {i}: text annotation 1…200 characters")
        for k in ("stroke", "fill"):
            if k in s and not colour_ok(s[k]):
                p.append(f"stroke {i}: {k} colour")
        if not _num(s.get("width", 2), 0.5, 64):
            p.append(f"stroke {i}: width 0.5…64")
    if not isinstance(sk.get("note", ""), str) or len(sk.get("note", "")) > 2000:
        p.append("note up to 2000 characters")
    return p


def _rdp(pts, eps):
    if len(pts) < 3:
        return pts
    (x1, y1), (x2, y2) = pts[0][:2], pts[-1][:2]
    dx, dy = x2 - x1, y2 - y1
    norm = math.hypot(dx, dy) or 1e-9
    dmax, idx = -1.0, 0
    for i in range(1, len(pts) - 1):
        x, y = pts[i][:2]
        d = abs(dy * x - dx * y + x2 * y1 - y2 * x1) / norm if (dx or dy) else math.hypot(x - x1, y - y1)
        if d > dmax:
            dmax, idx = d, i
    if dmax > eps:
        return _rdp(pts[:idx + 1], eps)[:-1] + _rdp(pts[idx:], eps)
    return [pts[0], pts[-1]]


def _smooth_d(pts, closed=False) -> str:
    """Catmull-Rom spline through the points as cubic Béziers (keeps the drawn shape, removes jitter)."""
    P = [tuple(p[:2]) for p in pts]
    if len(P) == 1:
        return f"M{P[0][0]:.1f} {P[0][1]:.1f}h0.1"
    if len(P) == 2:
        return f"M{P[0][0]:.1f} {P[0][1]:.1f}L{P[1][0]:.1f} {P[1][1]:.1f}"
    out = [f"M{P[0][0]:.1f} {P[0][1]:.1f}"]
    n = len(P)
    for i in range(n - 1 if not closed else n):
        p0, p1 = P[(i - 1) % n if closed else max(i - 1, 0)], P[i % n]
        p2, p3 = P[(i + 1) % n], P[(i + 2) % n if closed else min(i + 2, n - 1)]
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
        out.append(f"C{c1[0]:.1f} {c1[1]:.1f} {c2[0]:.1f} {c2[1]:.1f} {p2[0]:.1f} {p2[1]:.1f}")
    return "".join(out) + ("Z" if closed else "")


def _bbox(strokes):
    xs = [p[0] for s in strokes for p in s["points"]]
    ys = [p[1] for s in strokes for p in s["points"]]
    return min(xs), min(ys), max(xs), max(ys)


def _stroke_d(s, ox, oy, smooth=True):
    pts = [[p[0] - ox, p[1] - oy] for p in s["points"]]
    t = s["tool"]
    if t in ("rect", "ellipse") and len(pts) >= 2:
        (x1, y1), (x2, y2) = pts[0], pts[-1]
        x, y, w, h = min(x1, x2), min(y1, y2), abs(x2 - x1), abs(y2 - y1)
        if t == "rect":
            return f"M{x:.1f} {y:.1f}H{x + w:.1f}V{y + h:.1f}H{x:.1f}Z"
        rx, ry, cx, cy = w / 2, h / 2, x + w / 2, y + h / 2
        return f"M{cx - rx:.1f} {cy:.1f}A{rx:.1f} {ry:.1f} 0 1 0 {cx + rx:.1f} {cy:.1f}A{rx:.1f} {ry:.1f} 0 1 0 {cx - rx:.1f} {cy:.1f}Z"
    if t in ("line", "arrow") and len(pts) >= 2:
        (x1, y1), (x2, y2) = pts[0], pts[-1]
        d = f"M{x1:.1f} {y1:.1f}L{x2:.1f} {y2:.1f}"
        if t == "arrow":
            a, L = math.atan2(y2 - y1, x2 - x1), 12
            for s_ in (-0.45, 0.45):
                d += f"M{x2:.1f} {y2:.1f}L{x2 - L * math.cos(a + s_):.1f} {y2 - L * math.sin(a + s_):.1f}"
        return d
    if not smooth:
        return "M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in pts)
    simp = _rdp(pts, 1.6)
    closed = len(pts) > 8 and math.hypot(pts[0][0] - pts[-1][0], pts[0][1] - pts[-1][1]) < 0.12 * max(
        1.0, max(math.hypot(p[0] - pts[0][0], p[1] - pts[0][1]) for p in pts))
    return _smooth_d(simp[:-1] if closed and len(simp) > 3 else simp, closed=closed and len(simp) > 3)


def _anchor_box(bounds, rect, pad):
    x1, y1, x2, y2 = bounds
    ax, ay, aw, ah = rect
    aw, ah = max(aw, 1), max(ah, 1)
    return {"x": round((x1 - pad - ax) / aw * 100, 2), "y": round((y1 - pad - ay) / ah * 100, 2),
            "w": round(max((x2 - x1 + 2 * pad) / aw * 100, 0.5), 2), "h": round(max((y2 - y1 + 2 * pad) / ah * 100, 0.5), 2)}


def _clamp_box(b):
    return {"x": max(-50, min(150, b["x"])), "y": max(-50, min(150, b["y"])), "w": max(0.5, min(200, b["w"])), "h": max(0.5, min(200, b["h"]))}


def sketch_to_decorations(sketch, anchor, anchor_rect, prefix="deco") -> list[dict]:
    """Local, deterministic interpretations of a decorative sketch. Returns candidate decorations (all editable data):
    keep (raw strokes), refined (smoothed, token colour), echo (refined + two parallel echoes, a pattern), band
    (the curve closed into a soft filled band). Coordinates: page CSS px of the drawing; anchor_rect = [x, y, w, h]."""
    strokes = [s for s in sketch["strokes"] if s["tool"] != "text"]
    if not strokes:
        raise LayoutError("the sketch has only text annotations; nothing to turn into a decoration")
    x1, y1, x2, y2 = _bbox(strokes)
    pad = 6
    ox, oy = x1 - pad, y1 - pad
    vb = [0, 0, round(x2 - x1 + 2 * pad, 1), round(y2 - y1 + 2 * pad, 1)]
    box = _clamp_box(_anchor_box((x1, y1, x2, y2), anchor_rect, pad))
    base = {"anchor": anchor, "box": box, "rotate": 0, "opacity": 1, "layer": "back", "viewBox": vb, "locked": False, "hidden": False}
    sid = sketch.get("id", "sketch")

    def mk(suffix, name, paths, method, **over):
        return {**base, **over, "id": f"{prefix}-{suffix}", "name": name, "paths": paths, "source": {"sketchId": sid, "method": method}}
    w = lambda s: max(1.0, min(24.0, float(s.get("width", 2))))  # noqa: E731
    keep = [{"d": _stroke_d(s, ox, oy, smooth=False), "fill": s.get("fill", "none") if s["tool"] in ("rect", "ellipse") else "none",
             "stroke": s.get("stroke", "token:fg-muted"), "strokeWidth": w(s), "opacity": 1, "cap": "round"} for s in strokes]
    refined = [{"d": _stroke_d(s, ox, oy), "fill": "token:accent-subtle" if s["tool"] in ("rect", "ellipse") and s.get("fill", "none") != "none" else "none",
                "stroke": "token:accent", "strokeWidth": max(1.5, w(s)), "opacity": 0.9, "cap": "round"} for s in strokes]
    echo = []
    for k, (dy, op) in enumerate(((0, 0.9), (10, 0.45), (20, 0.22))):
        for pth in refined:
            echo.append({**pth, "opacity": op, "transform": f"translate(0 {dy})" if dy else None})
    for pth in echo:
        if pth.get("transform") is None:
            pth.pop("transform", None)
    out = [mk("keep", "Hand-drawn (as drawn)", keep, "keep-vector"),
           mk("refined", "Refined line", refined, "local-smooth"),
           mk("echo", "Line with echoes", echo, "local-pattern", viewBox=[vb[0], vb[1], vb[2], vb[3] + 22],
              box=_clamp_box({**box, "h": round(box["h"] * (vb[3] + 22) / max(vb[3], 1), 2)}))]
    open_pen = [s for s in strokes if s["tool"] == "pen"]
    if open_pen:
        bands = []
        for s in open_pen:
            d = _stroke_d(s, ox, oy)
            if d.endswith("Z"):
                bands.append({"d": d, "fill": "token:accent-subtle", "stroke": "none", "strokeWidth": 0, "opacity": 1, "cap": "round"})
            else:
                last = s["points"][-1]
                first = s["points"][0]
                bands.append({"d": d + f"L{last[0] - ox:.1f} {vb[3]:.1f}L{first[0] - ox:.1f} {vb[3]:.1f}Z", "fill": "token:accent-subtle",
                              "stroke": "none", "strokeWidth": 0, "opacity": 1, "cap": "round"})
        bands += [{**p, "opacity": 0.7} for p in refined if p["d"]]
        out.append(mk("band", "Soft filled band", bands, "local-band"))
    for dec in out:
        probs = validate_decoration(dec)
        if probs:
            raise LayoutError("; ".join(probs[:4]))
    return out


# Words the user may write inside wireframe boxes (text tool), English and Chinese.
_LABELS = {"chart": ("chart", "graph", "图", "趋势", "trend"), "kpis": ("kpi", "metric", "number", "指标", "数字", "stat"),
           "list": ("list", "recent", "列表", "记录", "table", "表"), "upcoming": ("upcoming", "schedule", "agenda", "日程", "待办", "calendar"),
           "summary": ("summary", "period", "汇总", "合计", "total"), "header": ("header", "title", "标题", "nav", "导航")}


def _label_for(rect, texts):
    x, y, w, h = rect
    for t in texts:
        tx, ty = t["points"][0][:2]
        if x - 4 <= tx <= x + w + 4 and y - 4 <= ty <= y + h + 4:
            low = t["text"].lower()
            for kind, words in _LABELS.items():
                if any(wd in low for wd in words):
                    return kind
    return None


def sketch_to_layout(sketch, current_page_layout, page="dashboard") -> list[dict]:
    """Interpret a wireframe (rectangles + optional text labels) as candidate page layouts for a mapped page.

    Limited, explicit scope: rectangles become rows of the page grid (by vertical position) and column spans (by
    width); labels or geometry decide which existing component goes where. Components not drawn keep their
    relative order after the drawn ones (nothing is removed). Returns two candidates: as drawn and equalised."""
    page_nodes(page)
    if page != "dashboard":
        raise LayoutError("sketch-to-layout supports the dashboard page in this phase")
    rects = []
    for s in sketch["strokes"]:
        if s["tool"] == "rect" and len(s["points"]) >= 2:
            (ax, ay), (bx, by) = s["points"][0][:2], s["points"][-1][:2]
            r = (min(ax, bx), min(ay, by), abs(bx - ax), abs(by - ay))
            if r[2] > 12 and r[3] > 8:
                rects.append(r)
    if len(rects) < 2:
        raise LayoutError("draw at least two rectangles (boxes) for a page layout")
    texts = [s for s in sketch["strokes"] if s["tool"] == "text"]
    left = min(r[0] for r in rects)
    width = max(r[0] + r[2] for r in rects) - left
    # rows: rectangles whose vertical centres fall inside the previous row's band
    rows = []
    for r in sorted(rects, key=lambda r: (r[1], r[0])):
        cy = r[1] + r[3] / 2
        if rows and any(q[1] <= cy <= q[1] + q[3] for q in rows[-1]):
            rows[-1].append(r)
        else:
            rows.append([r])
    rows = [sorted(rw, key=lambda r: r[0]) for rw in rows]
    pool = {"chart": ["dashboard.chart"], "list": ["dashboard.recent"], "upcoming": ["dashboard.upcoming"],
            "summary": ["dashboard.periods"], "header": ["dashboard.head"]}
    used, plan = set(), []
    for ri, rw in enumerate(rows):
        lab = [_label_for(r, texts) for r in rw]
        small = [r for r in rw if r[3] < 0.6 * max(q[3] for q in rects) or len(rw) >= 3]
        if (len(rw) >= 3 and all(l in (None, "kpis") for l in lab)) or all(l == "kpis" for l in lab):
            plan.append(("kpis", rw))
            used.add("dashboard.kpis")
            continue
        for r, l in zip(rw, lab):
            if l is None:  # geometry: a full-width thin box at the top is the header; tall/wide is the chart; else a list
                full = r[2] >= 0.85 * width
                if ri == 0 and full and r[3] <= 0.6 * min(q[3] for q in rects if q is not r) + 30:
                    l = "header"
                elif r[2] * r[3] == max(q[2] * q[3] for q in rects) and "dashboard.chart" not in used:
                    l = "chart"
                elif "dashboard.recent" not in used:
                    l = "list"
                elif "dashboard.upcoming" not in used:
                    l = "upcoming"
                elif "dashboard.periods" not in used:
                    l = "summary"
            target = next((c for c in pool.get(l, []) if c not in used), None)
            if target:
                used.add(target)
                plan.append((target, [r]))
        del small
    if not plan:
        raise LayoutError("no box could be matched to a dashboard component")

    def build(equal):
        pl = copy.deepcopy(current_page_layout or default_page(page))
        items = pl["items"]
        # flatten the lists group into the root so boxes can sit anywhere; KPI cards stay in their group
        order = 0
        placed = []
        for target, rs in plan:
            if target == "kpis":
                it = items["dashboard.kpis"]
                it.update({"parent": "dashboard", "order": order})
                tot = sum(r[2] for r in rs)
                span = max(1, min(12, round(sum(r[2] for r in rs) / width * 12)))
                it["span"] = {"desktop": span, "tablet": 12, "mobile": 12}
                cards = ["dashboard.kpi-1", "dashboard.kpi-2", "dashboard.kpi-3", "dashboard.kpi-4"]
                for k, cid in enumerate(cards):
                    # box widths are used only when one box was drawn per card; otherwise the cards share the row equally
                    each = 12 // len(cards) if equal or len(rs) != len(cards) else max(1, min(12, round(rs[k][2] / tot * 12)))
                    items[cid]["span"] = {"desktop": each, "tablet": 6, "mobile": 12}
                placed.append("dashboard.kpis")
            else:
                r = rs[0]
                row = next(rw for rw in rows if r in rw)
                span = 12 // len(row) if equal else max(1, min(12, round(r[2] / width * 12)))
                items[target].update({"parent": "dashboard", "order": order,
                                      "span": {"desktop": span, "tablet": 12 if span < 6 else 12, "mobile": 12}})
                items[target]["hidden"] = {d: False for d in DEVICES}
                placed.append(target)
            order += 1
        for nid in ("dashboard.head", "dashboard.kpis", "dashboard.periods", "dashboard.pair", "dashboard.recent",
                    "dashboard.upcoming", "dashboard.chart"):
            if nid not in placed and items[nid]["parent"] == "dashboard":
                items[nid]["order"] = order
                order += 1
        # lists left inside the pair group keep their order there; an empty group is hidden by the CSS compiler
        pair = sorted([i for i, x in items.items() if x["parent"] == "dashboard.pair"], key=lambda i: items[i]["order"])
        for k, i in enumerate(pair):
            items[i]["order"] = k
        lay = {"schema": SCHEMA, "pages": {page: pl}}
        check(lay)
        return pl
    notes = [f"row {i + 1}: " + ", ".join(t for t, rs in plan if any(r in rw for r in rs)) for i, rw in enumerate(rows)]
    undrawn = [n for n in ("dashboard.head", "dashboard.kpis", "dashboard.periods", "dashboard.recent", "dashboard.upcoming",
                           "dashboard.chart") if n not in used]
    return [{"label": "As drawn", "page": page, "layout": build(False), "rows": notes, "undrawn": undrawn},
            {"label": "As drawn, equal columns", "page": page, "layout": build(True), "rows": notes, "undrawn": undrawn}]
