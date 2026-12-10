"""Phase 08.1 — interactive workspace: layout model, sketches, SVG safety, Agent tasks, the local server's protections,
compare-and-swap writes, draft persistence, launcher reuse/stop, export of layout files and Python/JS CSS parity.

Every test works on a temporary copy of the demo (examples/admin-demo + templates); MAPLESTRUCT_CONFIG_HOME / MAPLESTRUCT_DATA_DIR
point to temporary folders. Browser interaction (drag, resize, sketch, keyboard) is verified in Edge by
evals/phase081_workspace.py, not here.
"""
import copy
import http.client
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.dont_write_bytecode = True
from maplestruct import capture, layout as LY, session as S, tasks as TQ, workspace as W, workspace_server as WS  # noqa: E402

TMP_ENV = tempfile.mkdtemp(prefix="ade-ws-env-")
os.environ["MAPLESTRUCT_CONFIG_HOME"] = str(pathlib.Path(TMP_ENV) / "cfg")
os.environ["MAPLESTRUCT_DATA_DIR"] = str(pathlib.Path(TMP_ENV) / "data")


def sandbox():
    d = pathlib.Path(tempfile.mkdtemp(prefix="ade-ws-"))
    shutil.copytree(ROOT / "examples" / "admin-demo", d / "examples" / "admin-demo", ignore=shutil.ignore_patterns("workspace", "*.png"))
    shutil.copytree(ROOT / "templates", d / "templates")
    return d, d / "examples" / "admin-demo" / "design-session"


SKETCH_WAVE = {"schema": LY.SKETCH_SCHEMA, "page": "dashboard", "note": "wave in the corner",
               "strokes": [{"tool": "pen", "points": [[900 + i * 8, 140 + 18 * ((-1) ** (i // 3)), 0.5] for i in range(24)], "stroke": "#1f2430", "width": 3}]}
SKETCH_WIRE = {"schema": LY.SKETCH_SCHEMA, "page": "dashboard", "strokes": [
    {"tool": "rect", "points": [[0, 0], [1200, 40]]},
    {"tool": "rect", "points": [[0, 60], [380, 140]]}, {"tool": "rect", "points": [[410, 60], [790, 140]]}, {"tool": "rect", "points": [[820, 60], [1200, 140]]},
    {"tool": "rect", "points": [[0, 170], [590, 500]]}, {"tool": "rect", "points": [[610, 170], [1200, 500]]},
    {"tool": "text", "points": [[30, 200]], "text": "chart"}, {"tool": "text", "points": [[640, 200]], "text": "日程"}]}


class LayoutModel(unittest.TestCase):
    def test_default_layout_valid_and_covers_every_mapped_component(self):
        lay = LY.default_layout()
        self.assertEqual(LY.validate(lay), [])
        for page, m in LY.MANIFEST["pages"].items():
            self.assertEqual(set(lay["pages"][page]["items"]), {n for n, v in m["nodes"].items() if v["parent"]})

    def test_validation_refuses_bad_structures(self):
        lay = LY.default_layout(["dashboard"])
        bad = copy.deepcopy(lay); bad["pages"]["dashboard"]["items"]["dashboard.kpis"]["parent"] = "dashboard.kpi-1"
        self.assertTrue(any("not a container" in p for p in LY.validate(bad)))
        cyc = copy.deepcopy(lay); cyc["pages"]["dashboard"]["items"]["dashboard.pair"]["parent"] = "dashboard.pair"
        self.assertTrue(LY.validate(cyc))
        gone = copy.deepcopy(lay); del gone["pages"]["dashboard"]["items"]["dashboard.chart"]
        self.assertTrue(any("missing" in p for p in LY.validate(gone)), "components are hidden, never removed")
        span = copy.deepcopy(lay); span["pages"]["dashboard"]["items"]["dashboard.chart"]["span"]["mobile"] = 13
        self.assertTrue(LY.validate(span))
        unknown = copy.deepcopy(lay); unknown["pages"]["dashboard"]["items"]["dashboard.chart"]["x"] = 10
        self.assertTrue(any("unknown item keys" in p for p in LY.validate(unknown)), "no absolute coordinates for business components")

    def test_move_reorders_and_reparents(self):
        lay = LY.move(LY.default_layout(["dashboard"]), "dashboard", "dashboard.chart", "dashboard", 0)
        it = lay["pages"]["dashboard"]["items"]
        self.assertEqual(it["dashboard.chart"]["order"], 0)
        lay = LY.move(lay, "dashboard", "dashboard.upcoming", "dashboard", 1)
        self.assertEqual(lay["pages"]["dashboard"]["items"]["dashboard.upcoming"]["parent"], "dashboard")
        locked = copy.deepcopy(lay); locked["pages"]["dashboard"]["items"]["dashboard.chart"]["locked"] = True
        with self.assertRaises(LY.LayoutError):
            LY.move(locked, "dashboard", "dashboard.chart", "dashboard", 3)

    def test_css_is_structural_responsive_and_never_absolute_for_components(self):
        lay = LY.default_layout(["dashboard"])
        lay["pages"]["dashboard"]["items"]["dashboard.chart"]["hidden"]["mobile"] = True
        css = LY.css(lay)
        self.assertIn("grid-template-columns: repeat(12, minmax(0, 1fr))", css)
        self.assertIn("@media (max-width: 1023px)", css)
        self.assertIn("@media (max-width: 639px)", css)
        self.assertIn('[data-ade-id="dashboard.chart"] { display: none;', css)
        self.assertNotIn("position: absolute", css)
        self.assertNotIn("url(", css)
        self.assertEqual(LY.css(None).strip(), "/* ADE layout: none (template composition applies) */")

    @unittest.skipUnless(capture.find_node(), "Node not available")
    def test_javascript_layout_compiler_matches_python(self):
        lay = LY.default_layout()
        it = lay["pages"]["dashboard"]["items"]
        it["dashboard.chart"].update({"order": 0, "minHeight": 320, "align": "center", "minWidth": 300, "maxWidth": 900})
        it["dashboard.recent"]["hidden"] = {"desktop": True, "tablet": False, "mobile": True}
        lay["pages"]["dashboard"]["containers"]["dashboard.pair"] = {"type": "row", "gap": 8, "align": "start", "justify": "space-between"}
        lay["pages"]["analytics"]["containers"]["analytics.pair"]["type"] = "stack"
        cases = [lay, LY.default_layout(), None]
        js = ROOT / "src" / "maplestruct" / "workspace_ui" / "layoutcss.js"
        code = ("const L=require(process.argv[1]);const c=JSON.parse(require('fs').readFileSync(0,'utf8'));"
                "process.stdout.write(JSON.stringify(c.map(x=>L.css(x))))")
        out = subprocess.run([capture.find_node(), "-e", code, str(js)], input=json.dumps(cases), capture_output=True, text=True, encoding="utf-8", check=True)
        self.assertEqual(json.loads(out.stdout), [LY.css(c) for c in cases])


class HostAdapter(unittest.TestCase):
    ADAPTER = {"page": "dashboard", "root": ".overview", "map": {"dashboard.kpis": ".summary", "dashboard.chart": ".distribution", "dashboard.upcoming": ".queue"}}

    def test_flattens_nested_groups_and_passes_the_integration_css_veto(self):
        lay = LY.default_layout(["dashboard"])
        lay["pages"]["dashboard"]["items"]["dashboard.pair"]["span"]["desktop"] = 6   # upcoming (4/12) inside a 6/12 group → 2/12
        out = LY.host_css(lay, self.ADAPTER)
        self.assertIn(".overview > .queue { grid-column: span 2 / span 2;", out)
        self.assertIn("@media (max-width: 639px)", out)
        import re
        self.assertIsNone(re.search(r"url\s*\(|@import|@font-face|/\*|\\|--ade-[\w-]+\s*:", out))
        self.assertEqual([a for a in re.findall(r"@[\w-]+", out)], ["@media", "@media"])

    def test_refusals_and_reading_order_risk(self):
        lay = LY.default_layout(["dashboard"])
        for bad in ({**self.ADAPTER, "root": "main > div"}, {**self.ADAPTER, "map": {"dashboard.nope": ".x"}},
                    {**self.ADAPTER, "map": {"dashboard.kpis": "#id"}}, {**self.ADAPTER, "page": "orders"}):
            with self.assertRaises(LY.LayoutError):
                LY.host_css(lay, bad)
        # default MapleStruct order: key figures, then the pair group (upcoming), then the chart
        self.assertEqual(LY.host_order_changes(lay, self.ADAPTER, [".summary", ".queue", ".distribution"]), [])
        self.assertTrue(LY.host_order_changes(lay, self.ADAPTER, [".summary", ".distribution", ".queue"]), "visual ≠ DOM order is reported")

    def test_case_f_mapping_is_a_registered_synthetic_fixture(self):
        from maplestruct import application, integration
        self.assertIn("examples/order-integration/mapping-081.json", application.FIXTURE_MAPPINGS)
        m = integration.mapping(ROOT / "examples" / "order-integration" / "mapping-081.json")
        self.assertEqual(m["cases"]["F"]["changes"][0]["category"], "layout-structure")
        self.assertIn("layout-structure", integration.STYLE_CATEGORIES)


class Decorations(unittest.TestCase):
    def test_sketch_to_decorations_returns_valid_editable_candidates(self):
        cands = LY.sketch_to_decorations(SKETCH_WAVE, "dashboard.head", [860, 100, 400, 80])
        self.assertEqual([c["source"]["method"] for c in cands], ["keep-vector", "local-smooth", "local-pattern", "local-band"])
        for c in cands:
            self.assertEqual(LY.validate_decoration(c), [])
            self.assertEqual(c["layer"], "back")
        keep, refined = cands[0], cands[1]
        self.assertTrue(keep["paths"][0]["d"].count("L") >= 20, "keep-vector keeps the drawn points")
        self.assertIn("C", refined["paths"][0]["d"], "refined is a smoothed spline")
        self.assertTrue(refined["paths"][0]["stroke"].startswith("token:"), "refined uses design tokens")

    def test_sketch_to_layout_uses_labels_geometry_and_keeps_everything(self):
        cands = LY.sketch_to_layout(SKETCH_WIRE, None, "dashboard")
        self.assertEqual(len(cands), 2)
        it = cands[0]["layout"]["items"]
        self.assertLess(it["dashboard.head"]["order"], it["dashboard.kpis"]["order"])
        self.assertLess(it["dashboard.kpis"]["order"], it["dashboard.chart"]["order"])
        self.assertEqual(it["dashboard.chart"]["span"]["desktop"], 6, "box width → column span")
        self.assertEqual(it["dashboard.upcoming"]["parent"], "dashboard", "labelled 日程 → upcoming")
        self.assertIn("dashboard.periods", cands[0]["undrawn"], "components not drawn are kept, not deleted")
        self.assertEqual(LY.validate({"schema": LY.SCHEMA, "pages": {"dashboard": cands[1]["layout"]}}), [])
        with self.assertRaises(LY.LayoutError):
            LY.sketch_to_layout({**SKETCH_WAVE}, None)

    def test_svg_import_allow_list(self):
        ok = LY.sanitize_svg('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><g fill="#123456"><circle cx="5" cy="5" r="4"/>'
                             '<rect x="1" y="1" width="2" height="2"/></g><path d="M0 0L10 10" stroke="#abc"/></svg>', anchor="dashboard.head")
        self.assertEqual(len(ok["paths"]), 3)
        self.assertEqual(ok["paths"][2]["stroke"], "#aabbcc")
        for bad in ('<svg><script>alert(1)</script></svg>', '<svg onload="x()"><path d="M0 0"/></svg>',
                    '<svg><a href="javascript:alert(1)"><path d="M0 0"/></a></svg>', '<svg><image href="http://x/y.png"/></svg>',
                    '<svg><style>@import url(http://x)</style></svg>', '<!DOCTYPE svg [<!ENTITY x "y">]><svg/>',
                    '<svg><foreignObject><div/></foreignObject></svg>', '<svg><path d="M0 0" style="fill:url(#x)"/></svg>',
                    '<svg><use href="#a"/></svg>', '<svg><path d="M0 0; alert(1)"/></svg>'):
            with self.assertRaises(LY.LayoutError, msg=bad):
                LY.sanitize_svg(bad, anchor="dashboard.head")

    def test_decoration_validation(self):
        d = LY.sketch_to_decorations(SKETCH_WAVE, "dashboard.head", [860, 100, 400, 80])[1]
        for k, v in (("layer", "middle"), ("opacity", 0), ("box", {"x": 0, "y": 0, "w": 0, "h": 5}), ("viewBox", [0, 0, 0, 1])):
            self.assertTrue(LY.validate_decoration({**d, k: v}), k)
        self.assertTrue(LY.validate_decoration({**d, "paths": [{"d": "M0 0", "fill": "red"}]}), "named colours outside tokens refused")
        self.assertTrue(LY.validate_decoration({**d, "onclick": "x"}))


class SessionIntegration(unittest.TestCase):
    def setUp(self):
        self.root, self.sdir = sandbox()

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def test_layout_is_versioned_through_pending_and_accept_and_kept_on_select(self):
        st = S.load(self.sdir)
        lay = LY.move(LY.default_layout(["dashboard"]), "dashboard", "dashboard.chart", "dashboard", 0)
        ch = S.propose_layout(st, lay, source="test", ops=[{"scope": "component:kpi", "param": "kpi_style", "value": "meter"}])
        self.assertEqual(ch["kind"], "layout")
        self.assertTrue(any(d["scope"].startswith("layout:") for d in ch["diff"]))
        self.assertTrue(any(d["param"] == "kpi_style" for d in ch["diff"]))
        v = S.accept(st, "test-user", user_confirmed=False)
        self.assertEqual(S.head_config(st)["layout"], lay)
        sel = S.select(st, st["candidates"][0]["candidateId"])
        self.assertEqual(sel["config"]["layout"], lay, "a new direction keeps the arranged structure")
        S.reject(st, "test-user")
        with self.assertRaises(S.SessionError):
            S.propose_layout(st, lay)  # identical to head
        bad = copy.deepcopy(lay); bad["pages"]["dashboard"]["items"]["dashboard.chart"]["span"]["desktop"] = 0
        with self.assertRaises(S.SessionError):
            S.propose_layout(st, bad)
        self.assertEqual(v["versionId"], st["head"])

    def test_export_writes_layout_files_from_the_approved_head_only(self):
        from maplestruct import cli
        st = S.load(self.sdir)
        cli._export(st, self.sdir)
        ds = self.sdir.parent / "design-system"
        self.assertIn("window.ADE_LAYOUT = null;", (ds / "layout.js").read_text(encoding="utf-8"))
        lay = LY.default_layout(["dashboard"])
        S.propose_layout(st, lay, source="test")
        cli._export(st, self.sdir)
        self.assertIn("null", (ds / "layout.js").read_text(encoding="utf-8"), "pending changes are not exported")
        S.accept(st, "test-user", user_confirmed=False)
        cli._export(st, self.sdir)
        self.assertIn('"dashboard.chart"', (ds / "layout.js").read_text(encoding="utf-8"))
        self.assertIn("grid-template-columns", (ds / "layout.css").read_text(encoding="utf-8"))


class Tasks(unittest.TestCase):
    def setUp(self):
        self.root, self.sdir = sandbox()

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def test_lifecycle_and_result_validation(self):
        t = TQ.create(self.sdir, kind="sketch-decoration", project="p", page="dashboard", selection=["dashboard.head"], version="v1",
                      instruction="wave", sketch="S-001")
        self.assertEqual(t["status"], "pending")
        for k in ("taskId", "project", "page", "selection", "designVersion", "instruction", "sketch", "protected", "expectedOutput", "status"):
            self.assertIn(k, t)
        with self.assertRaises(TQ.TaskError):
            TQ.complete(self.sdir, t["taskId"], "agent", {"kind": "plan", "plan": "x"})  # must be claimed first
        TQ.claim(self.sdir, t["taskId"], "claude-code")
        with self.assertRaises(TQ.TaskError):
            TQ.complete(self.sdir, t["taskId"], "agent", {"kind": "svg", "svg": "<svg><script/></svg>"})
        done = TQ.complete(self.sdir, t["taskId"], "claude-code", {"kind": "svg", "svg": '<svg viewBox="0 0 10 10"><path d="M0 5C3 0 7 10 10 5" stroke="#3b5bdb" fill="none"/></svg>'})
        self.assertEqual(done["status"], "completed")
        self.assertEqual(done["result"]["candidates"][0]["decoration"]["anchor"], "dashboard.head")
        with self.assertRaises(TQ.TaskError):
            TQ.load(self.sdir, "../session")


class Server(unittest.TestCase):
    def setUp(self):
        self.root, self.sdir = sandbox()
        self.srv, self.ws = WS.make_server(self.sdir)
        self.port = self.ws.port
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.cookie = f"ade_ws_{self.port}={self.ws.token}"

    def tearDown(self):
        self.srv.shutdown(); self.srv.server_close()
        shutil.rmtree(self.root, ignore_errors=True)

    def req(self, method, path, body=None, headers=None, auth=True, csrf=True, host=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        h = {"Host": host or f"127.0.0.1:{self.port}"}
        if auth:
            h["Cookie"] = self.cookie
        if method == "POST":
            h["Content-Type"] = "application/json"
            if csrf:
                h["X-ADE-CSRF"] = self.ws.csrf
        h.update(headers or {})
        c.request(method, path, body=json.dumps(body).encode() if body is not None else None, headers=h)
        r = c.getresponse()
        data = r.read()
        c.close()
        try:
            return r.status, json.loads(data), r
        except ValueError:
            return r.status, data, r

    def test_binds_loopback_only(self):
        self.assertEqual(self.srv.server_address[0], "127.0.0.1")

    def test_login_link_sets_httponly_samesite_cookie(self):
        st, _, r = self.req("GET", f"/?t={self.ws.token}", auth=False)
        self.assertEqual(st, 303)
        ck = r.getheader("Set-Cookie")
        self.assertIn("HttpOnly", ck); self.assertIn("SameSite=Strict", ck)
        self.assertEqual(self.req("GET", "/?t=wrong", auth=False)[0], 403)

    def test_protections(self):
        self.assertEqual(self.req("GET", "/api/state", auth=False)[0], 401)
        self.assertEqual(self.req("GET", "/api/state", host="evil.example:80")[0], 421, "DNS rebinding: foreign Host refused")
        self.assertEqual(self.req("POST", "/api/draft", {"layout": None}, csrf=False)[0], 403, "CSRF header required")
        self.assertEqual(self.req("POST", "/api/draft", {"layout": None}, headers={"Origin": "http://evil.example"})[0], 403)
        self.assertEqual(self.req("POST", "/api/draft", {"layout": None}, headers={"Content-Type": "text/plain"})[0], 415)
        self.assertEqual(self.req("POST", "/api/run", {"cmd": "calc"})[0], 404, "no command execution")
        for p in ("/p/site/../design-session/session.json", "/p/site/..%2f..%2fdesign-session/session.json", "/p/site/%2e%2e/design/brief.json",
                  "/ui/../workspace_server.py", "/p/site/C:/Windows/win.ini", "/p/design-session/preview/../session.json", "/p/site/.hidden"):
            self.assertEqual(self.req("GET", p)[0], 404, p)
        st, body, r = self.req("GET", "/p/site/index.html")
        self.assertEqual(st, 200); self.assertEqual(r.getheader("X-Content-Type-Options"), "nosniff")
        st, _, r = self.req("GET", "/")
        self.assertIn("frame-ancestors 'none'", r.getheader("Content-Security-Policy"))
        self.assertEqual(self.req("GET", "/api/ping", auth=False)[1]["app"], "ade-workspace")

    def test_compare_and_swap_never_overwrites_outside_changes(self):
        st, state, _ = self.req("GET", "/api/state")
        etag = state["etag"]
        lay = LY.move(LY.default_layout(["dashboard"]), "dashboard", "dashboard.chart", "dashboard", 0)
        # the CLI / an Agent changes the session after the GUI read it
        s = S.load(self.sdir); S.propose(s, [{"scope": "global", "param": "density", "value": "compact"}], source="cli"); S.accept(s, "cli-user", user_confirmed=False); S.save(s, self.sdir)
        st, body, _ = self.req("POST", "/api/propose-layout", {"layout": lay, "etag": etag})
        self.assertEqual(st, 409)
        self.assertEqual(S.load(self.sdir)["head"], "v2", "the outside change is intact")
        st, body, _ = self.req("POST", "/api/propose-layout", {"layout": lay, "etag": body["etag"]})
        self.assertEqual(st, 200, body)
        self.assertEqual(S.load(self.sdir)["pending"]["kind"], "layout")
        self.assertEqual(self.req("POST", "/api/accept", {"etag": body["etag"]})[0], 400, "approval needs explicit confirmation")
        st, body, _ = self.req("POST", "/api/accept", {"etag": body["etag"], "confirm": True})
        self.assertEqual(st, 200)
        v = S.version(S.load(self.sdir), body["result"])
        self.assertTrue(v["userConfirmed"]); self.assertIn("(MapleStruct workspace)", v["approvedBy"])

    def test_draft_persists_for_crash_recovery_and_is_validated(self):
        lay = LY.default_layout(["dashboard"])
        st, body, _ = self.req("POST", "/api/draft", {"layout": lay, "ops": [{"scope": "global", "param": "density", "value": "compact"}], "baseHead": "v1"})
        self.assertEqual(st, 200)
        self.assertEqual(self.req("GET", "/api/state")[1]["draft"]["layout"], lay)
        bad = copy.deepcopy(lay); bad["pages"]["dashboard"]["items"]["dashboard.chart"]["parent"] = "nowhere"
        self.assertEqual(self.req("POST", "/api/draft", {"layout": bad})[0], 400)
        self.assertEqual(self.req("POST", "/api/draft", {"layout": lay, "ops": [{"rm": "-rf"}]})[0], 400)

    def test_sketch_save_convert_proposal_and_task(self):
        st, body, _ = self.req("POST", "/api/sketch-save", {"sketch": SKETCH_WAVE})
        self.assertEqual(st, 200)
        sid = body["sketchId"]
        st, body, _ = self.req("POST", "/api/sketch-convert", {"sketchId": sid, "mode": "decoration", "anchor": "dashboard.head", "anchorRect": [860, 100, 400, 80]})
        self.assertEqual(st, 200, body)
        self.assertEqual(body["proposal"]["status"], "open")
        self.assertEqual(self.req("POST", "/api/sketch-convert", {"sketchId": "../x", "mode": "decoration"})[0], 400)
        self.assertEqual(self.req("POST", "/api/sketch-save", {"sketch": {"schema": LY.SKETCH_SCHEMA, "page": "dashboard", "strokes": [{"tool": "laser"}]}})[0], 400)
        st, body, _ = self.req("POST", "/api/task-create", {"kind": "sketch-decoration", "page": "dashboard", "selection": ["dashboard.head"], "instruction": "refine", "sketchId": sid,
                                                          "screenshot": "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="})
        self.assertEqual(st, 200, body)
        self.assertEqual(body["task"]["status"], "pending")
        self.assertTrue((self.sdir / body["task"]["screenshot"]).is_file())
        self.assertEqual(self.req("POST", "/api/task-create", {"kind": "instruction", "instruction": "x", "screenshot": "data:image/png;base64,PHN2Zz4="})[0], 400, "not a PNG")
        self.assertEqual(self.req("POST", "/api/svg-import", {"svg": "<svg onload='x'/>"})[0], 400)


class Launcher(unittest.TestCase):
    def test_start_reuse_and_stop(self):
        root, sdir = sandbox()
        try:
            a = W.ensure(sdir, mode="headless", idle=120)
            self.assertEqual(a["status"], "started")
            b = W.ensure(sdir, mode="headless")
            self.assertEqual(b["status"], "reused")
            self.assertEqual(a["pid"], b["pid"], "repeated calls never start a second server")
            self.assertTrue(pathlib.Path(a["launcher"]).is_file(), "one-click fallback launcher")
            self.assertTrue(W.status(sdir)["running"])
            self.assertEqual(W.stop(sdir)["status"], "stopped")
            self.assertFalse(W.status(sdir)["running"])
        finally:
            W.stop(sdir)
            time.sleep(0.3)
            shutil.rmtree(root, ignore_errors=True)

    def test_other_commands_never_start_the_gui(self):
        root, sdir = sandbox()
        try:
            for args in (["version"], ["config", "show"], ["session", "diff", str(sdir)]):
                subprocess.run([sys.executable, str(ROOT / "scripts" / "maplestruct.py"), "design", *args], capture_output=True, check=False, cwd=str(root))
            self.assertIsNone(W.runtime(sdir))
        finally:
            shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
