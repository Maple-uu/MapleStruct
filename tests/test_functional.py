"""Functional components: file import, workflow rules and runs, permissions, usage records, contracts, app spec, export."""
import hashlib
import io
import json
import sqlite3
import sys
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
DEPLOY = ROOT / "src/maplestruct/deployment"
sys.path.insert(0, str(DEPLOY))  # the exported application imports its modules side by side

from maplestruct import app_spec, site, site_export  # noqa: E402
from maplestruct.deployment import contract, tabular  # noqa: E402
import business  # noqa: E402
import operations  # noqa: E402


def xlsx(rows, sheet="Sheet1", extra_sheet=None, date_cells=()):
    """A minimal .xlsx written by hand (no third-party library): inline strings, numbers, one date style."""
    def col(i):
        s = ""
        i += 1
        while i:
            i, r = divmod(i - 1, 26)
            s = chr(65 + r) + s
        return s

    def sheet_xml(data):
        out = []
        for r, row in enumerate(data, 1):
            cells = []
            for c, v in enumerate(row):
                ref = f"{col(c)}{r}"
                if v is None:
                    continue
                if isinstance(v, (int, float)) and not isinstance(v, bool):
                    style = ' s="1"' if ref in date_cells else ""
                    cells.append(f'<c r="{ref}"{style}><v>{v}</v></c>')
                else:
                    cells.append(f'<c r="{ref}" t="inlineStr"><is><t>{v}</t></is></c>')
            out.append(f'<row r="{r}">{"".join(cells)}</row>')
        return ('<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>'
                + "".join(out) + "</sheetData></worksheet>")
    sheets = [(sheet, rows)] + ([extra_sheet] if extra_sheet else [])
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("[Content_Types].xml", "<Types/>")
        z.writestr("xl/workbook.xml", '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
                   'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>'
                   + "".join(f'<sheet name="{n}" sheetId="{i}" r:id="rId{i}"/>' for i, (n, _) in enumerate(sheets, 1))
                   + "</sheets></workbook>")
        z.writestr("xl/_rels/workbook.xml.rels", '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   + "".join(f'<Relationship Id="rId{i}" Target="worksheets/sheet{i}.xml"/>' for i in range(1, len(sheets) + 1))
                   + "</Relationships>")
        z.writestr("xl/styles.xml", '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
                   '<cellXfs><xf numFmtId="0"/><xf numFmtId="14"/></cellXfs></styleSheet>')
        for i, (_, data) in enumerate(sheets, 1):
            z.writestr(f"xl/worksheets/sheet{i}.xml", sheet_xml(data))
    return buf.getvalue()


class Import(unittest.TestCase):
    def test_xlsx_types_sheets_and_dates(self):
        raw = xlsx([["姓名", "工时", "日期"], ["李明", 8.5, 46357], ["王芳", 7, 46358]], extra_sheet=("项目", [["项目"], ["A"]]),
                   date_cells={"C2", "C3"})
        out = tabular.read(raw, "people.xlsx")
        self.assertEqual(out["sheets"], ["Sheet1", "项目"])
        self.assertEqual(out["header"], ["姓名", "工时", "日期"])
        self.assertEqual(out["types"], ["text", "number", "date"])
        self.assertEqual(out["rows"][0], ["李明", 8.5, "2026-12-01"])
        self.assertEqual(tabular.read(raw, "people.xlsx", "项目")["rows"], [["A"]])
        with self.assertRaises(tabular.TableFileError):
            tabular.read(raw, "people.xlsx", "missing")

    def test_csv_encodings_and_mapping_problems(self):
        out = tabular.read("姓名,工时\n李明,8\n王芳,很多\n".encode("gb18030"), "a.csv")
        self.assertEqual(out["types"], ["text", "text"])
        records, problems = tabular.map_rows(out, {"姓名": "name", "工时": "hours"}, [{"key": "name"}, {"key": "hours", "type": "number"}])
        self.assertEqual(records[0], {"name": "李明", "hours": 8})
        self.assertEqual(problems, [{"row": 3, "column": "工时", "value": "很多", "error": "not a number"}])

    def test_rejects_unsafe_or_unsupported_files(self):
        with self.assertRaises(tabular.TableFileError):
            tabular.read(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + bytes(100), "old.xls")
        bomb = io.BytesIO()
        with zipfile.ZipFile(bomb, "w") as z:
            z.writestr("xl/workbook.xml", '<!DOCTYPE x [<!ENTITY a "aaaa">]><workbook/>')
        with self.assertRaises(tabular.TableFileError):
            tabular.read(bomb.getvalue(), "x.xlsx")

    def test_exported_import_maps_labels_and_reports_rows(self):
        cols = [{"key": "name", "label": "姓名"}, {"key": "hours", "label": "工时", "type": "number"}]
        self.assertEqual(business.workbook("姓名,工时\n李明,8\n".encode(), cols, "a.csv"), [{"name": "李明", "hours": 8}])
        with self.assertRaisesRegex(ValueError, "row 2 工时"):
            business.workbook("姓名,工时\n李明,x\n".encode(), cols, "a.csv")
        with self.assertRaisesRegex(ValueError, "Unknown columns"):
            business.workbook("姓名,部门\n李明,x\n".encode(), cols, "a.csv")


FLOW = {"nodes": [{"name": "A", "kind": "start"}, {"name": "Split", "kind": "parallel"}, {"name": "Bot", "kind": "agent"},
                  {"name": "Person", "kind": "human"}, {"name": "Join", "kind": "merge"},
                  {"name": "Approve", "kind": "approval", "roles": ["manager"]}, {"name": "Done", "kind": "end"}, {"name": "Back", "kind": "end"}],
        "edges": [{"from": "A", "to": "Split"}, {"from": "Split", "to": "Bot"}, {"from": "Split", "to": "Person"},
                  {"from": "Bot", "to": "Join"}, {"from": "Person", "to": "Join"}, {"from": "Join", "to": "Approve"},
                  {"from": "Approve", "to": "Done", "label": "ok"}, {"from": "Approve", "to": "Back", "label": "no"}]}


class Workflow(unittest.TestCase):
    def test_graph_rules(self):
        start, outs, info = business.graph(FLOW["edges"], FLOW["nodes"])
        self.assertEqual(start, "A")
        self.assertEqual(info["Approve"]["label"], {"Done": "ok", "Back": "no"})
        bad = [({"edges": [{"from": "A", "to": "B"}, {"from": "B", "to": "A"}]}, "start"),
               ({"edges": [{"from": "A", "to": "B"}, {"from": "A", "to": "C"}, {"from": "A", "to": "D"}]}, "at most 2"),
               ({"nodes": [{"name": "C", "kind": "condition"}], "edges": [{"from": "C", "to": "B"}]}, "at least two"),
               ({"nodes": [{"name": "M", "kind": "merge"}], "edges": [{"from": "A", "to": "M"}]}, "joins at least two"),
               ({"edges": [{"from": "A", "to": "B"}, {"from": "C", "to": "D"}]}, "start")]
        for flow, msg in bad:
            with self.assertRaisesRegex(ValueError, msg):
                business.graph(flow.get("edges", []), flow.get("nodes", []))
        # legacy documents without nodes keep working
        self.assertEqual(business.graph([{"from": "x", "to": "y"}])[0], "x")

    def test_runs_parallel_merge_and_approval_roles(self):
        db = sqlite3.connect(":memory:")
        db.row_factory = sqlite3.Row
        db.executescript("CREATE TABLE wf_runs(id INTEGER PRIMARY KEY,block TEXT,state TEXT); CREATE TABLE wf_events(id INTEGER PRIMARY KEY,run INTEGER,body TEXT);")
        block = {"id": "b-flow", "type": "workflow", "props": FLOW}
        staff, boss = {"name": "li", "role": "employee"}, {"name": "wang", "role": "manager"}
        operations.workflow(db, block, staff, "wf-start", {"title": "Paper"})
        run = lambda: business.runs(db, "b-flow")[0]  # noqa: E731
        # starting does the start step; the parallel split routes by itself
        self.assertEqual(sorted(run()["active"]), ["Bot", "Person"])
        self.assertEqual([e["action"] for e in reversed(run()["history"])], ["start", "route"])
        operations.workflow(db, block, staff, "wf-step", {"run": 1, "node": "Bot"})
        self.assertEqual(run()["active"], ["Person"], "the merge waits for the other branch")
        self.assertEqual(run()["history"][0]["action"], "manual-complete", "an Agent step without a connector is recorded as manual")
        operations.workflow(db, block, staff, "wf-step", {"run": 1, "node": "Person"})
        self.assertEqual(run()["active"], ["Approve"])
        with self.assertRaises(PermissionError):
            operations.workflow(db, block, staff, "wf-step", {"run": 1, "node": "Approve", "to": "Done"})
        with self.assertRaisesRegex(ValueError, "Choose"):
            operations.workflow(db, block, boss, "wf-step", {"run": 1, "node": "Approve"})
        operations.workflow(db, block, boss, "wf-step", {"run": 1, "node": "Approve", "to": "Back", "decision": "reject"})
        self.assertEqual((run()["status"], run()["active"]), ("done", []))
        self.assertEqual([e["action"] for e in run()["history"][:2]], ["finish", "reject"])
        with self.assertRaisesRegex(ValueError, "not waiting"):
            operations.workflow(db, block, boss, "wf-step", {"run": 1, "node": "Approve", "to": "Done"})
        db.close()

    def test_template_roles_fit_the_system(self):
        # suggested step roles and data permissions keep only the account types the system has; none left = anyone
        for roles, want in [(["admin", "manager", "researcher"], ["manager"]), (["admin", "viewer"], None), ([], None)]:
            doc = site.blank_site("zh", "T")
            doc["roles"] = [{"id": r, "name": r} for r in roles]
            site.add_page(doc, "assignments")
            site.check(doc)
            flow = next(b for _, _, b in site.blocks(doc) if b["type"] == "workflow")
            approve = next(n for n in flow["props"]["nodes"] if n["kind"] == "approval")
            self.assertEqual(approve.get("roles"), want, roles)


def system(kind="hybrid"):
    doc = site.blank_site("zh", "Test")
    doc["roles"] = [{"id": "admin", "name": "管理员"}, {"id": "manager", "name": "经理"}, {"id": "employee", "name": "员工"}]
    for k in {"hybrid": ["people", "assignments", "resources", "usage"], "team": ["people", "projects"]}[kind]:
        site.add_page(doc, k)
    return doc


def table_block(doc, source):
    return next(b for _, _, b in site.blocks(doc) if b["type"] == "table" and b["props"].get("source") == source)


class Permissions(unittest.TestCase):
    def setUp(self):
        self.doc = system()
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
        operations.mutate(self.db, self.doc, account, state, payload, {})

    def test_read_only_says_why_and_figures_get_their_filter_column(self):
        people = table_block(self.doc, "people")
        people["props"]["editRoles"] = ["admin"]
        site.check(self.doc)
        view = lambda role: {b["id"]: b["props"] for b in business.blocks(business.snapshot(self.db, self.doc, {"name": "li", "role": role}, {})["site"])}  # noqa: E731
        usage = table_block(self.doc, "usage")
        self.assertEqual(view("employee")[people["id"]]["_readOnly"], "role")
        self.assertNotIn("_readOnly", view("admin")[people["id"]])
        self.assertEqual(view("admin")[usage["id"]]["_readOnly"], "source")
        # a KPI filtered by assignee type receives that column even if no table on the page showed it
        tables = business.access(self.doc, business.visible(self.doc, {"name": "li", "role": "admin"}), {"name": "li", "role": "admin"})[0]
        self.assertIn("assigneeType", tables["assignments"])
        self.assertIn("basis", tables["usage"], "how a cost was worked out reaches the page")

    def test_resent_usage_event_is_ignored_and_a_different_one_refused(self):
        event = {"agent": "A", "run_id": "r1", "source": "provider-api", "tokens": 5, "cost": 0.1, "currency": "USD", "cost_type": "provider-reported"}
        operations.usage(self.db, self.doc, dict(event))
        operations.usage(self.db, self.doc, dict(event))  # received again later: same figures, so it is a replay
        self.assertEqual(self.db.execute("SELECT count(*) FROM records WHERE src='usage'").fetchone()[0], 1)
        with self.assertRaisesRegex(ValueError, "Conflicting"):
            operations.usage(self.db, self.doc, dict(event, tokens=6))

    def test_edit_roles_are_enforced_by_the_server(self):
        people = table_block(self.doc, "people")
        form = next(b for _, _, b in site.blocks(self.doc) if b["type"] == "form" and b["props"].get("target") == "people")
        form["props"]["editRoles"] = people["props"]["editRoles"] = ["admin", "manager"]
        site.check(self.doc)
        self.change({"name": "wang", "role": "manager"}, {"block": form["id"], "op": "insert", "values": {"name": "李明"}})
        staff = {"name": "li", "role": "employee"}
        state = business.snapshot(self.db, self.doc, staff, {})
        self.assertTrue(next(b for b in business.blocks(state["site"]) if b["id"] == people["id"])["props"]["_readOnly"])
        with self.assertRaisesRegex(PermissionError, "view but not change"):
            self.change(staff, {"block": form["id"], "op": "insert", "values": {"name": "X"}})
        rid = self.db.execute("SELECT id FROM records").fetchone()[0]
        with self.assertRaises(PermissionError):
            self.change(staff, {"block": people["id"], "op": "delete", "record": rid})
        self.assertEqual(self.db.execute("SELECT count(*) FROM records").fetchone()[0], 1)

    def test_usage_records_keep_unknowns_and_cost_types_apart(self):
        doc = self.doc
        operations.usage(self.db, doc, {"agent": "A", "run_id": "1", "source": "provider-api", "tokens": 10, "cost": 0.5,
                                        "currency": "usd", "cost_type": "provider-reported"})
        operations.usage(self.db, doc, {"agent": "A", "run_id": "2", "source": "meter", "input_tokens": 4, "output_tokens": 6})
        rows = [json.loads(r[0]) for r in self.db.execute("SELECT body FROM records WHERE src='usage' ORDER BY id")]
        self.assertEqual((rows[0]["cost"], rows[0]["currency"], rows[0]["costType"]), (0.5, "USD", "provider-reported"))
        self.assertEqual((rows[1]["cost"], rows[1]["costType"], rows[1]["tokens"]), ("", "", 10), "unknown cost stays empty, not 0")
        for bad, msg in [({"cost": 1, "currency": "USD"}, "cost_type"), ({"cost": 1, "currency": "USD", "cost_type": "calculated"}, "basis"),
                         ({"source": "guess"}, "source"), ({"tokens": -1}, "whole number"), ({"cost": 1, "currency": "EUR", "cost_type": "estimated"}, "Mixed")]:
            with self.assertRaisesRegex(ValueError, msg):
                operations.usage(self.db, doc, dict({"agent": "B", "run_id": "x"}, **bad))
        operations.simulate(self.db, doc, "Research Agent (demo)", 2)
        sim = [json.loads(r[0]) for r in self.db.execute("SELECT body FROM records WHERE src='usage'")][2:]
        self.assertTrue(all(r["source"] == "simulated" and r["costType"] == "estimated" for r in sim))


class Contracts(unittest.TestCase):
    def test_statuses_are_honest(self):
        doc = system()
        page = doc["pages"][0]
        sec = page["sections"][0]
        taken = site.all_ids(doc)
        add = lambda t, props: sec["blocks"].append({"id": site.new_id("b", taken), "type": t, "props": props,  # noqa: E731
                                                     "place": {"desktop": {"x": 0, "y": 200, "w": 6, "h": 6}}})
        add("kpi", {"label": "Fixed", "value": "128"})
        add("button", {"label": "Run"})
        add("chart", {"source": "nope"})
        add("workflow", {"edges": [{"from": "a", "to": "b"}, {"from": "b", "to": "a"}]})
        doc["data"]["tables"]["people"]["origin"] = {"kind": "database", "access": "read-only"}
        site.check(doc)
        rep = {c["type"] + ("-db" if "people" in c["reads"] else ""): c["status"] for c in contract.report(doc)["components"]}
        self.assertEqual(rep["kpi"], "implemented")  # the template's bound KPIs …
        status = {c["id"]: c["status"] for c in contract.report(doc)["components"]}
        fixed, run, chart, flow = [b["id"] for b in sec["blocks"][-4:]]
        self.assertEqual([status[fixed], status[run], status[chart], status[flow]], ["needs-connection", "needs-host", "unsupported", "unsupported"])
        self.assertEqual(rep["table-db"], "needs-connection")

    def test_app_spec_has_permissions_workflows_and_lock(self):
        doc = system()
        flow = next(b for _, _, b in site.blocks(doc) if b["type"] == "workflow")
        flow["props"]["nodes"][4]["roles"] = ["manager"]  # 负责人审批
        site.check(doc)
        spec = app_spec.build(doc)
        self.assertEqual(spec["designLock"]["sha256"], app_spec.design_hash(doc))
        approve = flow["props"]["nodes"][4]["name"]
        steps = lambda r: {s["step"] for s in spec["permissions"][r]["workflowSteps"]}  # noqa: E731
        self.assertIn(approve, steps("manager"))
        self.assertNotIn(approve, steps("employee"))
        wf = next(w for w in spec["workflows"] if w["id"] == flow["id"])
        self.assertTrue(wf["valid"])
        self.assertIn("parallel", wf["semantics"])
        self.assertTrue(any(i["kind"] == "agent" for i in spec["integrations"]))
        self.assertNotIn("password", json.dumps(spec["data"]).lower())


def static(area, name):
    ui, demo = ROOT / "src/maplestruct/workspace_ui", ROOT / "examples/admin-demo"
    for base in {"ui": [ui], "site": [demo / "site"], "design-system": [demo / "design-system"]}.get(area, []):
        if (base / name).is_file():
            return base / name
    return None


class Export(unittest.TestCase):
    def test_exported_server_answers_and_first_run_setup_works(self):
        """Regression: the first-run handler must not shadow BaseRequestHandler.setup() (every request failed)."""
        import os, re, subprocess, tempfile, urllib.error, urllib.request  # noqa: E401
        doc = system("team")
        site.check(doc)
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            zipfile.ZipFile(io.BytesIO(site_export.application(doc, static))).extractall(tmp)
            env = dict(os.environ, MAPLESTRUCT_CONFIG_HOME=tmp + "/cfg", MAPLESTRUCT_DATA_DIR=tmp + "/data")
            proc = subprocess.Popen([sys.executable, "-u", "app.py", "serve", "--port", "0"], cwd=tmp, env=env,
                                    stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
            try:
                origin = proc.stdout.readline().strip()
                code = re.search(r"one-time code: (\S+)", proc.stdout.readline()).group(1)

                def call(path, body=None, cookie=""):
                    req = urllib.request.Request(origin + path, data=json.dumps(body).encode() if body is not None else None,
                                                 headers={"X-App-Request": "1", "Content-Type": "application/json", "Cookie": cookie})
                    try:
                        with urllib.request.urlopen(req, timeout=10) as r:
                            return r.status, json.loads(r.read() or b"{}"), r.headers.get("Set-Cookie", "")
                    except urllib.error.HTTPError as e:
                        return e.code, json.loads(e.read() or b"{}"), ""
                status, body, _ = call("/api/state")
                self.assertEqual((status, body["setup"], body["role"]), (401, True, "admin"))
                self.assertEqual(call("/api/setup", {"code": "wrong", "name": "a", "password": "x" * 12})[0], 403)
                status, _, cookie = call("/api/setup", {"code": code, "name": "boss", "password": "synthetic-password"})
                self.assertEqual(status, 200)
                status, state, _ = call("/api/state", cookie=cookie.split(";")[0])
                self.assertEqual((status, state["role"]), (200, "admin"))
                self.assertEqual(call("/api/setup", {"code": code, "name": "x", "password": "y" * 12})[0], 403, "setup closes after the first account")
            finally:
                proc.kill()
                proc.communicate()

    def test_zip_contains_runtime_spec_and_starters(self):
        doc = system("team")
        doc["data"]["tables"]["people"]["origin"] = {"kind": "import", "seed": True, "file": "people.xlsx"}
        doc["data"]["tables"]["people"]["rows"] = [{"name": "李明", "team": "A", "role": "x"}]
        site.check(doc)
        data = site_export.application(doc, static)
        names = set(zipfile.ZipFile(io.BytesIO(data)).namelist())
        self.assertTrue({"app.py", "tabular.py", "contract.py", "app-spec.json", "start.cmd", "start.sh", "private/design.json"} <= names)
        spec = json.loads(zipfile.ZipFile(io.BytesIO(data)).read("app-spec.json"))
        self.assertEqual(spec["data"]["models"]["people"]["initialRows"], 1)

    def test_exported_app_carries_the_runtime_licence(self):
        # Apache-2.0 §4: the runtime files are MapleStruct code, so the License and NOTICE go with every exported app
        doc = system("team")
        z = zipfile.ZipFile(io.BytesIO(site_export.application(doc, static)))
        legal = Path(site_export.__file__).parent / "legal"
        self.assertEqual(z.read("LICENSES/MapleStruct-LICENSE.txt"), (legal / "LICENSE.txt").read_bytes())
        self.assertEqual(z.read("LICENSES/MapleStruct-NOTICE.txt"), (legal / "NOTICE.txt").read_bytes())
        self.assertEqual(hashlib.sha256((legal / "LICENSE.txt").read_bytes()).hexdigest(),
                         "cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30")   # the official Apache-2.0 text
        self.assertIn("Apache License 2.0", z.read("README.txt").decode("utf-8"))


if __name__ == "__main__":
    unittest.main()
