"""Systems composed from modules (compose.py): the "new system" dialog and the AI assistant build from the same parts,
and what they build works in the exported application (records, figures, permissions, workflow)."""
import json
import os
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "src/maplestruct/deployment"))
_TMP = tempfile.mkdtemp()
os.environ.setdefault("MAPLESTRUCT_CONFIG_HOME", os.path.join(_TMP, "config"))
os.environ.setdefault("MAPLESTRUCT_DATA_DIR", os.path.join(_TMP, "data"))

from maplestruct import ai_assist, compose, site  # noqa: E402
from maplestruct.deployment import contract  # noqa: E402
import business  # noqa: E402
import operations  # noqa: E402

BOOKING = {"module": "records", "nav": "仪器预约", "description": "预约仪器，管理员审批。", "editRoles": ["admin", "manager"],
           "table": {"id": "instrument-booking", "name": "仪器预约", "columns": [
               {"key": "instrument", "label": "仪器", "options": ["共聚焦显微镜", "流式细胞仪"]},
               {"key": "person", "label": "预约人"}, {"key": "day", "label": "日期", "type": "date"},
               {"key": "hours", "label": "时长", "type": "number"}, {"key": "note", "label": "用途", "long": True},
               {"key": "state", "label": "状态", "type": "status", "options": ["待审批", "已批准", "已驳回"]}]}}
FLOW = {"module": "workflow", "title": "采购审批", "nodes": [
    {"name": "提交申请", "kind": "start"}, {"name": "经理审批", "kind": "approval", "roles": ["manager"]},
    {"name": "完成", "kind": "end"}, {"name": "退回", "kind": "end"}],
    "edges": [{"from": "提交申请", "to": "经理审批"}, {"from": "经理审批", "to": "完成", "label": "通过"},
              {"from": "经理审批", "to": "退回", "label": "驳回"}]}
PLAN = {"name": "实验室管理系统", "roles": ["admin", "manager", "researcher"],
        "modules": [{"module": "people"}, BOOKING, FLOW, {"module": "attendance-live", "roles": ["admin", "manager"]}]}


def blocks(doc, page=None, kind=None):
    return [b for p, _, b in site.blocks(doc) if (page is None or p["id"] == page) and (kind is None or b["type"] == kind)]


class Compose(unittest.TestCase):
    def test_a_plan_becomes_a_complete_working_system(self):
        doc = compose.compose(PLAN)
        site.check(doc)
        self.assertEqual(doc["name"], "实验室管理系统")
        self.assertEqual([p["nav"] for p in doc["pages"]], ["人员登记", "仪器预约", "采购审批", "考勤统计"])
        self.assertEqual(doc["home"], doc["pages"][0]["id"])
        self.assertEqual([r["id"] for r in doc["roles"]], ["admin", "manager", "researcher"])
        self.assertEqual(doc["pages"][3]["roles"], ["admin", "manager"])
        report = contract.report(doc)
        self.assertEqual(report["counts"]["unsupported"], 0)
        self.assertEqual(report["counts"]["needs-connection"], 0)
        self.assertEqual(site.lint(doc), [])

    def test_a_records_module_has_figures_records_form_and_views(self):
        doc = compose.compose(PLAN)
        page = doc["pages"][1]["id"]
        table = doc["data"]["tables"]["instrument-booking"]
        self.assertEqual([s["label"] for s in table["statuses"]], ["待审批", "已批准", "已驳回"])
        self.assertEqual([s["tone"] for s in table["statuses"]], ["pending", "approved", "rejected"])
        kinds = [b["type"] for b in blocks(doc, page)]
        self.assertEqual(kinds, ["header", "kpi", "kpi", "kpi", "kpi", "table", "form", "calendar", "chart"])
        form = blocks(doc, page, "form")[0]["props"]
        self.assertNotIn("state", [f["id"] for f in form["fields"]], "a new record starts in the first state")
        types = {f["id"]: f["type"] for f in form["fields"]}
        self.assertEqual(types, {"instrument": "select", "person": "text", "day": "date", "hours": "number", "note": "textarea"})
        self.assertTrue(form["fields"][0]["required"])
        self.assertEqual(blocks(doc, page, "table")[0]["props"]["editRoles"], ["admin", "manager"])
        kpis = [b["props"] for b in blocks(doc, page, "kpi")]
        self.assertTrue(all(k["source"] == "instrument-booking" and k["aggregate"] == "count" for k in kpis))
        self.assertEqual([k.get("filterValue") for k in kpis], [None, "s1", "s2", "s3"])

    def test_bad_plans_are_refused_with_the_reason(self):
        bad = [({"name": "x", "modules": []}, "modules"),
               ({"name": "x", "modules": [{"module": "nope"}]}, "not a module"),
               ({"name": "x", "roles": ["boss"], "modules": [{"module": "people"}]}, "unknown standard role"),
               ({"name": "x", "modules": [{"module": "people", "roles": ["admin"]}]}, "unknown roles"),
               ({"name": "x", "modules": [dict(BOOKING, editRoles=None, table=dict(BOOKING["table"], id="Bad Id"))]}, "table.id"),
               ({"name": "x", "modules": [dict(BOOKING, editRoles=None, table=dict(BOOKING["table"], columns=[{"key": "s", "type": "status", "options": ["a"]}]))]}, "2…8"),
               ({"name": "x", "roles": ["admin", "manager"], "modules": [dict(FLOW, edges=FLOW["edges"] + [{"from": "完成", "to": "提交申请"}])]}, "workflow"),
               ({"modules": [{"module": "people"}]}, "name")]
        for plan, msg in bad:
            with self.assertRaisesRegex(site.SiteError, msg, msg=str(plan)[:80]):
                compose.compose(plan)

    def test_a_website_form_stores_what_visitors_send_and_buttons_lead_somewhere(self):
        doc = compose.compose({"name": "课题组网站", "roles": ["admin", "viewer"],
                               "modules": [{"module": "home"}, {"module": "about"}, {"module": "contact"}]})
        contact = doc["pages"][2]
        form = blocks(doc, contact["id"], "form")[0]["props"]
        self.assertEqual(form["target"], "contact-entries")
        cols = [c["key"] for c in doc["data"]["tables"]["contact-entries"]["columns"]]
        self.assertEqual(cols, ["name", "email", "message", "submitted"])
        inbox = contact["sections"][-1]
        self.assertEqual((inbox["roles"], inbox["blocks"][0]["props"]["source"]), (["admin"], "contact-entries"),
                         "only administrators read what visitors sent")
        button = blocks(doc, doc["pages"][0]["id"], "button")[0]["props"]
        self.assertEqual(button["link"], {"page": doc["pages"][1]["id"]})
        works = {m["id"]: m["works"] for m in compose.catalog()}
        self.assertTrue(works["contact"] and works["people"] and works["usage"])
        self.assertFalse(works["dashboard"], "hand-typed figures are flagged, not presented as working")

    def test_recipes_are_ready_records_modules(self):
        doc = compose.compose({"name": "行政", "roles": ["admin", "employee"], "modules": [{"module": "leave"}, {"module": "purchase"}, {"module": "leave", "nav": "加班"}]})
        self.assertEqual([p["nav"] for p in doc["pages"]], ["请假申请", "采购申请", "加班"])
        self.assertEqual(sorted(doc["data"]["tables"]), ["leave", "leave-2", "purchase"])
        self.assertEqual([s["tone"] for s in doc["data"]["tables"]["purchase"]["statuses"]], ["pending", "approved", "ordered", "received", "rejected"])
        self.assertEqual(blocks(doc, doc["pages"][0]["id"], "table")[0]["props"]["editRoles"], ["admin"], "only roles the system has")
        en = compose.compose({"name": "Office", "lang": "en", "modules": [{"module": "tickets"}]})
        self.assertEqual(en["pages"][0]["nav"], "Tickets")
        self.assertEqual(contract.report(en)["counts"]["needs-connection"], 0)

    def test_every_catalog_module_composes(self):
        ids = [m["id"] for m in compose.catalog()]
        self.assertIn("people", ids)
        self.assertNotIn("blank", ids)
        self.assertNotIn("leave-request", ids, "a design-only page with a working replacement is not offered")
        self.assertEqual(len(ids), len(set(ids)))
        names = [m["name"] for m in compose.catalog()]
        self.assertEqual(len(names), len(set(names)), "no two modules share a name in the dialog")
        doc = compose.compose({"name": "全部", "roles": ["admin", "manager", "employee", "agent-operator"],
                               "modules": [{"module": i} for i in ids[:compose.MAX_MODULES]]})
        site.check(doc)
        doc2 = compose.compose({"name": "All", "lang": "en", "modules": [{"module": i} for i in ids[compose.MAX_MODULES:]] or [{"module": "home"}]})
        site.check(doc2)
        self.assertEqual(doc2["lang"], "en")


class ExportedApp(unittest.TestCase):
    """The composed records module stores, counts and protects records in the exported application."""

    def setUp(self):
        self.doc = compose.compose(PLAN)
        self.db = sqlite3.connect(":memory:")
        self.db.row_factory = sqlite3.Row
        sys.modules["business"].PRIVATE = Path("/nonexistent")
        self.db.executescript("""CREATE TABLE records(id INTEGER PRIMARY KEY,src TEXT,body TEXT); CREATE TABLE sources(src TEXT PRIMARY KEY,path TEXT,relation TEXT);
            CREATE TABLE runs(agent TEXT,run TEXT,body TEXT,PRIMARY KEY(agent,run)); CREATE TABLE settings(key TEXT PRIMARY KEY,value TEXT);
            CREATE TABLE wf_runs(id INTEGER PRIMARY KEY,block TEXT,state TEXT); CREATE TABLE wf_events(id INTEGER PRIMARY KEY,run INTEGER,body TEXT);""")

    def tearDown(self):
        self.db.close()

    def change(self, account, payload):
        state = business.snapshot(self.db, self.doc, account, {})
        return operations.mutate(self.db, self.doc, account, state, payload, {})

    def test_form_stores_a_record_that_figures_count_and_only_editors_change(self):
        page = self.doc["pages"][1]["id"]
        form, table = blocks(self.doc, page, "form")[0], blocks(self.doc, page, "table")[0]
        staff, boss = {"name": "李明", "role": "researcher"}, {"name": "王芳", "role": "manager"}
        self.change(staff, {"block": form["id"], "op": "insert", "values": {"instrument": "流式细胞仪", "person": "李明", "day": "2026-12-10", "hours": 2}})
        row = json.loads(self.db.execute("SELECT body FROM records WHERE src='instrument-booking'").fetchone()[0])
        self.assertEqual(row["state"], "s1", "a new record starts as 待审批")
        with self.assertRaises(ValueError):
            self.change(staff, {"block": form["id"], "op": "insert", "values": {"instrument": "不存在的仪器"}})
        rid = self.db.execute("SELECT id FROM records").fetchone()[0]
        with self.assertRaises(PermissionError):
            self.change(staff, {"block": table["id"], "op": "update", "record": rid, "values": {"state": "s2"}})
        self.change(boss, {"block": table["id"], "op": "update", "record": rid, "values": {"state": "s2"}})
        # the page receives the stored records; its figures are counted from them (site-render.js), per status
        rows = business.snapshot(self.db, self.doc, staff, {})["site"]["data"]["tables"]["instrument-booking"]["rows"]
        self.assertEqual([(r["instrument"], r["state"]) for r in rows], [("流式细胞仪", "s2")])

    def test_composed_workflow_runs_with_its_roles(self):
        flow = blocks(self.doc, self.doc["pages"][2]["id"], "workflow")[0]
        staff, boss = {"name": "李明", "role": "researcher"}, {"name": "王芳", "role": "manager"}
        operations.workflow(self.db, flow, staff, "wf-start", {"title": "离心机"})
        run = business.runs(self.db, flow["id"])[0]
        self.assertEqual(run["active"], ["经理审批"])
        with self.assertRaises(PermissionError):
            operations.workflow(self.db, flow, staff, "wf-step", {"run": 1, "node": "经理审批", "to": "完成"})
        operations.workflow(self.db, flow, boss, "wf-step", {"run": 1, "node": "经理审批", "to": "完成", "decision": "approve"})
        self.assertEqual(business.runs(self.db, flow["id"])[0]["status"], "done")


class Assistant(unittest.TestCase):
    """The AI chooses modules; the answer is stored as concrete pages so applying it later gives the same ids."""

    def test_system_answer_replaces_the_draft_and_applies_deterministically(self):
        base = site.blank_site("zh", "旧系统")
        out = {"reply": "好", "system": PLAN}
        new, info, probs = ai_assist.check(base, out)
        self.assertEqual(probs, [])
        self.assertNotIn("system", out, "stored as concrete pages")
        self.assertEqual([p["nav"] for p in new["pages"]], ["人员登记", "仪器预约", "采购审批", "考勤统计"])
        self.assertEqual(new["name"], "实验室管理系统")
        again, _ = ai_assist.merge(base, out, strict=False)
        self.assertEqual(again, new, "the same answer applied twice is the same document")
        edited = json.loads(json.dumps(base))
        edited["subtitle"] = "改过"
        rebased, _ = ai_assist.merge(edited, out, strict=False)
        self.assertEqual([p["id"] for p in rebased["pages"]], [p["id"] for p in new["pages"]])

    def test_modules_answer_adds_pages_and_keeps_the_rest(self):
        base = compose.compose({"name": "T", "roles": ["admin"], "modules": [{"module": "people"}]})
        out = {"reply": "好", "modules": [{"module": "leave-request"}, dict(BOOKING, editRoles=["admin"])]}
        new, info, probs = ai_assist.check(base, out)
        self.assertEqual(probs, [])
        self.assertEqual([p["nav"] for p in new["pages"]], ["人员登记", "请假申请", "仪器预约"])
        self.assertEqual(new["pages"][0], base["pages"][0])
        self.assertIn("instrument-booking", out["tables"])
        self.assertEqual(ai_assist.merge(base, out)[0], new)

    def test_a_bad_plan_goes_back_to_the_model_with_the_reason(self):
        base = site.blank_site("zh")
        _, _, probs = ai_assist.check(base, {"reply": "x", "system": {"name": "x", "modules": [{"module": "nope"}]}})
        self.assertTrue(probs and "not a module" in probs[0])

    def test_the_prompt_offers_modules_and_says_what_really_runs(self):
        prompt = ai_assist.build_prompt(site.blank_site("zh"), "做一个实验室管理系统")
        self.assertIn("MODULES (ready-made", prompt)
        self.assertIn("system: {name", prompt)
        self.assertIn("enforced by the server", prompt)
        self.assertNotIn("clickable prototype", prompt)


if __name__ == "__main__":
    unittest.main()
