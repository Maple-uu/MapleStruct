"""MapleStruct site document `ade.site/0.1` (Phase 08.2, D-096): the single source of truth for a site or admin system built in the
workspace like a slide deck.

    site → pages (each one a navigation tab) → sections (horizontal bands) → blocks (content elements)
                                                                         ↘ decorations (shapes, lines, drawings)

* Blocks sit on a 24-column grid with 8 px rows. A block's height is a minimum: content that needs more room makes the row
  taller and pushes what follows down, so text is never cut off and blocks never overlap.
* Placement is stored per device. Tablet and mobile are derived automatically from the desktop arrangement (reading order,
  then flow) until the user arranges a section on that device; from then on that section keeps its own placement there.
* Decorations are free (percent of the section width, pixels down, rotation, stacking) and never take clicks.
* Text is plain text. The renderer only ever writes it with textContent, never as HTML. Links may only point at pages of
  the site, http(s) or mailto. Images are files the workspace stored after checking their bytes (asset:<hash>.<ext>).

The document lives in the design session config under the key `site`, so versions, pending changes, approval, history and
export are the session's own mechanisms; the theme (all other config keys) stays separate from the content.
"""
from __future__ import annotations

import copy
import re
import secrets

SCHEMA = "ade.site/0.1"
COLUMNS = 24
ROW_PX = 8
DEVICES = ("desktop", "tablet", "mobile")
BREAKPOINTS = {"tablet": 1023, "mobile": 639}  # max-width in CSS px; the same values as the demo stylesheet
LIMITS = {"pages": 60, "sections": 40, "blocks": 150, "decos": 150, "groups": 20, "tables": 30, "columns": 40, "rows": 2000,
          "text": 4000, "rowsY": 4000, "notifications": 20, "pathLen": 20000}

ID = re.compile(r"^[a-z][a-z0-9-]{1,39}$")
KEY = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,39}$")
ICON = re.compile(r"^[a-z][a-z0-9-]{0,30}$")
HEX = re.compile(r"^#[0-9a-fA-F]{6}$")
ASSET = re.compile(r"^asset:[0-9a-f]{16,64}\.(png|jpg|webp)$")
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
MONTH = re.compile(r"^\d{4}-\d{2}$")
PATH_D = re.compile(r"^[MLCQZmlcqz0-9 .,\-]*$")
CTRL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")

COLOR_TOKENS = ("fg", "muted", "accent", "success", "warning", "danger", "info", "surface")
TONES = ("neutral", "pending", "approved", "ordered", "received", "rejected")
ALIGN = ("left", "center", "right")
BG = ("none", "subtle", "surface", "accent", "brand")
FIELD_TYPES = ("text", "number", "date", "time", "timerange", "select", "radio", "checkbox", "textarea", "file")


class SiteError(ValueError):
    pass


# ---------------------------------------------------------------- property specs
def T(n=200):
    return ("text", n)


def E(*values):
    return ("enum", values)


def I(lo, hi):
    return ("int", lo, hi)


def N(lo=-1e15, hi=1e15):
    return ("num", lo, hi)


B = ("bool",)
COLOR = ("color",)
LINK = ("link",)
ICON_S = ("icon",)
IMAGE = ("image",)
REF = ("ref",)
KEY_S = ("key",)
DATE_S = ("date",)
MONTH_S = ("month",)
ROLES_S = ("roles",)  # D-111: who may see something (role ids of site.roles); missing or empty = everyone


def L(item, n):
    return ("list", item, n)


def NUMS(n):
    return ("nums", n)


ACTION = {"label": T(60), "icon": ICON_S, "style": E("primary", "secondary", "ghost"), "link": LINK, "message": T(200), "roles": ROLES_S}

# Block types. `size` is the default desktop size in grid units (columns, rows) for a new block; heights are minimums.
NODE_KINDS = ("task", "human", "agent", "approval", "condition", "parallel", "merge", "start", "end")
WF_NODE = {"name": T(80), "kind": E(*NODE_KINDS), "assignee": T(80), "roles": ROLES_S, "input": T(200), "output": T(200),
           "onError": E("stop", "retry", "manual"), "note": T(200)}
BLOCKS = {
    "workflow": {"cat": "data", "size": (24, 24), "label": ("工作流", "Workflow"),
                 "props": {"title": T(160), "nodes": L(WF_NODE, 60), "edges": L({"from": T(80), "to": T(80), "label": T(80)}, 60)}},
    "matches": {"cat": "data", "size": (24, 22), "label": ("能力匹配", "Capability matches"),
                "props": {"title": T(160), "source": REF}},
    "header": {"cat": "text", "size": (24, 8), "label": ("页面标题", "Page header"),
               "props": {"title": T(160), "subtitle": T(400), "actions": L(ACTION, 4)}},
    "heading": {"cat": "text", "size": (24, 5), "label": ("标题", "Heading"),
                "props": {"text": T(300), "level": E("h2", "h1", "h3"), "align": E(*ALIGN), "color": COLOR}},
    "text": {"cat": "text", "size": (12, 6), "label": ("文本", "Text"),
             "props": {"text": T(LIMITS["text"]), "size": E("md", "sm", "lg", "xl", "2xl"), "weight": E("regular", "medium", "bold"),
                       "align": E(*ALIGN), "color": COLOR, "list": E("none", "bullet", "number"), "link": LINK}},
    "kpi": {"cat": "data", "size": (6, 14), "label": ("关键指标", "Key figure"),
            "props": {"source": REF, "aggregate": E("count","sum","avg"), "metric": KEY_S, "filterKey": KEY_S, "filterValue": T(80),
                      "label": T(100), "value": T(60), "note": T(160), "trend": E("none", "up", "down"),
                      "tone": E("neutral", "good", "bad"), "spark": NUMS(60), "meter": N(0, 100),
                      "segments": L({"label": T(60), "value": N(0), "tone": E(*TONES)}, 8)}},
    "summary": {"cat": "data", "size": (24, 14), "label": ("数据摘要", "Summary"),
                "props": {"title": T(160), "note": T(240), "items": L({"label": T(100), "value": T(60)}, 8)}},
    "list": {"cat": "data", "size": (12, 36), "label": ("列表", "List"),
             "props": {"title": T(160), "linkLabel": T(60), "link": LINK,
                       "items": L({"title": T(240), "meta": T(240), "badge": T(60), "tone": E(*TONES), "value": T(60), "date": DATE_S}, 60)}},
    "table": {"cat": "data", "size": (24, 60), "label": ("表格", "Table"),
              "props": {"title": T(160), "source": REF, "columns": L({"key": KEY_S, "label": T(80), "emphasis": B, "sub": KEY_S, "roles": ROLES_S}, 30),
                        "editable": B, "search": B, "searchPlaceholder": T(120), "filter": B, "pageSize": I(3, 100), "selectable": B,
                        "batchLabel": T(60), "batchMessage": T(200), "emptyText": T(160), "ownRows": KEY_S, "editRoles": ROLES_S}},
    "chart": {"cat": "data", "size": (24, 40), "label": ("图表", "Chart"),
              "props": {"title": T(160), "note": T(240), "kind": E("bar", "line", "area", "hbar", "donut"), "source": REF,
                        "x": KEY_S, "y": KEY_S, "target": KEY_S, "yLabel": T(80), "targetLabel": T(80),
                        "agg": E("none", "sum", "count"), "by": KEY_S, "filterKey": KEY_S, "filterValue": T(80), "legend": B, "dataTable": B}},
    "form": {"cat": "form", "size": (16, 60), "label": ("表单", "Form"),
             "props": {"title": T(160), "fields": L({"id": KEY_S, "label": T(100), "type": E(*FIELD_TYPES), "required": B, "hint": T(240),
                                                     "optionsSource": REF, "valueKey": KEY_S, "filterKey": KEY_S, "filterValue": T(80),
                                                     "placeholder": T(160), "options": L(T(100), 60), "w": I(1, 12), "min": N(), "max": N(),
                                                     "roles": ROLES_S}, 40),
                       "submitLabel": T(60), "cancelLabel": T(60), "cancelLink": LINK, "successText": T(240), "review": B,
                       "reviewTitle": T(120), "confirmLabel": T(60), "changeLabel": T(60), "doneLink": LINK, "target": REF, "editRoles": ROLES_S}},
    "button": {"cat": "form", "size": (5, 5), "label": ("按钮", "Button"),
               "props": {"label": T(60), "style": E("primary", "secondary", "ghost"), "icon": ICON_S, "link": LINK, "message": T(200),
                         "align": E(*ALIGN), "full": B}},
    "calendar": {"cat": "data", "size": (16, 56), "label": ("日历", "Calendar"),
                 "props": {"title": T(160), "source": REF, "month": MONTH_S}},
    "tasks": {"cat": "data", "size": (8, 56), "label": ("任务清单", "Task list"),
              "props": {"title": T(160), "source": REF, "editRoles": ROLES_S}},
    "image": {"cat": "media", "size": (12, 30), "label": ("图片", "Image"),
              "props": {"src": IMAGE, "alt": T(300), "fit": E("cover", "contain"), "caption": T(240), "rounded": B}},
    "icon": {"cat": "media", "size": (3, 6), "label": ("图标", "Icon"),
             "props": {"name": ICON_S, "size": I(16, 160), "color": COLOR, "label": T(100), "align": E(*ALIGN)}},
    "card": {"cat": "layout", "size": (8, 22), "label": ("卡片", "Card"),
             "props": {"title": T(160), "text": T(2000), "list": E("none", "bullet", "number"), "image": IMAGE, "alt": T(240),
                       "tone": E("default", "subtle", "accent", "note"), "link": LINK, "linkLabel": T(60)}},
    "tabs": {"cat": "layout", "size": (12, 28), "label": ("标签页", "Tabs"),
             "props": {"tabs": L({"label": T(60), "text": T(2000)}, 8)}},
    "notice": {"cat": "text", "size": (12, 12), "label": ("公告", "Notice"),
               "props": {"title": T(160), "text": T(1200), "tone": E("info", "success", "warning", "danger"), "date": T(60)}},
    "divider": {"cat": "layout", "size": (24, 3), "label": ("分隔线", "Divider"), "props": {"style": E("line", "space")}},
}
# Where a table's records come from (data management): sample rows for design, a typed / imported file, or a source the
# deployment connects. `seed` ships the rows as the application's initial data; otherwise the application starts empty.
ORIGIN_KINDS = ("sample", "manual", "import", "database", "api", "agent")
ORIGIN = {"kind": E(*ORIGIN_KINDS), "file": T(160), "sheet": T(80), "importedAt": T(40), "rows": I(0, 100000),
          "mode": E("append", "update", "replace"), "key": KEY_S, "seed": B, "sync": E("manual", "reupload", "scheduled"),
          "access": E("read-write", "read-only"), "note": T(300)}
DECO_KINDS = ("rect", "ellipse", "line", "arrow", "path")
DECO_STYLE = {"fill": COLOR, "stroke": COLOR, "strokeWidth": N(0, 40), "opacity": N(0, 1), "radius": N(0, 400), "dash": B}
CATEGORIES = {"text": ("文字", "Text"), "data": ("数据", "Data"), "form": ("表单与按钮", "Forms & buttons"),
              "media": ("图片与图标", "Media"), "layout": ("容器", "Containers")}


# ---------------------------------------------------------------- helpers
def new_id(prefix: str, taken: set) -> str:
    while True:
        i = f"{prefix}-{secrets.token_hex(3)}"
        if i not in taken:
            taken.add(i)
            return i


def all_ids(doc) -> set:
    ids = set()
    for g in doc.get("groups", []):
        ids.add(g.get("id"))
    for p in doc.get("pages", []):
        ids.add(p.get("id"))
        for s in p.get("sections", []):
            ids.add(s.get("id"))
            for b in s.get("blocks", []) + s.get("decos", []):
                ids.add(b.get("id"))
    return {i for i in ids if i}


def localise(value, lang):
    """Template text is written {"zh": …, "en": …}; pick one language (anything else passes through)."""
    if isinstance(value, dict):
        if set(value) == {"zh", "en"} and all(isinstance(v, str) for v in value.values()):
            return value[lang if lang in ("zh", "en") else "zh"]
        return {k: localise(v, lang) for k, v in value.items()}
    if isinstance(value, list):
        return [localise(v, lang) for v in value]
    return value


def blocks(doc):
    for p in doc.get("pages", []):
        for s in p.get("sections", []):
            for b in s.get("blocks", []):
                yield p, s, b


def page(doc, pid):
    for p in doc.get("pages", []):
        if p.get("id") == pid:
            return p
    raise SiteError(f"unknown page {pid!r}")


# ---------------------------------------------------------------- validation
def _text(v, n, path, probs):
    if not isinstance(v, str):
        probs.append(f"{path}: text expected")
    elif len(v) > n:
        probs.append(f"{path}: longer than {n} characters")
    elif CTRL.search(v):
        probs.append(f"{path}: control characters are not allowed")


def link_problem(v, page_ids=None) -> str | None:
    if v in (None, "", {}):
        return None
    if not isinstance(v, dict) or len(v) != 1:
        return "a link is {page: id} or {url: http(s)/mailto address}"
    if "page" in v:
        if not isinstance(v["page"], str) or not ID.match(v["page"]):
            return "page link: invalid page id"
        if page_ids is not None and v["page"] not in page_ids:
            return f"page link: no page {v['page']!r}"
        return None
    u = v.get("url")
    if not isinstance(u, str) or len(u) > 2000 or CTRL.search(u) or any(c in u for c in " <>\"'`\\"):
        return "url: not a plain address"
    if not re.match(r"^(https?://[^/\s]+|mailto:[^\s@]+@[^\s@]+)", u, re.I):
        return "url: only http://, https:// and mailto: links are allowed"
    return None


def _value(v, spec, path, probs, ctx):
    kind = spec[0]
    if kind == "text":
        _text(v, spec[1], path, probs)
    elif kind == "enum":
        if v not in spec[1]:
            probs.append(f"{path}: one of {', '.join(map(str, spec[1]))}")
    elif kind == "int":
        if not isinstance(v, int) or isinstance(v, bool) or not spec[1] <= v <= spec[2]:
            probs.append(f"{path}: whole number {spec[1]}…{spec[2]}")
    elif kind == "num":
        if v is not None and (not isinstance(v, (int, float)) or isinstance(v, bool) or not spec[1] <= v <= spec[2]):
            probs.append(f"{path}: number {spec[1]:g}…{spec[2]:g}")
    elif kind == "bool":
        if not isinstance(v, bool):
            probs.append(f"{path}: true or false")
    elif kind == "color":
        if not (v in ("", None) or v in COLOR_TOKENS or (isinstance(v, str) and HEX.match(v))):
            probs.append(f"{path}: a theme colour ({', '.join(COLOR_TOKENS)}) or #rrggbb")
    elif kind == "link":
        msg = link_problem(v)
        if msg:
            probs.append(f"{path}: {msg}")
        elif isinstance(v, dict) and "page" in v:
            ctx["links"].append((path, v["page"]))
    elif kind == "icon":
        if not (v in ("", None) or (isinstance(v, str) and ICON.match(v))):
            probs.append(f"{path}: icon name")
    elif kind == "image":
        if not (v in ("", None) or (isinstance(v, str) and ASSET.match(v))):
            probs.append(f"{path}: images are stored by the workspace (asset:<hash>.png|jpg|webp)")
    elif kind == "ref":
        if not (v in ("", None) or (isinstance(v, str) and ID.match(v))):
            probs.append(f"{path}: data table id")
    elif kind == "key":
        if not (v in ("", None) or (isinstance(v, str) and KEY.match(v))):
            probs.append(f"{path}: column key")
    elif kind == "date":
        if not (v in ("", None) or (isinstance(v, str) and DATE.match(v))):
            probs.append(f"{path}: date YYYY-MM-DD")
    elif kind == "month":
        if not (v in ("", None) or (isinstance(v, str) and MONTH.match(v))):
            probs.append(f"{path}: month YYYY-MM")
    elif kind == "roles":
        _roles(v, path, probs, ctx.get("roles", set()))
    elif kind == "nums":
        if not isinstance(v, list) or len(v) > spec[1] or not all(x is None or (isinstance(x, (int, float)) and not isinstance(x, bool)) for x in v):
            probs.append(f"{path}: up to {spec[1]} numbers")
    elif kind == "list":
        if not isinstance(v, list) or len(v) > spec[2]:
            probs.append(f"{path}: list of up to {spec[2]}")
            return
        for i, it in enumerate(v):
            if isinstance(spec[1], dict):
                _props(it, spec[1], f"{path}[{i}]", probs, ctx)
            else:
                _value(it, spec[1], f"{path}[{i}]", probs, ctx)


def _props(v, specs, path, probs, ctx):
    if not isinstance(v, dict):
        probs.append(f"{path}: object expected")
        return
    for k, x in v.items():
        if k not in specs:
            probs.append(f"{path}: unknown property {k!r}")
        else:
            _value(x, specs[k], f"{path}.{k}", probs, ctx)


def _place(pl, path, probs, deco=False):
    if not isinstance(pl, dict) or "desktop" not in pl or not set(pl) <= set(DEVICES):
        probs.append(f"{path}: placement per device (desktop required)")
        return
    for dev, p in pl.items():
        q = f"{path}.{dev}"
        if not isinstance(p, dict):
            probs.append(f"{q}: object expected")
            continue
        if deco:
            want = {"x": (-100, 200), "y": (-2000, 40000), "w": (0.1, 400), "h": (1, 8000), "r": (-360, 360)}
            if not {"x", "y", "w", "h"} <= set(p) or not set(p) <= set(want):
                probs.append(f"{q}: x, y, w, h (and r)")
                continue
            for k, (lo, hi) in want.items():
                if k in p and (not isinstance(p[k], (int, float)) or isinstance(p[k], bool) or not lo <= p[k] <= hi):
                    probs.append(f"{q}.{k}: {lo}…{hi}")
        else:
            if set(p) != {"x", "y", "w", "h"} or not all(isinstance(p[k], int) and not isinstance(p[k], bool) for k in p):
                probs.append(f"{q}: whole-number x, y, w, h")
                continue
            if not (0 <= p["x"] < COLUMNS and 1 <= p["w"] <= COLUMNS and p["x"] + p["w"] <= COLUMNS):
                probs.append(f"{q}: x + w must fit {COLUMNS} columns")
            if not (0 <= p["y"] <= LIMITS["rowsY"] and 1 <= p["h"] <= 600):
                probs.append(f"{q}: y 0…{LIMITS['rowsY']}, h 1…600 rows")


def _common(o, path, probs, ids, allowed):
    if not isinstance(o, dict):
        probs.append(f"{path}: object expected")
        return False
    extra = set(o) - allowed
    if extra:
        probs.append(f"{path}: unknown keys {sorted(extra)}")
    i = o.get("id")
    if not isinstance(i, str) or not ID.match(i):
        probs.append(f"{path}.id: lower-case id (a-z, 0-9, -), 2…40 characters")
    elif i in ids:
        probs.append(f"{path}.id: duplicate id {i!r}")
    else:
        ids.add(i)
    if "name" in o:
        _text(o["name"], 100, f"{path}.name", probs)
    if "hidden" in o and (not isinstance(o["hidden"], list) or not set(o["hidden"]) <= set(DEVICES)):
        probs.append(f"{path}.hidden: list of devices")
    if "locked" in o and not isinstance(o["locked"], bool):
        probs.append(f"{path}.locked: true or false")
    if "group" in o and not (o["group"] is None or (isinstance(o["group"], str) and ID.match(o["group"]))):
        probs.append(f"{path}.group: group id")
    return True


def _tables(data, probs):
    if not isinstance(data, dict) or not set(data) <= {"today", "tables"}:
        probs.append("data: {today, tables}")
        return {}
    if "today" in data and not (isinstance(data["today"], str) and DATE.match(data["today"])):
        probs.append("data.today: YYYY-MM-DD")
    tabs = data.get("tables", {})
    if not isinstance(tabs, dict) or len(tabs) > LIMITS["tables"]:
        probs.append(f"data.tables: up to {LIMITS['tables']} tables")
        return {}
    out = {}
    for tid, t in tabs.items():
        q = f"data.tables.{tid}"
        if not isinstance(tid, str) or not ID.match(tid) or not isinstance(t, dict):
            probs.append(f"{q}: table id and object")
            continue
        extra = set(t) - {"name", "columns", "rows", "statuses", "origin"}
        if extra:
            probs.append(f"{q}: unknown keys {sorted(extra)}")
        _text(t.get("name", ""), 100, f"{q}.name", probs)
        if "origin" in t:
            _props(t["origin"], ORIGIN, f"{q}.origin", probs, {"links": [], "roles": set()})
        cols = t.get("columns", [])
        if not isinstance(cols, list) or not 1 <= len(cols) <= LIMITS["columns"]:
            probs.append(f"{q}.columns: 1…{LIMITS['columns']} columns")
            continue
        keys = []
        for i, c in enumerate(cols):
            cq = f"{q}.columns[{i}]"
            if not isinstance(c, dict) or not set(c) <= {"key", "label", "type", "format"} or not isinstance(c.get("key"), str) or not KEY.match(c["key"]):
                probs.append(f"{cq}: {{key, label, type, format}}")
                continue
            if c["key"] in keys:
                probs.append(f"{cq}: duplicate key {c['key']!r}")
            keys.append(c["key"])
            _text(c.get("label", ""), 80, f"{cq}.label", probs)
            if c.get("type", "text") not in ("text", "number", "date", "time", "status", "bool"):
                probs.append(f"{cq}.type: text, number, date, time, status or bool")
            fm = c.get("format")
            if fm is not None and (not isinstance(fm, dict) or not set(fm) <= {"prefix", "suffix", "min", "max"}
                                   or any(not isinstance(fm.get(k, ""), str) or len(fm.get(k, "")) > 12 for k in ("prefix", "suffix"))
                                   or any(not isinstance(fm.get(k, 0), int) or not 0 <= fm.get(k, 0) <= 6 for k in ("min", "max"))):
                probs.append(f"{cq}.format: {{prefix, suffix, min, max}}")
        sts = t.get("statuses", [])
        if not isinstance(sts, list) or len(sts) > 20 or not all(
                isinstance(s, dict) and set(s) <= {"key", "label", "tone"} and isinstance(s.get("key"), str) and KEY.match(s["key"])
                and s.get("tone", "neutral") in TONES and isinstance(s.get("label", ""), str) and len(s.get("label", "")) <= 60 for s in sts):
            probs.append(f"{q}.statuses: up to 20 {{key, label, tone}}")
        rows = t.get("rows", [])
        if not isinstance(rows, list) or len(rows) > LIMITS["rows"]:
            probs.append(f"{q}.rows: up to {LIMITS['rows']} rows")
            continue
        for i, r in enumerate(rows):
            if not isinstance(r, dict) or not set(r) <= set(keys):
                probs.append(f"{q}.rows[{i}]: values for the table's columns only")
                break
            bad = [k for k, v in r.items() if not (v is None or isinstance(v, (int, float, bool)) or (isinstance(v, str) and len(v) <= 1000 and not CTRL.search(v)))]
            if bad:
                probs.append(f"{q}.rows[{i}]: plain values only ({bad[0]})")
                break
        out[tid] = keys
    return out


def _roles(v, path, probs, known):
    if v is None:
        return
    if not isinstance(v, list) or len(v) > 12 or not all(isinstance(x, str) for x in v):
        probs.append(f"{path}: a list of role ids")
        return
    bad = [x for x in v if x not in known]
    if bad:
        probs.append(f"{path}: no role {bad[0]!r} (roles: {', '.join(sorted(known)) or 'none defined'})")


def visible_to(o, role) -> bool:
    """D-111: may this role see a page, section, block, column, field or action? No roles listed = everyone."""
    rs = (o or {}).get("roles") or []
    return not role or not rs or role in rs


def _theme_ids() -> list[str]:
    from . import site_themes
    return site_themes.ids()


def _theme_ok(v) -> bool:
    return isinstance(v, str) and v in _theme_ids()


def validate(doc) -> list[str]:
    """Structural and safety problems (an empty list means the document can be stored and rendered)."""
    probs: list[str] = []
    if not isinstance(doc, dict):
        return ["site: object expected"]
    allowed = {"schema", "name", "subtitle", "user", "lang", "home", "groups", "notifications", "search", "data", "pages", "theme", "roles"}
    extra = set(doc) - allowed
    if extra:
        probs.append(f"site: unknown keys {sorted(extra)}")
    if doc.get("schema") != SCHEMA:
        probs.append(f"site.schema: {SCHEMA}")
    for k, n in (("name", 80), ("subtitle", 160), ("user", 80)):
        _text(doc.get(k, ""), n, f"site.{k}", probs)
    if doc.get("lang", "zh") not in ("zh", "en"):
        probs.append("site.lang: zh or en")
    # Phase 08.2b: a site theme (whole site) and per-page themes. Only the id is stored; it must name a theme of the
    # local library (src/maplestruct/registry/site-themes). Themes only change appearance, never content (D-101).
    if "theme" in doc and not _theme_ok(doc["theme"]):
        probs.append(f"site.theme: one of {', '.join(_theme_ids())}")
    ids: set = set()
    ctx = {"links": []}
    # D-111: roles (account types such as administrator / employee); everything may name who can see it
    roles = doc.get("roles", [])
    rids: set = set()
    if not isinstance(roles, list) or len(roles) > 12:
        probs.append("site.roles: up to 12 roles")
        roles = []
    for i, r in enumerate(roles):
        q = f"roles[{i}]"
        if not isinstance(r, dict) or not set(r) <= {"id", "name", "user", "home"}:
            probs.append(f"{q}: {{id, name, user, home}}")
            continue
        if not isinstance(r.get("id"), str) or not ID.match(r["id"]) or r["id"] in rids:
            probs.append(f"{q}.id: unique lower-case id")
            continue
        rids.add(r["id"])
        _text(r.get("name", ""), 40, f"{q}.name", probs)
        if not str(r.get("name") or "").strip():
            probs.append(f"{q}.name: required")
        _text(r.get("user", ""), 80, f"{q}.user", probs)
    ctx["roles"] = rids
    groups = doc.get("groups", [])
    if not isinstance(groups, list) or len(groups) > LIMITS["groups"]:
        probs.append(f"site.groups: up to {LIMITS['groups']}")
        groups = []
    for i, g in enumerate(groups):
        if _common(g, f"groups[{i}]", probs, ids, {"id", "label"}):
            _text(g.get("label", ""), 60, f"groups[{i}].label", probs)
    gids = {g.get("id") for g in groups if isinstance(g, dict)}
    nots = doc.get("notifications", [])
    if not isinstance(nots, list) or len(nots) > LIMITS["notifications"]:
        probs.append(f"site.notifications: up to {LIMITS['notifications']}")
    else:
        for i, n in enumerate(nots):
            _props(n, {"title": T(200), "meta": T(200)}, f"notifications[{i}]", probs, ctx)
    if "search" in doc:
        _props(doc["search"], {"enabled": B, "placeholder": T(120)}, "site.search", probs, ctx)
    tables = _tables(doc.get("data", {}), probs)
    pages = doc.get("pages")
    if not isinstance(pages, list) or not 1 <= len(pages) <= LIMITS["pages"]:
        probs.append(f"site.pages: 1…{LIMITS['pages']} pages")
        return probs
    pids = set()
    for pi, p in enumerate(pages):
        q = f"pages[{pi}]"
        if not _common(p, q, probs, ids, {"id", "title", "nav", "icon", "hidden", "group", "width", "bg", "scope", "sections", "theme", "roles"}):
            continue
        _roles(p.get("roles"), f"{q}.roles", probs, rids)
        pids.add(p.get("id"))
        _text(p.get("title", ""), 120, f"{q}.title", probs)
        _text(p.get("nav", ""), 60, f"{q}.nav", probs)
        if not str(p.get("nav") or p.get("title") or "").strip():
            probs.append(f"{q}: a page needs a navigation name or a title")
        _value(p.get("icon", ""), ICON_S, f"{q}.icon", probs, ctx)
        if "hidden" in p and not isinstance(p["hidden"], bool):
            probs.append(f"{q}.hidden: true or false (hidden from the navigation)")
        if p.get("group") not in (None, "") and p.get("group") not in gids:
            probs.append(f"{q}.group: no group {p.get('group')!r}")
        if p.get("width", "standard") not in ("narrow", "standard", "full"):
            probs.append(f"{q}.width: narrow, standard or full")
        if not (p.get("bg", "none") in BG or HEX.match(str(p.get("bg")))):
            probs.append(f"{q}.bg: {', '.join(BG)} or #rrggbb")
        if "scope" in p and not (isinstance(p["scope"], str) and ID.match(p["scope"])):
            probs.append(f"{q}.scope: design scope name")
        if "theme" in p and not _theme_ok(p["theme"]):
            probs.append(f"{q}.theme: one of {', '.join(_theme_ids())}")
        secs = p.get("sections", [])
        if not isinstance(secs, list) or len(secs) > LIMITS["sections"]:
            probs.append(f"{q}.sections: up to {LIMITS['sections']}")
            continue
        for si, s in enumerate(secs):
            sq = f"{q}.sections[{si}]"
            if not _common(s, sq, probs, ids, {"id", "name", "bg", "pad", "minH", "blocks", "decos", "roles"}):
                continue
            _roles(s.get("roles"), f"{sq}.roles", probs, rids)
            if not (s.get("bg", "none") in BG or HEX.match(str(s.get("bg")))):
                probs.append(f"{sq}.bg: {', '.join(BG)} or #rrggbb")
            if s.get("pad", "none") not in ("none", "s", "m", "l"):
                probs.append(f"{sq}.pad: none, s, m or l")
            if "minH" in s and (not isinstance(s["minH"], int) or not 0 <= s["minH"] <= 600):
                probs.append(f"{sq}.minH: 0…600 rows")
            bl = s.get("blocks", [])
            if not isinstance(bl, list) or len(bl) > LIMITS["blocks"]:
                probs.append(f"{sq}.blocks: up to {LIMITS['blocks']}")
                bl = []
            for bi, b in enumerate(bl):
                bq = f"{sq}.blocks[{bi}]"
                if not _common(b, bq, probs, ids, {"id", "name", "type", "props", "place", "hidden", "locked", "group", "roles"}):
                    continue
                _roles(b.get("roles"), f"{bq}.roles", probs, rids)
                spec = BLOCKS.get(b.get("type"))
                if not spec:
                    probs.append(f"{bq}.type: one of {', '.join(BLOCKS)}")
                    continue
                _props(b.get("props", {}), spec["props"], f"{bq}.props", probs, ctx)
                _place(b.get("place"), f"{bq}.place", probs)
            dl = s.get("decos", [])
            if not isinstance(dl, list) or len(dl) > LIMITS["decos"]:
                probs.append(f"{sq}.decos: up to {LIMITS['decos']}")
                dl = []
            for di, d in enumerate(dl):
                dq = f"{sq}.decos[{di}]"
                if not _common(d, dq, probs, ids, {"id", "name", "kind", "style", "d", "layer", "place", "hidden", "locked", "group"}):
                    continue
                if d.get("kind") not in DECO_KINDS:
                    probs.append(f"{dq}.kind: one of {', '.join(DECO_KINDS)}")
                if d.get("layer", "back") not in ("back", "front"):
                    probs.append(f"{dq}.layer: back or front")
                _props(d.get("style", {}), DECO_STYLE, f"{dq}.style", probs, ctx)
                if d.get("kind") == "path":
                    pd = d.get("d")
                    if not isinstance(pd, str) or len(pd) > LIMITS["pathLen"] or not PATH_D.match(pd):
                        probs.append(f"{dq}.d: path data (M, L, C, Q, Z and numbers only)")
                elif "d" in d:
                    probs.append(f"{dq}.d: only drawings have path data")
                _place(d.get("place"), f"{dq}.place", probs, deco=True)
    if doc.get("home") not in pids:
        probs.append("site.home: must name one of the pages")
    for i, r in enumerate(roles):
        if isinstance(r, dict) and r.get("home") not in (None, "") and r.get("home") not in pids:
            probs.append(f"roles[{i}].home: no page {r.get('home')!r}")
    for path, target in ctx["links"]:
        if target not in pids:
            probs.append(f"{path}: no page {target!r}")
    return probs


def check(doc):
    probs = validate(doc)
    if probs:
        raise SiteError("; ".join(probs[:8]) + (f" (+{len(probs) - 8} more)" if len(probs) > 8 else ""))
    return doc


def lint(doc) -> list[str]:
    """Things that render but are probably not intended (a chart whose column was deleted, …). Never blocks saving."""
    out = []
    tables = {k: {c["key"] for c in t.get("columns", [])} for k, t in doc.get("data", {}).get("tables", {}).items()}
    for p, s, b in blocks(doc):
        pr = b.get("props", {})
        where = f"{p.get('nav') or p.get('title')} › {b.get('name') or b['type']}"
        src = pr.get("source")
        if src and src not in tables:
            out.append(f"{where}: data table {src!r} does not exist")
            continue
        for k in ("x", "y", "target", "by"):
            if src and pr.get(k) and pr[k] not in tables[src]:
                out.append(f"{where}: column {pr[k]!r} is not in {src!r}")
        for c in pr.get("columns", []) if b["type"] == "table" else []:
            if src and c.get("key") not in tables[src]:
                out.append(f"{where}: column {c.get('key')!r} is not in {src!r}")
        if b["type"] == "image" and not pr.get("alt") and pr.get("src"):
            out.append(f"{where}: image without a text alternative")
        if b["type"] == "workflow":
            from .deployment.business import graph
            try:
                graph(pr.get("edges", []), pr.get("nodes", []))
            except ValueError as exc:
                out.append(f"{where}: {exc}")
    pages = {p["id"]: p for p in doc.get("pages", [])}
    for r in doc.get("roles", []) or []:
        seen = [p for p in pages.values() if visible_to(p, r["id"]) and not p.get("hidden")]
        if not seen:
            out.append(f"role {r.get('name')}: sees no page")
        if r.get("home") and r["home"] in pages and not visible_to(pages[r["home"]], r["id"]):
            out.append(f"role {r.get('name')}: its home page is hidden from it")
    return out


# ---------------------------------------------------------------- summary of changes (for review / version history)
def _texts(b):
    out = []

    def walk(v):
        if isinstance(v, str):
            out.append(v)
        elif isinstance(v, list):
            for x in v:
                walk(x)
        elif isinstance(v, dict):
            for x in v.values():
                walk(x)
    walk(b.get("props", {}))
    return out


def summary_diff(a, b) -> list[dict]:
    """Human-readable change list between two site documents, in the session's diff format."""
    a = a or {"pages": []}
    b = b or {"pages": []}
    out = []

    def row(param, frm, to):
        out.append({"scope": "site", "param": param, "from": frm, "to": to})
    for k in ("name", "subtitle", "user", "home", "theme"):
        if a.get(k) != b.get(k):
            row(k, a.get(k), b.get(k))
    if (a.get("roles") or []) != (b.get("roles") or []):
        row("roles", " / ".join(r.get("name", "") for r in a.get("roles") or []) or None, " / ".join(r.get("name", "") for r in b.get("roles") or []) or None)
    pa = {p["id"]: p for p in a.get("pages", [])}
    pb = {p["id"]: p for p in b.get("pages", [])}
    label = lambda p: p.get("nav") or p.get("title") or p["id"]  # noqa: E731
    for pid in pb:
        if pid not in pa:
            row("page added", None, label(pb[pid]))
    for pid in pa:
        if pid not in pb:
            row("page removed", label(pa[pid]), None)
    if [p for p in pa if p in pb] != [p for p in pb if p in pa]:
        row("page order", " / ".join(label(pa[p]) for p in pa if p in pb), " / ".join(label(pb[p]) for p in pb if p in pa))
    for pid in pb:
        if pid not in pa:
            continue
        x, y = pa[pid], pb[pid]
        for k in ("nav", "title", "icon", "hidden", "group", "width", "bg", "theme", "roles"):
            if x.get(k) != y.get(k):
                row(f"{label(y)} · {k}", x.get(k), y.get(k))
        sx = {s["id"]: s for s in x.get("sections", [])}
        sy = {s["id"]: s for s in y.get("sections", [])}
        added = [s for s in sy if s not in sx]
        removed = [s for s in sx if s not in sy]
        if added:
            row(f"{label(y)} · sections added", None, len(added))
        if removed:
            row(f"{label(y)} · sections removed", len(removed), None)
        bx = {bk["id"]: bk for s in x.get("sections", []) for bk in s.get("blocks", []) + s.get("decos", [])}
        by = {bk["id"]: bk for s in y.get("sections", []) for bk in s.get("blocks", []) + s.get("decos", [])}
        n_add = sum(1 for i in by if i not in bx)
        n_del = sum(1 for i in bx if i not in by)
        n_txt = sum(1 for i in by if i in bx and _texts(by[i]) != _texts(bx[i]))
        n_pos = sum(1 for i in by if i in bx and by[i].get("place") != bx[i].get("place"))
        n_oth = sum(1 for i in by if i in bx and _texts(by[i]) == _texts(bx[i]) and by[i].get("place") == bx[i].get("place") and by[i] != bx[i])
        for what, n in (("elements added", n_add), ("elements removed", n_del), ("text edited", n_txt), ("moved or resized", n_pos), ("other element settings", n_oth)):
            if n:
                row(f"{label(y)} · {what}", None, n)
        if [s for s in sx if s in sy] != [s for s in sy if s in sx]:
            row(f"{label(y)} · section order", None, "changed")
    if a.get("data") != b.get("data"):
        row("sample data", None, "changed")
    return out


def stats(doc) -> dict:
    n_b = sum(len(s.get("blocks", [])) for p in doc.get("pages", []) for s in p.get("sections", []))
    n_d = sum(len(s.get("decos", [])) for p in doc.get("pages", []) for s in p.get("sections", []))
    return {"pages": len(doc.get("pages", [])), "sections": sum(len(p.get("sections", [])) for p in doc.get("pages", [])),
            "blocks": n_b, "decorations": n_d, "tables": len(doc.get("data", {}).get("tables", {}))}


# ---------------------------------------------------------------- templates
def registry() -> dict:
    """Everything the builder needs to know about the document format (sent once with the workspace state)."""
    from . import site_templates as ST

    def spec(s):
        if s[0] == "list":
            return {"kind": "list", "max": s[2], "item": {k: spec(v) for k, v in s[1].items()} if isinstance(s[1], dict) else spec(s[1])}
        out = {"kind": s[0]}
        if s[0] == "text":
            out["max"] = s[1]
        elif s[0] == "enum":
            out["values"] = list(s[1])
        elif s[0] in ("int", "num"):
            out["min"], out["max"] = s[1], s[2]
        elif s[0] == "nums":
            out["max"] = s[1]
        return out
    return {"schema": SCHEMA, "columns": COLUMNS, "row": ROW_PX, "breakpoints": BREAKPOINTS, "devices": list(DEVICES), "defaultRoles": ST.DEFAULT_ROLES,
            "colorTokens": list(COLOR_TOKENS), "tones": list(TONES), "fieldTypes": list(FIELD_TYPES), "decoKinds": list(DECO_KINDS),
            "nodeKinds": list(NODE_KINDS), "originKinds": list(ORIGIN_KINDS), "rolePresets": ST.ROLE_PRESETS,
            "categories": {k: {"zh": v[0], "en": v[1]} for k, v in CATEGORIES.items()},
            "blocks": {k: {"cat": v["cat"], "size": list(v["size"]), "label": {"zh": v["label"][0], "en": v["label"][1]},
                           "props": {p: spec(s) for p, s in v["props"].items()}, "defaults": ST.BLOCK_DEFAULTS.get(k, {})}
                       for k, v in BLOCKS.items()},
            "sections": ST.SECTIONS, "pages": ST.PAGES, "sampleTables": ST.SAMPLE_TABLES}


def fit_roles(props: dict, doc: dict) -> dict:
    """Templates suggest who may change data (editRoles) and who acts on a workflow step (nodes[].roles); only the
    account types the system has are kept, and none left means no restriction. builder-core.js Ops.fitRoles does the same."""
    have = {r.get("id") for r in doc.get("roles") or []}

    def keep(o, key):
        if key in o:
            k = [x for x in o[key] if x in have]
            if k:
                o[key] = k
            else:
                del o[key]
    keep(props, "editRoles")
    for n in props.get("nodes") or []:
        keep(n, "roles")
    return props


def instantiate_section(tpl_id: str, doc: dict, lang: str | None = None) -> tuple[dict, dict]:
    """A new section from a section template: fresh ids, one language. Returns (section, sample tables it needs)."""
    from . import site_templates as ST
    lang = lang or doc.get("lang", "zh")
    tpl = ST.SECTIONS.get(tpl_id)
    if not tpl:
        raise SiteError(f"unknown section template {tpl_id!r} (one of {', '.join(ST.SECTIONS)})")
    taken = all_ids(doc)
    sec = {"id": new_id("s", taken), "name": localise(tpl["name"], lang), "blocks": [], "decos": []}
    for k in ("bg", "pad", "minH"):
        if k in tpl:
            sec[k] = tpl[k]
    for b in tpl["blocks"]:
        props = fit_roles(localise(copy.deepcopy(ST.BLOCK_DEFAULTS.get(b["type"], {})), lang) | localise(copy.deepcopy(b.get("props", {})), lang), doc)
        x, y, w, h = b["at"]
        sec["blocks"].append({"id": new_id("b", taken), "name": localise(b.get("name", BLOCKS[b["type"]]["label"][0 if lang == "zh" else 1]), lang),
                              "type": b["type"], "props": props, "place": {"desktop": {"x": x, "y": y, "w": w, "h": h}}})
    need = {t: localise(copy.deepcopy(ST.SAMPLE_TABLES[t]), lang) for t in tpl.get("tables", []) if t not in doc.get("data", {}).get("tables", {})}
    return sec, need


def add_page(doc: dict, tpl_id: str = "blank", name: str | None = None, lang: str | None = None) -> dict:
    """Add a page from a page template (used by the CLI and tests; the builder does the same in the browser)."""
    from . import site_templates as ST
    lang = lang or doc.get("lang", "zh")
    tpl = ST.PAGES.get(tpl_id)
    if not tpl:
        raise SiteError(f"unknown page template {tpl_id!r} (one of {', '.join(ST.PAGES)})")
    taken = all_ids(doc)
    title = name or localise(tpl["name"], lang)
    p = {"id": new_id("p", taken), "title": title, "nav": title, "icon": tpl.get("icon", "page"), "width": tpl.get("width", "standard"), "sections": []}
    doc["pages"].append(p)
    for sid in tpl["sections"]:
        sec, need = instantiate_section(sid, doc, lang)
        if sec["blocks"] and sec["blocks"][0]["type"] == "header":
            if name:
                sec["blocks"][0]["props"]["title"] = name
            if tpl.get("subtitle"):
                sec["blocks"][0]["props"]["subtitle"] = localise(tpl["subtitle"], lang)
        p["sections"].append(sec)
        doc.setdefault("data", {}).setdefault("tables", {}).update(need)
    have = {r.get("id") for r in doc.get("roles") or []}
    keep = [r for r in tpl.get("roles") or [] if r in have]  # D-111: suggested roles, those the site has (none = everyone)
    if keep:
        p["roles"] = keep
    return p


def blank_site(lang="zh", name=None) -> dict:
    doc = {"schema": SCHEMA, "name": name or ("我的网站" if lang == "zh" else "My site"), "subtitle": "", "user": "",
           "lang": lang, "home": "", "groups": [], "notifications": [], "search": {"enabled": False, "placeholder": ""},
           "data": {"tables": {}}, "pages": []}
    p = add_page(doc, "blank", "首页" if lang == "zh" else "Home", lang)
    p["icon"] = "home"
    doc["home"] = p["id"]
    return doc
