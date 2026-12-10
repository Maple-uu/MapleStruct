"""Compose a complete, working system from modules.

The "new system" dialog and the AI assistant share one plan, so whatever is generated is assembled from parts that already
work in the exported application (forms that store records, editable tables, computed figures, workflows checked by the
server). The AI chooses and configures modules; it does not have to place every element by hand.

plan   = {"name": text, "subtitle"?: text, "roles"?: [role], "modules": [module, ...], "theme"?: theme id}
role   = a standard role id (admin, manager, employee, researcher, agent-operator, viewer) or {"id", "name"}
module = {"module": <catalog id>, "nav"?: text, "roles"?: [role ids]}                     a ready-made page (catalog())
       | {"module": "records", "table": {"id", "name", "columns": [column], "statuses"?: [text]},
          "nav"?, "description"?, "roles"?, "editRoles"?, "ownRows"?: column key}         any other kind of business record
       | {"module": "workflow", "title"?, "nav"?, "nodes": [node], "edges": [edge], "roles"?}   a process with steps and approvals
column = {"key", "label", "type"?: text|number|date|time|status|bool, "options"?: [text], "required"?: bool, "long"?: bool}
"""
from __future__ import annotations

import copy
import re

from . import site as SITE
from . import site_templates as ST

SPECIAL = ("records", "workflow")
COLUMN_TYPES = ("text", "number", "date", "time", "status", "bool")
MAX_MODULES = 16
MAX_COLUMNS = 16


def _err(msg):
    raise SITE.SiteError(msg)


def _text(v, what, limit=160, required=False):
    if v is None or v == "":
        if required:
            _err(f"{what}: required")
        return ""
    if not isinstance(v, str):
        _err(f"{what}: text")
    v = SITE.CTRL.sub("", v).strip()
    if len(v) > limit:
        _err(f"{what}: at most {limit} characters")
    return v


def _c(key, zh, en, **kw):
    return {"key": key, "label": (zh, en), **kw}


# Common business records, ready to use (each is a records module: figures, records, form, calendar / chart).
RECIPES = {
    "leave": {"group": "hr", "name": ("请假申请", "Leave requests"), "editRoles": ["admin", "manager"],
              "description": ("员工提交请假，管理员或经理审批。", "Employees request leave; an administrator or manager decides."),
              "columns": [_c("person", "申请人", "Employee", required=True),
                          _c("kind", "类型", "Type", options=(["年假", "病假", "事假", "调休"], ["Annual", "Sick", "Personal", "Time off in lieu"])),
                          _c("start", "开始日期", "From", type="date"), _c("end", "结束日期", "To", type="date"),
                          _c("days", "天数", "Days", type="number"), _c("reason", "事由", "Reason", long=True),
                          _c("state", "状态", "Status", type="status", options=(["待审批", "已批准", "已驳回"], ["Pending", "Approved", "Rejected"]))]},
    "booking": {"group": "admin", "name": ("预约登记", "Bookings"), "editRoles": ["admin", "manager"],
                "description": ("预约设备、场地或时间段，管理员确认。", "Book equipment, rooms or time slots; an administrator confirms."),
                "columns": [_c("item", "预约对象", "Resource", required=True), _c("person", "预约人", "Booked by"),
                            _c("day", "日期", "Date", type="date"),
                            _c("slot", "时段", "Time slot", options=(["上午", "下午", "晚上"], ["Morning", "Afternoon", "Evening"])),
                            _c("purpose", "用途", "Purpose", long=True),
                            _c("state", "状态", "Status", type="status", options=(["待确认", "已确认", "已取消"], ["Pending", "Confirmed", "Cancelled"]))]},
    "purchase": {"group": "admin", "name": ("采购申请", "Purchase requests"), "editRoles": ["admin", "manager"],
                 "description": ("提交采购需求，审批后跟踪下单与到货。", "Request purchases; follow approval, ordering and delivery."),
                 "columns": [_c("item", "物品", "Item", required=True), _c("qty", "数量", "Quantity", type="number"),
                             _c("amount", "预计金额", "Estimated amount", type="number"), _c("person", "申请人", "Requested by"),
                             _c("day", "申请日期", "Date", type="date"), _c("reason", "用途", "Purpose", long=True),
                             _c("state", "状态", "Status", type="status",
                                options=(["待审批", "已批准", "已下单", "已到货", "已驳回"], ["Pending", "Approved", "Ordered", "Received", "Rejected"]))]},
    "inventory": {"group": "admin", "name": ("物品库存", "Inventory"), "editRoles": ["admin", "manager"],
                  "description": ("登记物品、数量与存放位置。", "Items, quantities and where they are kept."),
                  "columns": [_c("name", "物品", "Item", required=True), _c("category", "类别", "Category"),
                              _c("qty", "数量", "Quantity", type="number"), _c("place", "存放位置", "Location"),
                              _c("checked", "盘点日期", "Last counted", type="date")]},
    "tickets": {"group": "admin", "name": ("报修与工单", "Tickets"), "editRoles": ["admin", "manager"],
                "description": ("提交报修或服务请求，跟踪处理进度。", "Report a problem or request a service; follow its progress."),
                "columns": [_c("subject", "事项", "Subject", required=True), _c("person", "提交人", "Submitted by"),
                            _c("day", "日期", "Date", type="date"),
                            _c("priority", "优先级", "Priority", options=(["高", "中", "低"], ["High", "Medium", "Low"])),
                            _c("detail", "描述", "Details", long=True),
                            _c("state", "状态", "Status", type="status", options=(["待处理", "处理中", "已完成"], ["Open", "In progress", "Done"]))]},
}


def _recipe(doc, rid, item, lang):
    r, i = RECIPES[rid], 0 if lang == "zh" else 1
    tables = (doc.get("data") or {}).get("tables") or {}
    tid, n = rid, 2
    while tid in tables:
        tid, n = f"{rid}-{n}", n + 1
    cols = []
    for c in r["columns"]:
        col = {k: v for k, v in c.items() if k != "label"} | {"label": c["label"][i]}
        if "options" in c:
            col["options"] = c["options"][i]
        cols.append(col)
    return {"module": "records", "nav": item.get("nav") or r["name"][i], "description": item.get("description") or r["description"][i],
            "roles": item.get("roles"), "table": {"id": tid, "name": r["name"][i], "columns": cols},
            "editRoles": item["editRoles"] if "editRoles" in item else [x for x in r["editRoles"] if x in {y.get("id") for y in doc.get("roles") or []}]}


# Older design-only pages with a working module that does the same job: offered no more (documents keep working).
REPLACED = {"attendance": "attendance-live", "leave-request": "leave", "leave-approval": "leave"}
_WORKS: dict = {}


def _works(pid) -> list[str]:
    """What a catalog module still needs before it fully works in the exported application ([] = everything works).
    Measured with the Functional Component Contract on the module as compose() builds it (cached)."""
    if pid not in _WORKS:
        from .deployment import contract
        doc = compose({"name": "x", "roles": ["admin"], "modules": [{"module": pid}, {"module": "about"}]})
        first = doc["pages"][0]["id"]
        todo = []
        for c in contract.report(doc)["components"]:
            if c["page"] == first and c["status"] != "implemented":
                todo.append(c.get("name") or c["type"])
        _WORKS[pid] = sorted(set(todo))
    return _WORKS[pid]


def catalog(lang="zh") -> list[dict]:
    """Ready-made page modules (id, group, name, the data they keep, whether everything on them works), for the dialog
    and the AI prompt."""
    out = []
    for pid, tpl in ST.PAGES.items():
        if pid == "blank" or pid in REPLACED:
            continue
        tables = sorted({t for sid in tpl["sections"] for t in ST.SECTIONS[sid].get("tables", [])})
        todo = _works(pid)
        out.append({"id": pid, "group": tpl.get("kind", "basic"), "name": SITE.localise(tpl["name"], lang),
                    "tables": {t: [c["key"] for c in ST.SAMPLE_TABLES[t]["columns"]] for t in tables if t in ST.SAMPLE_TABLES},
                    "roles": tpl.get("roles") or [], "works": not todo, "designOnly": todo})
    for rid, r in RECIPES.items():
        out.append({"id": rid, "group": r["group"], "name": r["name"][0 if lang == "zh" else 1], "tables": {rid: [c["key"] for c in r["columns"]]},
                    "roles": [], "works": True, "designOnly": [], "records": True})
    return out


def _roles(doc, spec, lang):
    roles, seen = [], set()
    presets = {r["id"]: r for r in ST.ROLE_PRESETS}
    for r in spec or []:
        if isinstance(r, str):
            if r not in presets:
                _err(f"roles: unknown standard role {r!r} (standard: {', '.join(presets)}; or give {{id, name}})")
            r = {"id": r, "name": SITE.localise(presets[r]["name"], lang)}
        elif isinstance(r, dict):
            if not isinstance(r.get("id"), str) or not SITE.ID.match(r["id"]):
                _err("roles[].id: a-z, 0-9 and -, starting with a letter")
            default = presets.get(r["id"], {}).get("name")
            r = {"id": r["id"], "name": _text(r.get("name"), "roles[].name", 40) or (SITE.localise(default, lang) if default else r["id"])}
        else:
            _err("roles: role ids or {id, name}")
        if r["id"] not in seen:
            seen.add(r["id"])
            roles.append(r)
    if len(roles) > 12:
        _err("roles: at most 12")
    doc["roles"] = roles


def _keep_roles(doc, ids, what):
    if ids is None:
        return []
    if not isinstance(ids, list) or not all(isinstance(x, str) for x in ids):
        _err(f"{what}: a list of role ids")
    have = {r["id"] for r in doc.get("roles") or []}
    unknown = [x for x in ids if x not in have]
    if unknown:
        _err(f"{what}: unknown roles {', '.join(unknown)} (the system has: {', '.join(sorted(have)) or 'none'})")
    return list(dict.fromkeys(ids))


def _tone(label, i, n):
    low = label.lower()
    if any(w in low for w in ("驳回", "拒绝", "取消", "失败", "reject", "declin", "cancel", "fail")):
        return "rejected"
    if any(w in low for w in ("到货", "收到", "received", "arrived", "deliver")):
        return "received"
    if any(w in low for w in ("下单", "ordered")):
        return "ordered"
    if any(w in low for w in ("完成", "通过", "批准", "已处理", "关闭", "done", "approv", "complete", "closed", "resolved")):
        return "approved"
    return "pending" if i == 0 else ("ordered" if i < n - 1 else "neutral")


def _table(doc, spec):
    if not isinstance(spec, dict):
        _err("records.table: {id, name, columns}")
    tid = spec.get("id")
    if not isinstance(tid, str) or not SITE.ID.match(tid):
        _err("records.table.id: a-z, 0-9 and -, starting with a letter (for example instrument-booking)")
    tables = doc.setdefault("data", {}).setdefault("tables", {})
    if tid in tables:
        _err(f"records.table.id: table {tid!r} already exists; choose another id")
    cols = spec.get("columns")
    if not isinstance(cols, list) or not 1 <= len(cols) <= MAX_COLUMNS:
        _err(f"records.table.columns: 1…{MAX_COLUMNS} columns")
    columns, statuses, extra = [], [], {}
    for c in cols:
        if not isinstance(c, dict) or not isinstance(c.get("key"), str) or not SITE.KEY.match(c["key"]):
            _err("records.table.columns[].key: letters, digits and _, starting with a letter (for example start_date)")
        if c["key"] in {x["key"] for x in columns}:
            _err(f"records.table.columns: key {c['key']!r} twice")
        typ = c.get("type") or "text"
        if typ not in COLUMN_TYPES:
            _err(f"column {c['key']}: type one of {', '.join(COLUMN_TYPES)}")
        col = {"key": c["key"], "label": _text(c.get("label"), f"column {c['key']}.label", 60) or c["key"], "type": typ}
        options = c.get("options") or []
        if not isinstance(options, list) or not all(isinstance(o, str) and o.strip() for o in options) or len(options) > 30:
            _err(f"column {c['key']}.options: up to 30 texts")
        options = [_text(o, f"column {c['key']}.options[]", 100) for o in options]
        if typ == "status":
            if statuses:
                _err("records.table: only one status column")
            labels = options or [_text(s, "records.table.statuses[]", 40) for s in spec.get("statuses") or []]
            if not 2 <= len(labels) <= 8:
                _err(f"column {c['key']}: a status column needs 2…8 options, the first is the state of a new record")
            statuses = [{"key": f"s{i + 1}", "label": lab, "tone": _tone(lab, i, len(labels))} for i, lab in enumerate(labels)]
        extra[c["key"]] = {"options": options if typ != "status" else [], "required": bool(c.get("required")), "long": bool(c.get("long"))}
        columns.append(col)
    table = {"name": _text(spec.get("name"), "records.table.name", 60, required=True), "columns": columns, "rows": []}
    if statuses:
        table["statuses"] = statuses
    tables[tid] = table
    return tid, table, extra


def _block(type_, at, props, taken, lang, name=None):
    x, y, w, h = at
    label = SITE.BLOCKS[type_]["label"][0 if lang == "zh" else 1]
    base = SITE.localise(copy.deepcopy(ST.BLOCK_DEFAULTS.get(type_, {})), lang)
    return {"id": SITE.new_id("b", taken), "name": name or label, "type": type_, "props": base | props,
            "place": {"desktop": {"x": x, "y": y, "w": w, "h": h}}}


def _page(doc, title, icon, taken):
    p = {"id": SITE.new_id("p", taken), "title": title, "nav": title, "icon": icon, "width": "standard", "sections": []}
    doc["pages"].append(p)
    return p


def _section(p, taken, name, blocks):
    sec = {"id": SITE.new_id("s", taken), "name": name, "blocks": blocks, "decos": []}
    p["sections"].append(sec)
    return sec


def _records(doc, item, lang):
    zh = lang == "zh"
    tid, table, extra = _table(doc, item.get("table"))
    title = _text(item.get("nav"), "records.nav", 40) or table["name"]
    taken = SITE.all_ids(doc)
    p = _page(doc, title, "table", taken)
    edit = _keep_roles(doc, item.get("editRoles"), "records.editRoles")
    own = item.get("ownRows")
    if own is not None and own not in {c["key"] for c in table["columns"]}:
        _err(f"records.ownRows: {own!r} is not a column")
    _section(p, taken, "页面标题" if zh else "Page header", [_block("header", [0, 0, 24, 8], {
        "title": title, "subtitle": _text(item.get("description"), "records.description", 300), "actions": []}, taken, lang)])
    # Figures: how many records, and how many in each state (computed from the stored records).
    status = next((c for c in table["columns"] if c["type"] == "status"), None)
    figures = [{"label": "全部" + table["name"] if zh else "All " + table["name"].lower(), "aggregate": "count"}]
    if status:
        for st in table["statuses"][:3]:
            figures.append({"label": st["label"], "aggregate": "count", "filterKey": status["key"], "filterValue": st["key"]})
    else:
        num = next((c for c in table["columns"] if c["type"] == "number"), None)
        if num:
            figures.append({"label": ("合计 · " if zh else "Total · ") + num["label"], "aggregate": "sum", "metric": num["key"]})
    w = 24 // len(figures)
    _section(p, taken, "关键指标" if zh else "Key figures", [
        _block("kpi", [i * w, 0, w, 14], dict({"source": tid, "note": "", "trend": "none", "value": ""}, **f), taken, lang)
        for i, f in enumerate(figures)])
    # The records, and the form that adds one.
    table_props = {"title": table["name"], "source": tid, "editable": True, "search": True, "filter": bool(status),
                   "searchPlaceholder": "搜索记录" if zh else "Search records", "columns": [{"key": c["key"]} for c in table["columns"]],
                   "emptyText": "暂无记录" if zh else "No records yet", "selectable": False, "pageSize": 10}
    form_fields = []
    for c in table["columns"]:
        if c["type"] == "status":
            continue  # a new record starts in the first state; people with edit rights move it on
        e = extra[c["key"]]
        ftype = {"number": "number", "date": "date", "time": "time"}.get(c["type"], "text")
        if e["options"]:
            ftype = "select"
        elif c["type"] == "bool":
            ftype, e["options"] = "radio", (["是", "否"] if zh else ["Yes", "No"])
        elif e["long"]:
            ftype = "textarea"
        field = {"id": c["key"], "label": c["label"], "type": ftype, "required": e["required"], "w": 12 if ftype == "textarea" else 6}
        if e["options"]:
            field["options"] = e["options"]
        form_fields.append(field)
    if not form_fields:
        _err("records.table: at least one column besides the status")
    form_fields[0]["required"] = True
    form_props = {"title": "新增" + table["name"] if zh else "Add to " + table["name"], "target": tid, "fields": form_fields,
                  "submitLabel": "提交" if zh else "Submit", "successText": "已保存" if zh else "Saved", "review": False}
    if edit:
        table_props["editRoles"] = edit
    if own:
        table_props["ownRows"] = own
    rows = 12 + 9 * ((sum(2 if f["w"] == 12 else 1 for f in form_fields) + 1) // 2)
    _section(p, taken, "记录" if zh else "Records", [
        _block("table", [0, 0, 24, 44], table_props, taken, lang),
        _block("form", [0, 45, 24, rows], form_props, taken, lang)])
    # Views that make dated or counted records easier to read.
    date = next((c for c in table["columns"] if c["type"] == "date"), None)
    views = []
    if date:
        views.append(_block("calendar", [0, 0, 16 if status else 24, 56], {"title": ("日程 · " if zh else "Calendar · ") + date["label"],
                                                                           "source": tid}, taken, lang))
    if status:
        views.append(_block("chart", [16 if date else 0, 0, 8 if date else 24, 56 if date else 40], {
            "title": ("按" + status["label"] + "统计") if zh else "By " + status["label"].lower(), "kind": "donut" if date else "bar",
            "source": tid, "x": status["key"], "y": "", "agg": "count", "target": "", "legend": True, "note": ""}, taken, lang))
    if views:
        _section(p, taken, "视图" if zh else "Views", views)
    if not table_props["filter"]:
        table_props.pop("filter")
    return p


def _workflow(doc, item, lang):
    from .deployment import business
    zh = lang == "zh"
    nodes, edges = item.get("nodes"), item.get("edges")
    if not isinstance(nodes, list) or not isinstance(edges, list) or len(nodes) < 2 or len(nodes) > 30:
        _err("workflow: nodes (2…30 steps) and edges")
    clean_nodes = []
    for n in nodes:
        if not isinstance(n, dict):
            _err("workflow.nodes[]: {name, kind, roles?, assignee?}")
        node = {"name": _text(n.get("name"), "workflow.nodes[].name", 40, required=True), "kind": n.get("kind") or "task"}
        if node["kind"] not in SITE.NODE_KINDS:
            _err(f"workflow step {node['name']}: kind one of {', '.join(SITE.NODE_KINDS)}")
        if n.get("assignee"):
            node["assignee"] = _text(n["assignee"], "workflow.nodes[].assignee", 80)
        roles = _keep_roles(doc, n.get("roles"), f"workflow step {node['name']}.roles")
        if roles:
            node["roles"] = roles
        clean_nodes.append(node)
    clean_edges = []
    for e in edges:
        if not isinstance(e, dict):
            _err("workflow.edges[]: {from, to, label?}")
        edge = {"from": _text(e.get("from"), "workflow.edges[].from", 80, True), "to": _text(e.get("to"), "workflow.edges[].to", 80, True)}
        if e.get("label"):
            edge["label"] = _text(e["label"], "workflow.edges[].label", 40)
        clean_edges.append(edge)
    try:
        business.graph(clean_edges, clean_nodes)
    except ValueError as exc:
        _err(f"workflow: {exc}")
    title = _text(item.get("title"), "workflow.title", 80) or ("流程" if zh else "Workflow")
    taken = SITE.all_ids(doc)
    p = _page(doc, _text(item.get("nav"), "workflow.nav", 40) or title, "flow", taken)
    _section(p, taken, "页面标题" if zh else "Page header", [_block("header", [0, 0, 24, 8], {
        "title": title, "subtitle": _text(item.get("description"), "workflow.description", 300), "actions": []}, taken, lang)])
    _section(p, taken, title, [_block("workflow", [0, 0, 24, 40], {"title": title, "nodes": clean_nodes, "edges": clean_edges}, taken, lang)])
    return p


def _wire_forms(doc, p, module, lang):
    """A ready-made form without a data table gets one, so what people submit is stored; administrators see it below."""
    zh = lang == "zh"
    tables = doc.setdefault("data", {}).setdefault("tables", {})
    for sec in list(p["sections"]):
        for b in sec["blocks"]:
            props = b["props"]
            if b["type"] != "form" or props.get("target"):
                continue
            tid, n = f"{module}-entries", 2
            while tid in tables:
                tid, n = f"{module}-entries-{n}", n + 1
            kinds = {"number": "number", "date": "date", "time": "time"}
            props["fields"] = [f for f in props.get("fields") or [] if f.get("type") != "file"]  # files need storage the host adds
            cols = [{"key": f["id"], "label": f.get("label") or f["id"], "type": kinds.get(f.get("type"), "text")} for f in props["fields"]]
            if not cols:
                continue
            if "submitted" not in {c["key"] for c in cols}:
                cols.append({"key": "submitted", "label": "提交日期" if zh else "Submitted", "type": "date"})  # filled by the server
            tables[tid] = {"name": (p["nav"] + (" · 提交记录" if zh else " · submissions"))[:60], "columns": cols, "rows": []}
            props["target"] = tid
            if any(r.get("id") == "admin" for r in doc.get("roles") or []):
                taken = SITE.all_ids(doc)
                view = _section(p, taken, "提交记录" if zh else "Submissions", [_block("table", [0, 0, 24, 40], {
                    "title": "收到的提交" if zh else "Submissions received", "source": tid, "search": True, "editable": True,
                    "columns": [{"key": c["key"]} for c in cols], "emptyText": "暂无记录" if zh else "No records yet",
                    "editRoles": ["admin"]}, taken, lang)])
                view["roles"] = ["admin"]


def _wire_buttons(doc):
    """A ready-made button that does nothing yet opens the next page of the system."""
    order = [p["id"] for p in doc["pages"]]
    for p, _, b in SITE.blocks(doc):
        props = b["props"]
        if b["type"] == "button" and not props.get("link") and not props.get("message") and len(order) > 1:
            i = order.index(p["id"])
            props["link"] = {"page": order[(i + 1) % len(order)]}


def add_module(doc: dict, item: dict, lang: str | None = None) -> dict:
    """Add one module page to a document; returns the page."""
    lang = lang or doc.get("lang", "zh")
    if not isinstance(item, dict) or not isinstance(item.get("module"), str):
        _err("modules[]: {module, …}")
    m = item["module"]
    if m in RECIPES:
        item, m = _recipe(doc, m, item, lang), "records"
    if m == "records":
        p = _records(doc, item, lang)
    elif m == "workflow":
        p = _workflow(doc, item, lang)
    elif m in ST.PAGES and m != "blank":
        nav = _text(item.get("nav"), f"{m}.nav", 40)
        p = SITE.add_page(doc, m, nav or None, lang)
        _wire_forms(doc, p, m, lang)
    else:
        _err(f"modules[].module: {m!r} is not a module (catalog: {', '.join(x['id'] for x in catalog())}, records, workflow)")
    roles = _keep_roles(doc, item.get("roles"), f"{m}.roles")
    if roles:
        p["roles"] = roles
    return p


def compose(plan: dict, lang: str = "zh", theme: str | None = None) -> dict:
    """A complete new system document from a plan (validated; raises SiteError with a precise reason)."""
    if not isinstance(plan, dict):
        _err("system: {name, roles, modules}")
    lang = plan.get("lang") or lang
    if lang not in ("zh", "en"):
        _err("system.lang: zh or en")
    mods = plan.get("modules")
    if not isinstance(mods, list) or not 1 <= len(mods) <= MAX_MODULES:
        _err(f"system.modules: 1…{MAX_MODULES} modules")
    doc = SITE.blank_site(lang, _text(plan.get("name"), "system.name", 60, required=True))
    doc["pages"], doc["home"] = [], ""
    doc["subtitle"] = _text(plan.get("subtitle"), "system.subtitle", 120)
    _roles(doc, plan.get("roles"), lang)
    for item in mods:
        add_module(doc, item, lang)
    doc["home"] = doc["pages"][0]["id"]
    _wire_buttons(doc)
    pick = plan.get("theme") or theme
    if pick:
        doc["theme"] = pick
    SITE.check(doc)
    return doc


def modules_from_ids(ids: list[str]) -> list[dict]:
    """The dialog's checked modules as plan entries."""
    return [{"module": i} for i in ids if isinstance(i, str) and re.match(r"^[a-z][a-z0-9-]*$", i)]
