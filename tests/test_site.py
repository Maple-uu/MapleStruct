"""Phase 08.2a — the site document (ade.site/0.1): validation and its safety rules, templates, change summaries,
versioning through the design session, the workspace server's builder endpoints (draft autosave, proposal with
compare-and-swap, image upload checks, routing) and the browser migration checked against the Python validator.

Every test works on a temporary copy of the demo; MAPLESTRUCT_CONFIG_HOME / MAPLESTRUCT_DATA_DIR point to temporary folders.
Canvas interaction (drag on the grid, text editing, undo, copy between pages, try mode …) is verified in Edge by
evals/phase082_builder.py, not here.
"""
import base64
import copy
import http.client
import json
import os
import pathlib
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import unittest
import zlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.dont_write_bytecode = True
from maplestruct import capture, session as S, site as SITE, site_templates as ST, workspace_server as WS  # noqa: E402

TMP_ENV = tempfile.mkdtemp(prefix="ade-site-env-")
os.environ["MAPLESTRUCT_CONFIG_HOME"] = str(pathlib.Path(TMP_ENV) / "cfg")
os.environ["MAPLESTRUCT_DATA_DIR"] = str(pathlib.Path(TMP_ENV) / "data")
SCENARIOS = ("procurement", "lab", "company", "project", "analytics", "cms")


def sandbox():
    d = pathlib.Path(tempfile.mkdtemp(prefix="ade-site-"))
    shutil.copytree(ROOT / "examples" / "admin-demo", d / "examples" / "admin-demo", ignore=shutil.ignore_patterns("workspace", "*.png"))
    shutil.copytree(ROOT / "templates", d / "templates")
    return d, d / "examples" / "admin-demo" / "design-session"


def png_bytes(w=4, h=3):
    rows = b"".join(b"\x00" + bytes((10, 20, 30)) * w for _ in range(h))

    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b"")


def sample_site(lang="zh"):
    """A small but complete site: home page plus a form page (with the sample table its 'my requests' needs)."""
    doc = SITE.blank_site(lang)
    SITE.add_page(doc, "form", "仪器申请" if lang == "zh" else "Instrument request")
    return doc


def first_block(doc, btype):
    return next(b for _, _, b in SITE.blocks(doc) if b["type"] == btype)


class Model(unittest.TestCase):
    def test_blank_site_and_every_page_and_section_template_validate(self):
        for lang in ("zh", "en"):
            doc = SITE.blank_site(lang)
            self.assertEqual(SITE.validate(doc), [])
            for tid in ST.PAGES:
                p = SITE.add_page(doc, tid, None, lang)
                self.assertTrue(p["sections"] or tid == "blank", tid)
            for sid in ST.SECTIONS:
                sec, need = SITE.instantiate_section(sid, doc, lang)
                doc["pages"][0]["sections"].append(sec)
                doc["data"]["tables"].update(need)
            self.assertEqual(SITE.validate(doc), [], lang)
            self.assertEqual(SITE.lint(doc), [], "templates do not reference missing tables or columns")

    def test_every_element_type_with_its_defaults_is_valid(self):
        doc = SITE.blank_site("zh")
        sec = doc["pages"][0]["sections"][0] if doc["pages"][0]["sections"] else None
        if sec is None:
            sec = {"id": "s-all", "name": "all", "blocks": [], "decos": []}
            doc["pages"][0]["sections"].append(sec)
        taken = SITE.all_ids(doc)
        y = 0
        for t, spec in SITE.BLOCKS.items():
            props = SITE.localise(copy.deepcopy(ST.BLOCK_DEFAULTS.get(t, {})), "zh")
            for k in ("source", "target"):
                if props.get(k) and props[k] in ST.SAMPLE_TABLES:
                    doc["data"]["tables"][props[k]] = SITE.localise(copy.deepcopy(ST.SAMPLE_TABLES[props[k]]), "zh")
            w, h = spec["size"]
            sec["blocks"].append({"id": SITE.new_id("b", taken), "type": t, "props": props, "place": {"desktop": {"x": 0, "y": y, "w": w, "h": h}}})
            y += h
        for k in SITE.DECO_KINDS:
            d = {"id": SITE.new_id("d", taken), "kind": k, "style": {"fill": "accent", "opacity": 0.2}, "place": {"desktop": {"x": 10, "y": 5, "w": 20, "h": 40}}}
            if k == "path":
                d["d"] = "M0 0 L10 10 C 20 20 30 0 40 10 Z"
            sec["decos"].append(d)
        self.assertEqual(SITE.validate(doc), [])

    def test_registry_is_plain_json_and_describes_every_element(self):
        reg = json.loads(json.dumps(SITE.registry()))
        self.assertEqual(set(reg["blocks"]), set(SITE.BLOCKS))
        self.assertEqual(reg["columns"], 24)
        self.assertEqual(reg["row"], 8)
        for k, b in reg["blocks"].items():
            self.assertIn(b["cat"], reg["categories"], k)
            self.assertTrue(b["label"]["zh"] and b["label"]["en"], k)
        for k, s in reg["sections"].items():
            for b in s["blocks"]:
                self.assertIn(b["type"], reg["blocks"], k)
        for k, p in reg["pages"].items():
            for s in p["sections"]:
                self.assertIn(s, reg["sections"], k)

    def test_text_is_plain_text_and_unsafe_values_are_refused(self):
        base = sample_site()
        ok = copy.deepcopy(base)
        first_block(ok, "header")["props"]["title"] = "<script>alert(1)</script> & <b>粗体</b>"
        self.assertEqual(SITE.validate(ok), [], "markup is just text: stored and shown as typed, never parsed")
        cases = {
            "javascript link": lambda d: first_block(d, "form").update(props=dict(first_block(d, "form")["props"], doneLink={"url": "javascript:alert(1)"})),
            "data link": lambda d: first_block(d, "form").update(props=dict(first_block(d, "form")["props"], doneLink={"url": "data:text/html,x"})),
            "link to a missing page": lambda d: first_block(d, "form").update(props=dict(first_block(d, "form")["props"], doneLink={"page": "nowhere"})),
            "carriage return": lambda d: first_block(d, "header")["props"].update(title="a\rb"),
            "NUL": lambda d: first_block(d, "header")["props"].update(title="a\x00b"),
            "unknown property": lambda d: first_block(d, "header")["props"].update(onclick="x()"),
            "unknown element type": lambda d: first_block(d, "header").update(type="iframe"),
            "too wide": lambda d: first_block(d, "header")["place"].update(desktop={"x": 10, "y": 0, "w": 20, "h": 4}),
            "fractional cell": lambda d: first_block(d, "header")["place"].update(desktop={"x": 0.5, "y": 0, "w": 4, "h": 4}),
            "unknown device": lambda d: first_block(d, "header")["place"].update(watch={"x": 0, "y": 0, "w": 4, "h": 4}),
            "duplicate id": lambda d: d["pages"][1].update(id=d["pages"][0]["id"]),
            "home missing": lambda d: d.update(home="nowhere"),
            "extra key on the site": lambda d: d.update(script="x"),
            "css injection as colour": lambda d: d["pages"][0]["sections"].append({"id": "s-c", "blocks": [{"id": "b-c", "type": "icon", "props": {"name": "star", "color": "red;background:url(x)"},
                                                                                       "place": {"desktop": {"x": 0, "y": 0, "w": 2, "h": 4}}}]}),
        }
        for name, mut in cases.items():
            with self.subTest(name):
                d = copy.deepcopy(base)
                mut(d)
                self.assertNotEqual(SITE.validate(d), [], name)
                with self.assertRaises(SITE.SiteError):
                    SITE.check(d)

    def test_images_only_from_the_workspace_store_and_paths_only_plain(self):
        d = sample_site()
        d["pages"][0]["sections"].append({"id": "s-img", "blocks": [{"id": "b-img", "type": "image", "props": {"src": "", "alt": "x"},
                                                                      "place": {"desktop": {"x": 0, "y": 0, "w": 8, "h": 20}}}]})
        img = d["pages"][0]["sections"][-1]["blocks"][0]["props"]
        for good in ("asset:" + "a" * 24 + ".png", "asset:" + "0f" * 8 + ".jpg", "asset:" + "b" * 64 + ".webp", ""):
            img["src"] = good
            self.assertEqual(SITE.validate(d), [], good)
        for bad in ("../../secret.png", "http://example.com/x.png", "file:///C:/x.png", "asset:" + "a" * 24 + ".svg", "asset:../x.png", "data:image/png;base64,AAAA"):
            img["src"] = bad
            self.assertNotEqual(SITE.validate(d), [], bad)
        sec = d["pages"][0]["sections"][-1]
        sec["decos"] = [{"id": "d-p", "kind": "path", "d": "M0 0 L10 10\"/><script>x</script>", "place": {"desktop": {"x": 0, "y": 0, "w": 10, "h": 10}}}]
        self.assertTrue(any(".d:" in p for p in SITE.validate(d)), "drawing data: commands and numbers only")

    def test_link_rules(self):
        for ok in ({"page": "home"}, {"url": "https://example.org/a?b=1"}, {"url": "http://localhost:8000"}, {"url": "mailto:lab@example.org"}, None, {}):
            self.assertIsNone(SITE.link_problem(ok, {"home"}), ok)
        for bad in ({"url": "javascript:alert(1)"}, {"url": "ftp://x"}, {"url": "https://a b"}, {"url": "https://x/\"onmouseover"}, {"page": "Home"},
                    {"page": "x", "url": "https://a"}, "https://a", {"page": "missing"}):
            self.assertIsNotNone(SITE.link_problem(bad, {"home"}), bad)

    def test_summary_diff_says_what_changed_in_words(self):
        a = sample_site()
        b = copy.deepcopy(a)
        first_block(b, "header")["props"]["title"] = "新的标题"
        first_block(b, "form")["place"]["desktop"]["w"] = 12
        SITE.add_page(b, "list", "我的申请")
        b["pages"][0], b["pages"][1] = b["pages"][1], b["pages"][0]
        params = [r["param"] for r in SITE.summary_diff(a, b)]
        self.assertIn("page added", params)
        self.assertIn("page order", params)
        self.assertTrue(any(p.endswith("text edited") for p in params), params)
        self.assertTrue(any(p.endswith("moved or resized") for p in params), params)
        self.assertEqual(SITE.summary_diff(a, copy.deepcopy(a)), [])
        self.assertEqual(SITE.summary_diff(None, a)[0]["param"], "name")


class SessionSite(unittest.TestCase):
    def setUp(self):
        self.root, self.sdir = sandbox()

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def test_site_is_versioned_through_pending_and_approval_and_kept_on_select(self):
        st = S.load(self.sdir)
        doc = sample_site()
        ch = S.propose_site(st, doc, source="test")
        self.assertEqual(ch["kind"], "site")
        self.assertTrue(any(d["param"] == "page added" for d in ch["diff"]), ch["diff"])
        with self.assertRaises(S.SessionError):
            S.propose_site(st, doc)  # one pending change at a time
        S.accept(st, "test-user", user_confirmed=False)
        self.assertEqual(S.head_config(st)["site"], doc)
        sel = S.select(st, st["candidates"][0]["candidateId"])
        self.assertEqual(sel["config"]["site"], doc, "a new visual direction keeps the built site")
        S.reject(st, "test-user")
        with self.assertRaises(S.SessionError):
            S.propose_site(st, doc)  # identical to the approved version
        bad = copy.deepcopy(doc)
        bad["home"] = "nowhere"
        with self.assertRaises(S.SessionError):
            S.propose_site(st, bad)


class ServerSite(unittest.TestCase):
    def setUp(self):
        self.root, self.sdir = sandbox()
        self.srv, self.ws = WS.make_server(self.sdir)
        self.port = self.ws.port
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.cookie = f"ade_ws_{self.port}={self.ws.token}"

    def tearDown(self):
        self.srv.shutdown(); self.srv.server_close()
        shutil.rmtree(self.root, ignore_errors=True)

    def req(self, method, path, body=None, auth=True, csrf=True):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        h = {"Host": f"127.0.0.1:{self.port}"}
        if auth:
            h["Cookie"] = self.cookie
        if method == "POST":
            h["Content-Type"] = "application/json"
            if csrf:
                h["X-ADE-CSRF"] = self.ws.csrf
        c.request(method, path, body=json.dumps(body).encode() if body is not None else None, headers=h)
        r = c.getresponse()
        data = r.read()
        c.close()
        try:
            return r.status, json.loads(data), r
        except ValueError:
            return r.status, data, r

    def test_routing_builder_classic_and_canvas_policies(self):
        st, body, r = self.req("GET", "/")
        self.assertEqual(st, 200)
        self.assertIn(b"/ui/builder.js", body, "the site builder is the workspace's front page")
        self.assertIn("frame-ancestors 'none'", r.getheader("Content-Security-Policy"))
        st, body, _ = self.req("GET", "/classic")
        self.assertEqual(st, 200)
        self.assertIn(b"/ui/workspace.js", body, "the 08.1 layout workspace stays reachable")
        st, body, r = self.req("GET", "/ui/canvas.html")
        self.assertEqual(st, 200)
        csp = r.getheader("Content-Security-Policy")
        self.assertIn("frame-ancestors 'self'", csp, "only the builder itself may frame the canvas")
        self.assertIn("script-src 'self'", csp)
        self.assertNotIn("unsafe-eval", csp)
        self.assertEqual(self.req("GET", "/", auth=False)[0], 401)

    def test_state_carries_the_format_and_scenarios(self):
        st, state, _ = self.req("GET", "/api/state")
        self.assertEqual(st, 200)
        s = state["site"]
        self.assertIsNone(s["draft"]); self.assertIsNone(s["head"]); self.assertIsNone(s["pending"])
        self.assertEqual(set(s["registry"]["blocks"]), set(SITE.BLOCKS))
        self.assertEqual([x["id"] for x in s["scenarios"]], list(SCENARIOS))

    def test_draft_autosave_is_validated_and_does_not_change_the_session(self):
        etag = self.req("GET", "/api/state")[1]["etag"]
        doc = sample_site()
        st, body, _ = self.req("POST", "/api/site-draft", {"site": doc, "baseHead": "v1", "origin": "builder"})
        self.assertEqual(st, 200, body)
        self.assertTrue(body["saved"])
        state = self.req("GET", "/api/state")[1]
        self.assertEqual(state["site"]["draft"]["site"], doc)
        self.assertEqual(state["site"]["draft"]["baseHead"], "v1")
        self.assertEqual(state["etag"], etag, "a draft is not a change to the session")
        bad = copy.deepcopy(doc); first_block(bad, "form")["props"]["doneLink"] = {"url": "javascript:alert(1)"}
        self.assertEqual(self.req("POST", "/api/site-draft", {"site": bad})[0], 400)
        self.assertEqual(self.req("GET", "/api/state")[1]["site"]["draft"]["site"], doc, "a refused draft leaves the last good one")
        self.assertEqual(self.req("POST", "/api/site-draft", {"site": doc}, csrf=False)[0], 403)
        self.assertEqual(self.req("POST", "/api/site-draft-discard", {})[0], 200)
        self.assertIsNone(self.req("GET", "/api/state")[1]["site"]["draft"])

    def test_propose_uses_compare_and_swap_and_approval_needs_confirmation(self):
        doc = sample_site()
        self.req("POST", "/api/site-draft", {"site": doc})
        etag = self.req("GET", "/api/state")[1]["etag"]
        st, body, _ = self.req("POST", "/api/propose-site", {"site": doc, "etag": "stale"})
        self.assertEqual(st, 409)
        self.assertIsNone(S.load(self.sdir)["pending"], "nothing written on conflict")
        st, body, _ = self.req("POST", "/api/propose-site", {"site": doc, "etag": etag, "note": "仪器申请页"})
        self.assertEqual(st, 200, body)
        state = self.req("GET", "/api/state")[1]
        self.assertEqual(state["pending"]["kind"], "site")
        self.assertEqual(state["site"]["pending"], doc)
        self.assertIsNone(state["site"]["draft"], "proposing clears the draft")
        self.assertEqual(self.req("POST", "/api/accept", {"etag": state["etag"]})[0], 400, "approval needs the user's explicit confirmation")
        st, body, _ = self.req("POST", "/api/accept", {"etag": state["etag"], "confirm": True})
        self.assertEqual(st, 200, body)
        self.assertEqual(self.req("GET", "/api/state")[1]["site"]["head"], doc)

    def test_image_upload_checks_the_bytes_and_stores_by_hash(self):
        raw = png_bytes()
        st, body, _ = self.req("POST", "/api/asset-upload", {"data": "data:image/png;base64," + base64.b64encode(raw).decode()})
        self.assertEqual(st, 200, body)
        self.assertRegex(body["src"], r"^asset:[0-9a-f]{24}\.png$")
        name = body["src"].split(":", 1)[1]
        self.assertEqual((self.sdir / "assets" / name).read_bytes(), raw)
        st, data, r = self.req("GET", "/p/design-session/assets/" + name)
        self.assertEqual(st, 200); self.assertEqual(r.getheader("Content-Type"), "image/png"); self.assertEqual(data, raw)
        jpg = b"\xff\xd8\xff\xe0" + b"\x00" * 40
        self.assertTrue(self.req("POST", "/api/asset-upload", {"data": base64.b64encode(jpg).decode()})[1]["src"].endswith(".jpg"))
        webp = b"RIFF" + struct.pack("<I", 30) + b"WEBPVP8 " + b"\x00" * 22
        self.assertTrue(self.req("POST", "/api/asset-upload", {"data": base64.b64encode(webp).decode()})[1]["src"].endswith(".webp"))
        for name_, bad in (("svg", b"<svg xmlns='http://www.w3.org/2000/svg' onload='alert(1)'/>"), ("gif", b"GIF89a" + b"\x00" * 20),
                           ("html named .png", b"<html><script>x</script></html>"), ("empty", b"")):
            with self.subTest(name_):
                self.assertEqual(self.req("POST", "/api/asset-upload", {"data": base64.b64encode(bad).decode()})[0], 400)
        self.assertEqual(self.req("POST", "/api/asset-upload", {"data": "not base64!!"})[0], 400)
        big = b"\x89PNG\r\n\x1a\n" + b"\x00" * (WS.MAX_IMAGE + 1)
        self.assertEqual(self.req("POST", "/api/asset-upload", {"data": base64.b64encode(big).decode()})[0], 400, "over 3 MB")
        self.assertEqual(sorted(p.suffix for p in (self.sdir / "assets").iterdir()), [".jpg", ".png", ".webp"], "nothing else was written")


@unittest.skipUnless(capture.find_node(), "Node.js not found")
class BrowserMigration(unittest.TestCase):
    """The builder converts the demo pages in the browser; its output must satisfy the Python rules (one format, two implementations)."""

    def migrate(self, scenario, lang):
        p = subprocess.run([capture.find_node(), str(ROOT / "tools" / "js" / "site_migrate.mjs"), str(ROOT), scenario, lang],
                           capture_output=True, text=True, encoding="utf-8", timeout=60)
        self.assertEqual(p.returncode, 0, p.stderr[-800:])
        return json.loads(p.stdout)

    def test_every_scenario_and_language_converts_to_a_valid_site(self):
        for sc in SCENARIOS:
            for lang in ("zh", "en"):
                with self.subTest(scenario=sc, lang=lang):
                    doc = self.migrate(sc, lang)
                    self.assertEqual(SITE.validate(doc), [])
                    self.assertEqual(SITE.lint(doc), [])
                    self.assertEqual([p["id"] for p in doc["pages"]], ["dashboard", "orders", "request", "schedule", "analytics"])
                    self.assertEqual(doc["lang"], lang)

    def test_conversion_is_deterministic(self):
        self.assertEqual(self.migrate("lab", "zh"), self.migrate("lab", "zh"))


if __name__ == "__main__":
    unittest.main()
