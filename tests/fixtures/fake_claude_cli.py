"""Stand-in for the Claude Code CLI in tests and the builder e2e (MAPLESTRUCT_AI_CLI points here): no network, no account, no cost.

It speaks the same `-p --output-format stream-json` protocol: a system/init event, then one result event. What it answers
depends on markers in the request: [slow] waits (cancel test), [login] fails like a signed-out CLI, [question] only replies,
[invalid-once] answers wrongly the first time (repair test), [system] builds a whole system from modules. Anything else: rename the system, relabel the first key figure
and add an "仪器申请" (instrument request) page with a form. It refuses to answer when the safety flags are missing.
FAKE_AI_KEY_SOURCE sets the reported apiKeySource (default "none" = subscription login).
"""
import json
import os
import secrets
import sys
import time

args = sys.argv[1:]
if "--version" in args:
    print("9.9.9 (Claude Code stand-in)")
    sys.exit(0)


def emit(ev):
    sys.stdout.write(json.dumps(ev, ensure_ascii=False) + "\n")
    sys.stdout.flush()


prompt = sys.stdin.buffer.read().decode("utf-8")
emit({"type": "system", "subtype": "init", "apiKeySource": os.environ.get("FAKE_AI_KEY_SOURCE", "none"),
      "tools": ["StructuredOutput"], "model": "claude-stand-in", "claude_code_version": "9.9.9"})
need = ["-p", "--safe-mode", "--strict-mcp-config", "--no-session-persistence", "--json-schema", "--system-prompt"]
ok = all(f in args for f in need) and "--tools" in args and args[args.index("--tools") + 1] == ""
if any(k.upper().startswith("ANTHROPIC_") for k in os.environ):
    ok = False
request = prompt.split("\nREQUEST:\n", 1)[-1].split("\n\nYOUR PREVIOUS ANSWER", 1)[0]
retry = "YOUR PREVIOUS ANSWER WAS REJECTED" in prompt


def result(out=None, error=None):
    ev = {"type": "result", "subtype": "success" if error is None else "error_during_execution", "is_error": error is not None,
          "duration_ms": 900, "num_turns": 1, "usage": {"input_tokens": len(prompt) // 3, "output_tokens": 300}, "total_cost_usd": 0}
    if error is not None:
        ev["result"] = error
    else:
        ev["result"] = ""
        ev["structured_output"] = out
    emit(ev)


if not ok:
    result(error="stand-in: unsafe flags or API-key variables")
    sys.exit(1)
if "[slow]" in request:
    time.sleep(60)
if "[login]" in request:
    result(error="Not logged in · Please run /login")
    sys.exit(1)
if "[question]" in request:
    result({"reply": "这是一个问题的回答，没有修改任何内容。"})
    sys.exit(0)
if "[system]" in request:  # a whole system from modules, as a real model would answer "做一个…系统"
    result({"reply": "已生成“设备维修管理系统”：报修记录、维修流程、人员、项目与考勤，共 5 个页面。", "system": {
        "name": "设备维修管理系统", "roles": ["admin", "manager", "employee"], "modules": [
            {"module": "records", "nav": "报修", "description": "提交报修，管理员安排维修。", "editRoles": ["admin", "manager"],
             "table": {"id": "repairs", "name": "报修记录", "columns": [
                 {"key": "device", "label": "设备", "required": True}, {"key": "reporter", "label": "报修人"},
                 {"key": "day", "label": "报修日期", "type": "date"}, {"key": "cost", "label": "费用", "type": "number"},
                 {"key": "detail", "label": "故障描述", "long": True},
                 {"key": "state", "label": "状态", "type": "status", "options": ["待处理", "维修中", "已完成"]}]}},
            {"module": "workflow", "title": "维修流程", "nodes": [
                {"name": "提交报修", "kind": "start"}, {"name": "经理审批", "kind": "approval", "roles": ["manager"]},
                {"name": "维修", "kind": "human", "roles": ["employee"]}, {"name": "完成", "kind": "end"}, {"name": "驳回", "kind": "end"}],
             "edges": [{"from": "提交报修", "to": "经理审批"}, {"from": "经理审批", "to": "维修", "label": "通过"},
                       {"from": "经理审批", "to": "驳回", "label": "驳回"}, {"from": "维修", "to": "完成"}]},
            {"module": "people"}, {"module": "projects"}, {"module": "attendance-live", "roles": ["admin", "manager"]}]}})
    sys.exit(0)
doc = json.loads(prompt.split("CURRENT DOCUMENT (JSON):\n", 1)[1].split("\n\nREQUEST:\n", 1)[0])
if "[invalid-once]" in request and not retry:
    first = doc["pages"][0]["sections"][0]["id"]
    result({"reply": "x", "addBlocks": [{"section": first, "block": {"id": "b-bad", "type": "hologram", "props": {}, "place": {"desktop": {"x": 0, "y": 0, "w": 4, "h": 4}}}}]})
    sys.exit(0)
kpi = next((b for p in doc["pages"] for s in p.get("sections", []) for b in s.get("blocks", []) if b.get("type") == "kpi"), None)
x = secrets.token_hex(2)
page = {"id": f"p-req{x}", "title": "仪器申请", "nav": "仪器申请", "icon": "form", "sections": [{"id": f"s-req{x}", "blocks": [
    {"id": f"b-head{x}", "type": "header", "props": {"title": "仪器申请", "subtitle": "选择仪器和时段，提交后等待管理员审批。"},
     "place": {"desktop": {"x": 0, "y": 0, "w": 24, "h": 8}}},
    {"id": f"b-form{x}", "type": "form", "props": {"title": "申请信息", "submitLabel": "提交申请", "fields": [
        {"id": "instrument", "label": "仪器", "type": "select", "required": True, "options": ["共聚焦显微镜", "流式细胞仪"], "w": 6},
        {"id": "day", "label": "日期", "type": "date", "required": True, "w": 6},
        {"id": "purpose", "label": "用途", "type": "textarea", "w": 12}]},
     "place": {"desktop": {"x": 0, "y": 8, "w": 16, "h": 60}}}]}]}
out = {"reply": "已把系统改名为“仪器管理系统”，把第一个关键指标改为“待审批申请”，并新增了“仪器申请”页面。",
       "site": {"name": "仪器管理系统"}, "pages": [page]}
if kpi:
    out["update"] = [{"id": kpi["id"], "set": {"props": {"label": "待审批申请"}}}]
result(out)
