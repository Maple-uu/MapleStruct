"""Site themes (Phase 08.2b, D-101): the design styles the site builder offers.

A site theme is a full set of design parameters (the same registry and engine as the Phase 03–08 templates, so contrast
and compatibility checks apply) plus local font stacks in which Chinese is first-class: the Phase 08 stacks only name
Latin fonts, so every template showed its Chinese text in the same fallback face. Themes change appearance only (fonts,
colours, navigation form, component forms, density, backgrounds, charts); a site document stores just the theme id, for
the whole site (`site.theme`) or one page (`page.theme`), so switching never touches content or arrangement.

Files: registry/site-themes/<id>.json (schema ade.site-theme/0.1). Fonts are local system fonts only (Windows names
first, then macOS / Linux equivalents); nothing is downloaded.
"""
from __future__ import annotations

import colorsys
import functools
import itertools
import json
import pathlib
import re

from . import params as P
from . import theme

DIR = pathlib.Path(__file__).with_name("registry") / "site-themes"
SCHEMA = "ade.site-theme/0.1"
SAFE_FONT = re.compile(r"^[\w \-㐀-鿿]{1,60}$")
DIMENSIONS = [("nav", "导航形态与位置", "Navigation"), ("type", "字体与字号", "Typography"), ("color", "明暗与配色用法", "Light / dark and colour"),
              ("surface", "表面与圆角", "Surfaces and corners"), ("density", "信息密度", "Density"),
              ("components", "组件形态", "Component forms"), ("composition", "页面构图", "Page composition"),
              ("graphics", "图表、图标与装饰", "Charts, icons and decoration")]


class ThemeError(ValueError):
    pass


@functools.lru_cache(maxsize=1)
def _load() -> tuple:
    out = []
    for f in sorted(DIR.glob("*.json")):
        t = json.loads(f.read_text(encoding="utf-8"))
        problems = check(t)
        if problems:
            raise ThemeError(f"{f.name}: " + "; ".join(problems))
        out.append(t)
    out.sort(key=lambda t: (t.get("order", 99), t["id"]))
    return tuple(json.dumps(t, ensure_ascii=False) for t in out)


def library() -> list[dict]:
    return [json.loads(t) for t in _load()]


def ids() -> list[str]:
    return [t["id"] for t in library()]


def get(tid: str) -> dict:
    for t in library():
        if t["id"] == tid:
            return t
    raise ThemeError(f"unknown site theme {tid!r}")


def check(t: dict) -> list[str]:
    probs = []
    if t.get("schema") != SCHEMA:
        probs.append(f"schema: {SCHEMA}")
    if not re.match(r"^[a-z][a-z0-9-]{1,40}$", str(t.get("id", ""))):
        probs.append("id: lower-case letters, digits and -")
    for k in ("name", "summary", "typeLabel", "colorLabel"):
        if not (isinstance(t.get(k), dict) and t[k].get("zh") and t[k].get("en")):
            probs.append(f"{k}: {{zh, en}} text")
    p = t.get("params")
    if not isinstance(p, dict):
        return probs + ["params: object"]
    unknown = set(p) - set(P.ORDER)
    if unknown:
        probs.append(f"params: unknown {sorted(unknown)}")
    try:
        probs += [f"params: {x}" for x in P.check_compat(P.normalize(p))]
    except ValueError as e:
        probs.append(f"params: {e}")
    for role in ("body", "heading"):
        stack = (t.get("fonts") or {}).get(role)
        if not (isinstance(stack, list) and 2 <= len(stack) <= 14 and all(isinstance(x, str) and SAFE_FONT.match(x) for x in stack)):
            probs.append(f"fonts.{role}: 2–14 local font names (letters, digits, spaces, -, CJK)")
        elif stack[-1] not in ("sans-serif", "serif", "monospace"):
            probs.append(f"fonts.{role}: end with a generic family")
    return probs


def _stack(names):
    return ", ".join(x if x in ("sans-serif", "serif", "monospace") or re.match(r"^[A-Za-z-]+$", x) else f'"{x}"' for x in names)


@functools.lru_cache(maxsize=32)
def css(tid: str) -> str:
    """The theme's stylesheet: the engine's tokens (contrast-checked) + the theme's local font stacks."""
    t = get(tid)
    out = theme.compile({"template": f"site-theme:{tid}", "global": P.normalize(t["params"]), "pages": {}, "components": {}})
    fonts = (f"/* site theme {tid}: local fonts, Chinese first-class (08.2b) */\n:root {{\n"
             f"  --ade-font-sans: {_stack(t['fonts']['body'])};\n  --ade-font-heading: {_stack(t['fonts']['heading'])};\n}}\n")
    return out["css"] + fonts


def contrast_min(tid: str) -> float:
    t = get(tid)
    out = theme.compile({"template": tid, "global": P.normalize(t["params"]), "pages": {}, "components": {}})
    return min(r["ratio"] for r in out["contrast"])


def public(t: dict) -> dict:
    """What the builder needs: names, descriptions, the 8 dimensions and the stylesheet."""
    return {"id": t["id"], "name": t["name"], "summary": t["summary"], "dark": t["params"].get("theme") == "dark",
            "accent": t["params"].get("accent"), "dims": describe(t), "css": css(t["id"])}


def builder_list() -> list[dict]:
    return [public(t) for t in library()]


# ---------------------------------------------------------------- the 8 dimensions (spec §3.6)
NAV = {"sidebar": ("左侧导航", "left sidebar"), "topbar": ("顶部导航", "top bar"), "rail": ("图标窄栏", "icon rail"),
       "hybrid": ("顶栏 + 侧栏", "top bar + sidebar"), "collapsible": ("可折叠侧栏", "collapsible sidebar"), "tabs": ("顶部标签", "top tabs")}
NAV_STYLE = {"soft": ("浅色高亮", "soft highlight"), "line": ("下划线标记", "underline marker"), "contrast": ("深色底", "dark band"),
             "accent": ("主题色大色块", "accent colour block")}
CARD = {"flat": ("无框平面", "flat, no boxes"), "outline": ("细线描边", "outlined"), "raised": ("轻浮起", "slightly raised"),
        "tinted": ("填色面板", "tinted panels"), "floating": ("悬浮卡片", "floating cards"), "brutal": ("粗边硬阴影", "thick border, hard shadow")}
RADIUS = {"none": ("直角", "square"), "small": ("小圆角", "small radius"), "medium": ("中圆角", "medium radius"), "large": ("大圆角", "large radius")}
DENSITY = {"compact": ("紧凑", "compact"), "comfortable": ("适中", "comfortable"), "spacious": ("宽松", "spacious")}
LAYOUT = {"cards": ("卡片网格", "card grid"), "editorial": ("杂志式（细线分隔、窄栏）", "editorial (rules, narrow column)"),
          "panels": ("分栏面板（标题条）", "panels with header bars"), "bento": ("便当格（首个指标大色块）", "bento (lead figure in colour)"),
          "stack": ("单栏通栏", "single full-width column"), "workspace": ("分栏工作区", "split workspace"), "grid": ("规整网格", "strict grid")}
KPI = {"stat": ("大数字", "big number"), "trend": ("数字 + 趋势线", "number + sparkline"), "meter": ("进度条", "meter"), "strip": ("指标条", "strip")}
TABLE = {"standard": ("标准表格", "standard table"), "grid": ("网格表格", "gridded table"), "cards": ("卡片列表", "row cards"),
         "split": ("列表 + 详情", "list + detail"), "grouped": ("按状态分组", "grouped by status")}
FORM = {"split": ("左右分栏", "two columns"), "focused": ("单栏聚焦", "single focused column"), "stepper": ("分步", "steps"),
        "inline": ("紧凑行内", "inline"), "sectioned": ("分组", "sections")}
BUTTON = {"solid": ("实心按钮", "solid buttons"), "outline": ("描边按钮", "outline buttons"), "pill": ("胶囊按钮", "pill buttons"), "block": ("方块按钮", "block buttons")}
BADGE = {"soft": ("浅色标签", "soft badges"), "outline": ("描边标签", "outline badges"), "dot": ("圆点 + 文字", "dot + text"), "tag": ("方标签", "tags")}
CHART = {"gridded": ("带网格", "gridded"), "clean": ("无网格", "gridless"), "bold": ("粗线条", "bold")}
CHART_STYLE = {"bars": ("柱状", "bars"), "bullet": ("子弹图", "bullet"), "lollipop": ("棒棒糖图", "lollipop"), "area": ("面积图", "area")}
ICON = {"thin": ("细线图标", "thin icons"), "regular": ("常规图标", "regular icons"), "bold": ("粗线图标", "bold icons")}
BACKDROP = {"plain": ("纯色背景", "plain background"), "tint": ("暖色纸张底", "tinted paper"), "dots": ("点阵底纹", "dot pattern"), "glow": ("光晕背景", "glow")}


def _p(t):
    d = {"kpi_style": "stat", "table_layout": "standard", "form_layout": "split", "chart_style": "bars", "calendar_view": "month"}
    return d | P.normalize(t["params"])


def describe(t: dict) -> dict:
    """The theme on the 8 dimensions, in Chinese and English (for the picker and the comparison table)."""
    p = _p(t)

    def z(*pairs):
        return {"zh": " · ".join(x[0] for x in pairs), "en": " · ".join(x[1] for x in pairs)}
    return {"nav": z(NAV[p["nav"]], NAV_STYLE[p["nav_style"]]),
            "type": {"zh": t["typeLabel"]["zh"] + f" · {p['font_size']}px", "en": t["typeLabel"]["en"] + f" · {p['font_size']}px"},
            "color": t["colorLabel"], "surface": z(CARD[p["card"]], RADIUS[p["radius"]]), "density": z(DENSITY[p["density"]]),
            "components": z(KPI[p["kpi_style"]], TABLE[p["table_layout"]], FORM[p["form_layout"]], BUTTON[p["button"]], BADGE[p["badge"]]),
            "composition": z(LAYOUT[p["layout"]]), "graphics": z(CHART_STYLE[p["chart_style"]], CHART[p["chart"]], ICON[p["icon"]], BACKDROP[p["backdrop"]])}


def _usage(p):
    if p["theme"] == "dark":
        return "dark"
    if p["nav_style"] == "accent" or p["card"] in ("brutal", "tinted") or p["backdrop"] in ("dots", "glow"):
        return "bold"
    return "restrained"


def _hue(hex_):
    r, g, b = (int(hex_[i:i + 2], 16) / 255 for i in (1, 3, 5))
    return colorsys.rgb_to_hls(r, g, b)[0] * 360


def _cjk(stack):
    return next((x for x in stack if re.search(r"[㐀-鿿]|YaHei|DengXian|SimSun|SimHei|KaiTi|FangSong|YouYuan|STZhongsong|STSong", x)), None)


def difference(a: dict, b: dict) -> dict:
    """Which of the 8 dimensions differ visibly between two themes (an automatic aid; the user judges, spec §3.6)."""
    p, q = _p(a), _p(b)
    hue = abs(_hue(p["accent"]) - _hue(q["accent"]))
    radius = list(RADIUS)
    d = {"nav": p["nav"] != q["nav"] or p["nav_style"] != q["nav_style"],
         "type": _cjk(a["fonts"]["body"]) != _cjk(b["fonts"]["body"]) or _cjk(a["fonts"]["heading"]) != _cjk(b["fonts"]["heading"])
         or p["heading"] != q["heading"],
         "color": p["theme"] != q["theme"] or _usage(p) != _usage(q) or min(hue, 360 - hue) > 45,
         "surface": p["card"] != q["card"] or abs(radius.index(p["radius"]) - radius.index(q["radius"])) >= 2,
         "density": p["density"] != q["density"],
         "components": sum(p[k] != q[k] for k in ("kpi_style", "table_layout", "form_layout", "button", "badge")) >= 2,
         "composition": p["layout"] != q["layout"],
         "graphics": sum(p[k] != q[k] for k in ("chart", "chart_style", "icon", "backdrop")) >= 2}
    return d


def difference_table() -> list[dict]:
    lib = library()
    return [{"a": a["id"], "b": b["id"], "differ": [k for k, v in difference(a, b).items() if v], "count": sum(difference(a, b).values())}
            for a, b in itertools.combinations(lib, 2)]


def difference_md() -> str:
    lib = library()
    rows = difference_table()
    L = ["## 8-dimension comparison (automatic aid, D-101)", "",
         "Each pair of themes must differ visibly in at least 4 of the 8 dimensions (spec §3.6). Counts below:", "",
         "| | " + " | ".join(t["id"] for t in lib) + " |", "|---" * (len(lib) + 1) + "|"]
    m = {(r["a"], r["b"]): r["count"] for r in rows} | {(r["b"], r["a"]): r["count"] for r in rows}
    for a in lib:
        L.append(f"| {a['id']} | " + " | ".join("—" if a is b else str(m[(a["id"], b["id"])]) for b in lib) + " |")
    L += ["", f"Minimum over all pairs: **{min(r['count'] for r in rows)}** of 8.", "", "### The themes on the 8 dimensions", ""]
    L += ["| 主题 | " + " | ".join(d[1] for d in DIMENSIONS) + " |", "|---" * (len(DIMENSIONS) + 1) + "|"]
    for t in lib:
        ds = describe(t)
        L.append(f"| {t['name']['zh']} · {t['name']['en']} | " + " | ".join(ds[d[0]]["zh"] for d in DIMENSIONS) + " |")
    return "\n".join(L) + "\n"
