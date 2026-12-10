"""Functional Component Contract (ade.component-contract/1).

One definition per component type says what the component does in a running system: its data, events and actions,
validation, permissions, persistence, responsive behaviour, integrations and acceptance criteria. `status()` then judges
each placed component of a design honestly:

  implemented       runs in the exported application with the built-in server (no further code)
  needs-connection  configured, but waits for a data source or external program to be connected (database, connector)
  needs-host        the user's own AI must implement business logic (requiredHandlers in functions.py)
  unsupported       cannot run as designed (invalid workflow, missing table, …)

Display-only components (text, images, notices) are implemented when they render. A number typed into a design is a
design value, not data: it is reported, never presented as a measured figure.
"""
if __package__:
    from .business import blocks, graph, requirements
else:
    from business import blocks, graph, requirements

SCHEMA = "ade.component-contract/1"
STATUSES = {
    "implemented": {"zh": "已实现，可运行", "en": "Implemented and runnable"},
    "needs-connection": {"zh": "已配置，需连接数据源或程序", "en": "Configured; needs a data source or connection"},
    "needs-host": {"zh": "需宿主 AI 实现业务逻辑", "en": "Needs the host AI to implement logic"},
    "unsupported": {"zh": "不支持或配置无效", "en": "Unsupported or invalid"},
}
DISPLAY = {"data": "none", "events": [], "actions": [], "validation": [], "permissions": ["roles: who sees it"],
           "persistence": "design document", "responsive": "grid placement per device (desktop, tablet, mobile)"}
CONTRACTS = {
    "header": dict(DISPLAY, actions=["button: open a page or link", "button without link: server handler <id>.<n>"],
                   acceptance=["Buttons with a link navigate", "Buttons without a link call a host-implemented handler"]),
    "heading": dict(DISPLAY, acceptance=["Text renders as designed"]),
    "text": dict(DISPLAY, acceptance=["Text renders as designed; links open their page or address"]),
    "image": dict(DISPLAY, acceptance=["Picture and text alternative render"]),
    "icon": dict(DISPLAY, acceptance=["Icon renders"]),
    "card": dict(DISPLAY, acceptance=["Card renders; link navigates"]),
    "tabs": dict(DISPLAY, events=["select tab"], acceptance=["Tabs switch with mouse and keyboard"]),
    "notice": dict(DISPLAY, acceptance=["Notice renders"]),
    "divider": dict(DISPLAY, acceptance=["Divider renders"]),
    "button": dict(DISPLAY, events=["click"], actions=["open a page or link", "without link: server handler <id>"],
                   acceptance=["Click navigates, or the host-implemented handler runs and reports success or an error"]),
    "kpi": {"data": "aggregate of a table (count, sum, average), optionally filtered", "events": [], "actions": [],
            "validation": ["metric must be a number column for sum and average"], "permissions": ["roles", "column visibility"],
            "persistence": "computed from stored records on every load", "responsive": "grid placement",
            "acceptance": ["Value changes after records are added, imported or deleted"]},
    "summary": {"data": "static design items", "events": [], "actions": [], "validation": [], "permissions": ["roles"],
                "persistence": "design document", "responsive": "grid placement",
                "acceptance": ["Host-implemented handler returns items from the approved source for the signed-in account"]},
    "list": {"data": "static design items", "events": ["open link"], "actions": [], "validation": [], "permissions": ["roles"],
             "persistence": "design document", "responsive": "grid placement",
             "acceptance": ["Host-implemented handler returns items from the approved source for the signed-in account"]},
    "table": {"data": "read a table; with editing: update, delete, import (CSV / Excel)",
              "events": ["search", "status filter", "sort", "page", "select rows"],
              "actions": ["edit record", "delete record", "import file", "batch action (host handler)"],
              "validation": ["column types (number, date, time, status, yes/no)", "status values from the table"],
              "permissions": ["roles: who sees", "column roles", "editRoles: who may change", "ownRows: each person's own records"],
              "persistence": "server database (SQLite) or a linked read-only database view",
              "responsive": "becomes cards when the block is narrower than its columns",
              "acceptance": ["Search, filter, sort and paging work on stored records", "Edits and deletes persist after reload",
                             "A role without edit permission is refused by the server"]},
    "chart": {"data": "series or grouped totals of a table, optionally filtered", "events": [], "actions": [],
              "validation": ["x, y and group columns exist"], "permissions": ["roles", "column visibility"],
              "persistence": "computed from stored records on every load", "responsive": "redraws at the block width",
              "acceptance": ["Chart changes after records are added, imported or deleted", "Empty data shows an empty state"]},
    "form": {"data": "insert a record into the target table", "events": ["input", "validate", "review", "submit"],
             "actions": ["insert record"], "validation": ["required", "number range", "options (fixed or from a table)", "column types"],
             "permissions": ["roles: who sees", "field roles", "editRoles: who may submit"],
             "persistence": "server database", "responsive": "fields reflow to one column on phones",
             "acceptance": ["Valid input is stored and appears in tables, charts and KPIs", "Invalid input shows the reason"]},
    "calendar": {"data": "dated records of a table", "events": ["change month"], "actions": [], "validation": [],
                 "permissions": ["roles"], "persistence": "server database", "responsive": "list view on phones",
                 "acceptance": ["Records appear on their dates"]},
    "tasks": {"data": "records with a done flag", "events": ["tick"], "actions": ["mark done"], "validation": [],
              "permissions": ["roles", "editRoles"], "persistence": "server database", "responsive": "grid placement",
              "acceptance": ["Ticks persist after reload"]},
    "workflow": {"data": "steps (kind, assignee, roles) and connections; items moving through them",
                 "events": ["start item", "complete step", "choose branch", "approve / reject"],
                 "actions": ["start", "complete", "decide"],
                 "validation": ["one start, no cycles, all steps connected", "exits per kind (condition 2–4, parallel 2–6)"],
                 "permissions": ["roles on a step: who may complete or approve it (server-checked)"],
                 "persistence": "server database: items, active steps, history",
                 "responsive": "scrolls and zooms; left-to-right layout",
                 "integration": ["Agent steps need an authorized connector; until then a person records the result"],
                 "acceptance": ["Items advance only along designed connections", "Parallel branches join at a merge step",
                                "Only permitted roles can complete or approve a step"]},
    "matches": {"data": "declared needs, offers and protocols of registered resources", "events": [], "actions": [],
                "validation": ["deterministic set matching"], "permissions": ["roles"], "persistence": "computed",
                "responsive": "grid placement", "acceptance": ["Matches change when the registry changes"]},
}


def _tables(doc):
    return doc.get("data", {}).get("tables", {})


def _columns(doc, src):
    return {c["key"]: c for c in _tables(doc).get(src, {}).get("columns", [])}


def _origin(doc, src):
    return _tables(doc).get(src, {}).get("origin") or {}


def component(doc, page, block, handlers):
    """The contract of one placed component and its honest implementation status with reasons."""
    p, typ = block.get("props", {}), block["type"]
    spec = CONTRACTS.get(typ, {})
    reasons, status, reads, writes, integrations = [], "implemented", [], [], []

    def lower(new, why, zh=""):
        nonlocal status
        order = ["implemented", "needs-connection", "needs-host", "unsupported"]
        if order.index(new) > order.index(status):
            status = new
        reasons.append({"status": new, "reason": why, "zh": zh or why})

    def bound(src, what):
        if not src:
            lower("needs-connection", f"No data table chosen for this {what}.", "尚未选择数据表。")
            return False
        if src not in _tables(doc):
            lower("unsupported", f"Data table {src!r} does not exist.", f"数据表 {src} 不存在。")
            return False
        origin = _origin(doc, src)
        if origin.get("kind") in ("database", "api", "agent"):
            integrations.append({"table": src, "kind": origin["kind"], "status": "not-connected",
                                 "todo": "Connect at deployment (read-only database link or an authorized adapter)."})
            lower("needs-connection", f"Table {src!r} is planned to come from a {origin['kind']} source that is not connected yet.",
                  f"数据表 {src} 计划来自 {origin['kind']} 数据源，尚未连接。")
        return True

    if typ in ("kpi",):
        if p.get("source"):
            if bound(p["source"], "figure"):
                reads.append(p["source"])
                cols = _columns(doc, p["source"])
                if p.get("aggregate") in ("sum", "avg") and (cols.get(p.get("metric"), {}).get("type") != "number"):
                    lower("unsupported", "Sum and average need a number column as the metric.", "求和与平均需要数字类型的数值字段。")
        else:
            lower("needs-connection", "Fixed design value, not data: bind a table and an aggregate "
                                      f"(or the host AI implements handler {block['id']}).",
                  f"这是设计时填写的固定数值，不是数据：请绑定数据表和汇总方式（或由宿主 AI 实现 {block['id']}）。")
    elif typ in ("chart", "table", "calendar", "tasks", "matches"):
        src = p.get("source")
        if bound(src, typ):
            reads.append(src)
            cols = _columns(doc, src)
            for k in ("x", "y", "by", "target"):
                if typ == "chart" and p.get(k) and p[k] not in cols:
                    lower("unsupported", f"Column {p[k]!r} is not in {src!r}.", f"字段 {p[k]} 不在数据表 {src} 中。")
            if typ == "chart" and not p.get("x"):
                lower("needs-connection", "Choose the column for the horizontal axis.", "请选择横轴字段。")
            if typ == "table" and p.get("editable"):
                writes.append(src)
            if typ == "tasks":
                writes.append(src)
        if typ == "table" and p.get("batchLabel"):
            lower("needs-host", f"Batch action “{p['batchLabel']}” needs a handler ({block['id']}.batch).", f"批量操作“{p['batchLabel']}”需要宿主 AI 实现（{block['id']}.batch）。")
    elif typ == "form":
        src = p.get("target")
        if bound(src, "form"):
            writes.append(src)
            cols = _columns(doc, src)
            missing = [f.get("label") or f["id"] for f in p.get("fields", []) if f["id"] not in cols]
            files = [f.get("label") or f["id"] for f in p.get("fields", []) if f.get("type") == "file"]
            if missing:
                lower("needs-host", "Fields without a column in the target table: " + ", ".join(missing[:4]), "以下字段在目标数据表中没有对应列：" + "、".join(missing[:4]))
            if files:
                lower("needs-host", "Attachment fields need file storage implemented by the host AI: " + ", ".join(files[:4]), "附件字段需要宿主 AI 实现文件存储：" + "、".join(files[:4]))
    elif typ == "workflow":
        try:
            start, outs, info = graph(p.get("edges", []), p.get("nodes", []))
            agents = [n for n in outs if info[n]["kind"] == "agent"]
            for n in agents:
                integrations.append({"step": n, "kind": "agent", "assignee": info[n].get("assignee", ""), "status": "not-connected",
                                     "todo": "Automatic execution needs an authorized Agent connector; a person records the result until then."})
            if agents:
                reasons.append({"status": "implemented", "reason": "Items, approvals and history run on the server; Agent steps are completed by a person (no automatic execution).",
                                "zh": "事项、审批与处理记录由服务器保存；Agent 步骤由人工记录结果（未自动执行，未连接 Agent）。"})
        except ValueError as exc:
            lower("unsupported", str(exc), "工作流结构无效：" + str(exc))
    elif typ in ("summary", "list"):
        lower("needs-host", "Static design items: the host AI returns real items, or use a table / figure bound to data.",
              "设计时填写的静态条目：需宿主 AI 返回真实数据，或改用绑定数据的表格 / 指标。")
    for h in handlers.get(block["id"], []):
        covered = (typ in ("kpi", "summary", "list", "form") and h["id"] == block["id"]) or h["id"].endswith(".batch")
        if not covered:
            lower("needs-host", f"Handler {h['id']}: {h['requirement'] or 'implement this action'}", f"需宿主 AI 实现 {h['id']}：{h['requirement'] or '此操作'}")
    title = p.get("title") or p.get("label") or p.get("text") or ""  # what a person sees on the page, to tell components apart
    out = {"id": block["id"], "type": typ, "name": block.get("name", ""), "title": str(title)[:80], "page": page.get("id"), "status": status,
           "reasons": reasons, "reads": sorted(set(reads)), "writes": sorted(set(writes)),
           "roles": block.get("roles") or [], "editRoles": p.get("editRoles") or [], "integrations": integrations,
           "contract": spec}
    return out


def report(doc):
    """All components of a design with their status, and totals per status."""
    handlers = {}
    for r in requirements(doc, strict=False):
        handlers.setdefault(r["id"].split(".")[0], []).append(r)
    items = []
    for page in doc.get("pages", []):
        for sec in page.get("sections", []):
            for block in sec.get("blocks", []):
                items.append(component(doc, page, block, handlers))
    counts = {k: sum(1 for i in items if i["status"] == k) for k in STATUSES}
    return {"schema": SCHEMA, "statuses": STATUSES, "components": items, "counts": counts}
