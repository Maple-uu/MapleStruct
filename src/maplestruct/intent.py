"""Deterministic natural-language → design-change parser (English + Chinese keywords).

Returns {"ops": [...], "scope": ..., "unmatched": [...], "notes": [...]}. It never guesses: phrases it cannot map
are reported in `unmatched` so the agent (or user) can restate them as explicit operations. Relative requests
("bigger text") are emitted as {"step": ±1} and resolved against the current design by the session.
"""
from __future__ import annotations

import re

from . import params as P

PAGE_WORDS = {"dashboard": ["dashboard", "overview", "总览", "首页", "仪表盘"],
              "orders": ["orders page", "order page", "purchase orders", "orders", "订单", "采购单"],
              "request": ["request page", "form page", "new request", "申请页", "表单页", "申请"],
              "schedule": ["schedule", "calendar page", "日程", "日历页"],
              "analytics": ["analytics", "spend analytics", "分析页", "分析"]}
COMPONENT_WORDS = {"table": ["table", "tables", "表格"], "chart": ["chart", "charts", "图表"], "card": ["card", "cards", "卡片"],
                   "form": ["form", "forms", "表单"], "nav": ["navigation", "nav", "导航"],
                   "kpi": ["kpi", "key figure", "指标卡", "关键指标"], "calendar": ["calendar", "日历"]}
# Phase 08: "keep the colours and fonts, …" / "保持现在的颜色和字体，…" — a kept part is reported, never changed and never
# "unmatched". The clause runs to the next comma/semicolon/full stop.
KEEP = re.compile(r"(?:\bkeep\b|\bleave\b|保持|保留|不要改|别改|不改)[^,;.，；。]*")
ONLY = re.compile(r"\bonly\b|\bjust\b|只|仅")
COLORS = {"blue": "#3b5bdb", "蓝": "#3b5bdb", "teal": "#0b7285", "青": "#0b7285", "cyan": "#1098ad", "green": "#2b8a3e",
          "绿": "#2b8a3e", "purple": "#7048e8", "violet": "#7048e8", "紫": "#7048e8", "red": "#c92a2a", "红": "#c92a2a",
          "orange": "#e67700", "橙": "#e67700", "pink": "#c2255c", "粉": "#c2255c", "terracotta": "#b4532a"}
# (param, value | step, patterns)
RULES = [
    # structural style (Phase 03.1)
    ("layout", "editorial", [r"\beditorial\b", r"\bmagazine\b", r"no boxes", r"杂志", r"报刊", r"编辑风"]),
    ("layout", "bento", [r"\bbento\b", r"便当", r"拼贴"]),
    ("layout", "panels", [r"(?<!details )(?<!detail )(?<!side )(?<!inspector )\bpanels?\b", r"\bconsole\b", r"(?<!详情)面板", r"控制台"]),
    ("layout", "stack", [r"single column", r"one column", r"单栏", r"单列"]),
    ("layout", "cards", [r"card grid", r"卡片网格"]),
    ("layout", "workspace", [r"\bworkspace\b", r"inspector (column|panel)", r"two[- ]column (layout|page|dashboard)", r"工作区", r"双栏"]),
    ("layout", "grid", [r"12[- ]column", r"grid layout", r"dashboard grid", r"网格布局", r"十二栏"]),
    ("card", "brutal", [r"\bbrutal", r"粗野", r"硬阴影"]),
    ("card", "flat", [r"no (cards|boxes)", r"without (cards|boxes)", r"去掉卡片", r"无卡片"]),
    ("card", "tinted", [r"tinted (cards|tiles)", r"色块卡片"]),
    ("nav_style", "contrast", [r"dark (sidebar|nav|navigation|rail|top ?bar)", r"(深色|黑色)(导航|侧栏|侧边栏|顶栏)"]),
    ("nav_style", "accent", [r"(accent|colou?red|brand) (sidebar|nav|navigation)", r"(彩色|品牌色|主色)(导航|侧栏|侧边栏)"]),
    ("nav_style", "line", [r"\bunderline", r"下划线"]),
    ("heading", "display", [r"display headings?", r"big(ger)? headings?", r"large headings?", r"大标题"]),
    ("heading", "caps", [r"\buppercase\b", r"all caps", r"大写"]),
    ("heading", "heavy", [r"heavy headings?", r"bold(er)? headings?", r"粗标题", r"标题.*粗"]),
    ("button", "pill", [r"\bpill", r"胶囊"]),
    ("button", "outline", [r"outline buttons?", r"ghost buttons?", r"描边按钮"]),
    ("button", "block", [r"block buttons?", r"方块按钮"]),
    ("badge", "dot", [r"dot (badges?|status)", r"圆点"]),
    ("badge", "tag", [r"tag (badges?|labels?)", r"标签式"]),
    ("badge", "outline", [r"outline (badges?|tags?|labels?)", r"描边标签"]),
    ("backdrop", "dots", [r"dotted background", r"dot grid", r"点阵"]),
    ("backdrop", "glow", [r"\bglow\b", r"gradient background", r"渐变背景", r"光晕"]),
    ("backdrop", "tint", [r"tinted background", r"\bpaper\b", r"纸张"]),
    ("theme", "dark", [r"\bdark\b(?! (sidebar|nav|navigation|rail|top ?bar))", r"深色(?!导航|侧栏|侧边栏|顶栏)", r"暗色", r"夜间", r"黑色主题"]),
    ("theme", "light", [r"\blight (mode|theme)\b", r"浅色", r"亮色", r"白色主题"]),
    ("density", "compact", [r"\bcompact\b", r"\bdenser\b", r"more dense", r"紧凑", r"更密"]),
    ("density", "spacious", [r"\bspacious\b", r"roomier rows", r"taller rows", r"宽松", r"行高.*大"]),
    ("density", "comfortable", [r"\bcomfortable\b", r"舒适"]),
    ("spacing", "tight", [r"tighter spacing", r"less (white)?space", r"间距.*小", r"更紧(?!凑)"]),
    ("spacing", "airy", [r"more (white)?space", r"\bairy\b", r"more breathing", r"留白", r"间距.*大"]),
    ("radius", "none", [r"square corners", r"sharp corners", r"no round", r"直角", r"无圆角"]),
    ("radius", "large", [r"very round", r"much rounder", r"大圆角", r"更圆"]),
    ("radius", "medium", [r"\brounder\b", r"more rounded", r"\brounded\b", r"圆角"]),
    ("shadow", "none", [r"no shadow", r"remove shadow", r"without shadow", r"\bflat\b", r"无阴影", r"去掉阴影", r"扁平"]),
    ("shadow", "elevated", [r"more shadow", r"stronger shadow", r"\belevated\b", r"立体", r"阴影.*强"]),
    ("font_size", +1, [r"bigger (text|font)", r"larger (text|font)", r"increase font", r"字体.*大", r"字.*大一", r"放大字"]),
    ("font_size", -1, [r"smaller (text|font)", r"decrease font", r"字体.*小", r"字.*小一"]),
    ("font", "serif", [r"\bserif\b", r"衬线"]),
    ("font", "mono", [r"\bmonospace\b", r"\bmono\b", r"等宽"]),
    ("font", "geometric", [r"\bgeometric\b", r"几何"]),
    ("font", "humanist", [r"\bhumanist\b", r"人文"]),
    ("font", "system-sans", [r"sans[- ]serif", r"system font", r"无衬线", r"系统字体"]),
    ("nav", "hybrid", [r"\bhybrid\b", r"header (bar )?(and|with|plus|\+) ?(a )?side", r"(global )?search (bar )?(in|on) (the )?(top|header)",
                       r"混合导航", r"顶栏(加|和|\+)侧栏", r"顶部搜索栏"]),
    ("nav", "collapsible", [r"collaps", r"foldable", r"fold(s)? (to|into) icons", r"可折叠", r"折叠"]),
    ("nav", "tabs", [r"\btabs\b", r"tab (navigation|bar|nav)", r"segmented (nav|navigation|control)", r"选项卡", r"标签页导航", r"分段导航"]),
    ("nav", "topbar", [r"top nav", r"top bar", r"\btopbar\b", r"顶部导航", r"顶栏"]),
    ("nav", "rail", [r"icon rail", r"\brail\b", r"图标导航", r"窄导航"]),
    ("nav", "sidebar", [r"\bsidebar\b", r"side nav", r"侧边栏", r"侧栏"]),
    ("card", "outline", [r"outline card", r"cards? with (a )?border", r"border only", r"描边卡片", r"线框"]),
    ("card", "floating", [r"floating card", r"浮起", r"悬浮卡片"]),
    ("card", "raised", [r"raised card", r"凸起"]),
    ("table", "zebra", [r"\bzebra\b", r"\bstripe", r"斑马"]),
    ("table", "minimal", [r"minimal table", r"no (row )?lines", r"无分割线", r"简洁表格"]),
    ("table", "lines", [r"row lines", r"divider", r"分割线"]),
    ("chart", "clean", [r"clean chart", r"no grid", r"without grid", r"无网格", r"简洁图表"]),
    ("chart", "bold", [r"bold chart", r"thicker line", r"粗线", r"醒目图表"]),
    ("chart", "gridded", [r"grid ?lines", r"网格(?!布局)"]),
    # Phase 08 component structures (registry: table_layout, kpi_style, chart_style, form_layout, calendar_view)
    ("table_layout", "grid", [r"spreadsheet", r"\bexcel\b", r"full (cell )?(borders|grid)", r"电子表格", r"全格线"]),
    ("table_layout", "cards", [r"(rows?|records?|items?) as cards", r"card (per|for each) (row|record)", r"card list", r"卡片列表", r"每(行|条).*卡片"]),
    ("table_layout", "split", [r"master[- ]detail", r"details? (panel|pane)", r"side panel", r"list (and|with|\+) details?", r"主从", r"详情(面板|栏)"]),
    ("table_layout", "grouped", [r"group(ed)? (the )?(rows |records |items )?by status", r"grouped (rows|table|list)", r"按状态分组", r"分组(显示|表格|列表)"]),
    ("table_layout", "standard", [r"standard table", r"plain table", r"普通表格", r"标准表格"]),
    ("kpi_style", "trend", [r"sparklines?", r"trend ?lines?", r"迷你趋势", r"趋势线"]),
    ("kpi_style", "meter", [r"progress (bars?|meters?)", r"\bmeters?\b", r"进度条"]),
    ("kpi_style", "strip", [r"(figure|kpi|number) strip", r"joined (figures|kpis|numbers)", r"指标条", r"连成一条"]),
    ("kpi_style", "stat", [r"plain (figures|numbers|kpis)", r"just the numbers", r"纯数字"]),
    ("chart_style", "bullet", [r"bullet charts?", r"target (bars?|ticks?|marks?)", r"子弹图", r"目标线"]),
    ("chart_style", "lollipop", [r"lollipop", r"dot plots?", r"棒棒糖", r"点图"]),
    ("chart_style", "area", [r"area charts?", r"面积图"]),
    ("chart_style", "bars", [r"bar charts?", r"\bcolumns? chart", r"柱状图", r"柱形图"]),
    ("form_layout", "stepper", [r"step[- ]by[- ]step", r"\bwizard\b", r"\bstepper\b", r"\bsteps\b", r"分步", r"向导"]),
    ("form_layout", "focused", [r"focused form", r"single[- ]column form", r"centred form", r"centered form", r"居中表单", r"专注表单"]),
    ("form_layout", "inline", [r"labels? (on the )?(left|beside)", r"inline labels?", r"side[- ]by[- ]side labels?", r"标签在左", r"左侧标签"]),
    ("form_layout", "sectioned", [r"sectioned form", r"form sections", r"(group|split) the form", r"分区表单", r"表单分区", r"分段表单"]),
    ("form_layout", "split", [r"form with (a )?(side )?note", r"help (text )?(on the )?side", r"表单.*侧边说明"]),
    ("calendar_view", "agenda", [r"\bagenda\b", r"list view", r"议程", r"列表视图"]),
    ("calendar_view", "timeline", [r"\btimeline\b", r"\bgantt\b", r"\blanes\b", r"时间线", r"甘特"]),
    ("calendar_view", "split", [r"mini[- ]?(month|calendar)", r"小日历", r"月历加议程"]),
    ("calendar_view", "month", [r"month view", r"monthly (calendar|grid)", r"月视图", r"月历"]),
    ("icon", "thin", [r"thin(ner)? icons?", r"细图标", r"图标.*细"]),
    ("icon", "bold", [r"bold(er)? icons?", r"thick(er)? icons?", r"粗图标", r"图标.*粗"]),
    ("motion", "reduced", [r"no animation", r"less (animation|motion)", r"reduce (animation|motion)", r"减少动画", r"关闭动画", r"不要动画"]),
    ("motion", "expressive", [r"more (animation|motion)", r"\blively\b", r"更多动画", r"动画.*丰富"]),
    ("motion", "standard", [r"normal animation", r"standard motion", r"正常动画"]),
    ("neutral", "sand", [r"\bwarm(er)?\b", r"暖"]),
    ("neutral", "slate", [r"\bcool(er)?\b", r"冷色"]),
]
SPLIT = re.compile(r",|;|，|；|、|\band\b|\bthen\b|然后|并且|同时|和")


def _find(words: dict, text: str) -> list[str]:
    hits = []
    for key, ws in words.items():
        if any(w in text for w in ws):
            hits.append(key)
    return hits


def parse(text: str) -> dict:
    t = text.lower().strip()
    notes, unmatched, ops = [], [], []
    for kept in KEEP.findall(t):
        notes.append(f"kept unchanged as asked: {kept.strip()}")
    t = KEEP.sub(" ", t).strip()
    pages = _find(PAGE_WORDS, t)
    scope = "global"
    if len(pages) > 1:
        notes.append(f"several pages mentioned {pages}; applying globally is NOT assumed — restate one page per request")
        return {"ops": [], "scope": None, "unmatched": [text], "notes": notes}
    if pages:
        scope = f"page:{pages[0]}"
    elif ONLY.search(t):
        comps = _find(COMPONENT_WORDS, t)
        if len(comps) == 1:
            scope = f"component:{comps[0]}"
    for clause in (c.strip() for c in SPLIT.split(t)):
        if not clause:
            continue
        found = False
        hexes = re.findall(r"#[0-9a-f]{6}\b", clause)
        color_word = next((w for w in COLORS if (re.search(rf"\b{w}\b", clause) if w.isascii() else w in clause)), None)
        if hexes or (color_word and re.search(r"accent|primary|brand|colou?r|主色|强调色|品牌色|颜色|色", clause)):
            ops.append({"scope": scope, "param": "accent", "value": hexes[0] if hexes else COLORS[color_word]})
            found = True
        for param, value, pats in RULES:
            if any(re.search(p, clause) for p in pats):
                if any(o["param"] == param for o in ops):
                    continue
                op_scope = scope
                if scope != "global" and not P.scope_allowed(param, scope):
                    notes.append(f"{param} is global-only; applied to the whole site, not {scope}")
                    op_scope = "global"
                ops.append({"scope": op_scope, "param": param, **({"step": value} if isinstance(value, int) else {"value": value})})
                found = True
        if not found and not _find(PAGE_WORDS, clause) and not re.fullmatch(r"(please|make it|on the|for the|请|把|将)?\s*", clause):
            unmatched.append(clause)
    return {"ops": ops, "scope": scope, "unmatched": unmatched, "notes": notes}


def resolve_steps(ops: list[dict], current: dict) -> list[dict]:
    """Turn {"step": ±1} into concrete values using the current effective params at each op's scope."""
    out = []
    for op in ops:
        step = op.get("step", op["value"].get("step") if isinstance(op.get("value"), dict) else None)
        if step is not None:
            if P.REGISTRY[op["param"]][0] == "hex":
                raise ValueError(f"{op['param']} has no ordered scale; give an explicit value")
            values = list(P.REGISTRY[op["param"]][0])
            cur = current.get(op["scope"], current["global"])[op["param"]]
            i = max(0, min(len(values) - 1, values.index(cur) + int(step)))
            op = {"scope": op["scope"], "param": op["param"], "value": values[i]}
        out.append(op)
    return out
