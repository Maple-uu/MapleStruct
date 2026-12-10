"""Phase 03.2 — declarative parameter registry: validation, extension without code changes, scopes, locks,
compatibility constraints, migrations with backup/rollback, historical compatibility and Python ↔ JS parity."""
import copy
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from maplestruct import capture, preferences, previews, registry_tools, session as S, templates, theme  # noqa: E402
from maplestruct import params as P  # noqa: E402

ENGINE = ROOT / "examples" / "admin-demo" / "studio" / "engine.js"
# the research-pipeline example stays in the development folder (it quotes a third-party dataset); a release has only admin-demo
RESEARCH = ROOT / "examples" / "research-pipeline"
SESSIONS = [p for p in (ROOT / "examples" / "admin-demo" / "design-session", RESEARCH / "design-session") if p.is_dir()]

FOCUS = {"id": "focus_ring", "label": "Focus ring weight", "type": "enum", "values": ["thin", "regular", "thick"], "default": "regular",
         "scopes": ["global", "page", "component"], "group": "detail", "control": "select", "structural": False, "visualWeight": 0.25,
         "lockable": True, "css": {"mode": "map", "vars": {"focus-ring-width": {"thin": "1px", "regular": "2px", "thick": "3px"},
                                                           "focus-ring-offset": {"thin": "1px", "regular": "2px", "thick": "2px"}}},
         "a11y": "≥ 1px focus indicator; offset keeps it visible on filled controls", "since": 2}
GUTTER = {"id": "content_gutter", "label": "Content gutter (px)", "type": "integer", "min": 8, "max": 32, "step": 8, "default": 16,
          "scopes": ["global", "page"], "group": "spacing", "control": "range", "structural": False, "visualWeight": 0.25,
          "lockable": False, "css": {"mode": "value", "vars": {"content-gutter": "{value}px"}}, "since": 2}


def extended(*params, **meta):
    reg = P.extend(P.load(), list(params))
    reg.update(meta)
    return reg


class RegistryBase(unittest.TestCase):
    def setUp(self):
        self.core = P.load()

    def tearDown(self):
        P.activate(self.core)


class CoreRegistry(RegistryBase):
    def test_core_file_is_valid_and_reproduces_the_historical_surface(self):
        self.assertEqual(P.validate_registry(self.core), [])
        self.assertEqual(len(P.REGISTRY), 27)                 # 22 historical + 5 Phase 08 component structures (D-080)
        self.assertEqual(self.core["schemaVersion"], 1)
        self.assertEqual(P.REGISTRY["layout"][2], False)
        self.assertEqual(P.REGISTRY["font_size"][0], (13, 14, 15, 16))
        self.assertEqual(P.REGISTRY["accent"][0], "hex")
        for k, s in P.SPEC.items():
            for field in ("label", "type", "default", "scopes", "control", "css", "visualWeight", "group"):
                self.assertIn(field, s, f"{k} misses {field}")
        self.assertEqual(P.SPEC["layout"]["renderer"]["adapter"], "page-composition")

    def test_invalid_registries_are_rejected(self):
        bad_cases = {
            "duplicate": extended(dict(FOCUS), dict(FOCUS)),
            "default": extended(dict(FOCUS, default="huge")),
            "map-gap": extended(dict(FOCUS, css={"mode": "map", "vars": {"focus-ring-width": {"thin": "1px"}}})),
            "engine-reserved": extended(dict(FOCUS, css={"mode": "engine"})),
            "control": extended(dict(FOCUS, control="range")),
            "scopes": extended(dict(FOCUS, scopes=["page"])),
            "compat-unknown": extended(dict(FOCUS, compat=[{"when": {"nope": ["x"]}, "forbid": {"layout": ["stack"]}}])),
            "integer-range": extended(dict(GUTTER, min=40)),
            "value-template": extended(dict(GUTTER, css={"mode": "value", "vars": {"content-gutter": "px"}})),
        }
        for name, reg in bad_cases.items():
            self.assertTrue(P.validate_registry(reg), name)
            with self.assertRaises(ValueError, msg=name):
                P.activate(reg)
        self.assertEqual(len(P.REGISTRY), 27)       # failed activation leaves the live registry untouched


class Extension(RegistryBase):
    """A new ordinary parameter is ONE registry entry: no Python, JS, Studio or Gallery code changes."""

    def setUp(self):
        super().setUp()
        self.base_css = theme.compile({"template": "t", "global": {}, "pages": {}, "components": {}})["css"]
        P.activate(extended(FOCUS, GUTTER, registryVersion=2))

    def test_validation_scopes_and_compiled_tokens(self):
        self.assertEqual(P.check_op({"scope": "page:orders", "param": "focus_ring", "value": "thick"}), [])
        self.assertTrue(P.check_op({"scope": "global", "param": "focus_ring", "value": "huge"}))
        self.assertEqual(P.check_op({"scope": "page:orders", "param": "content_gutter", "value": 24}), [])
        self.assertTrue(P.check_op({"scope": "component:table", "param": "content_gutter", "value": 24}))   # page/global only
        self.assertTrue(P.check_op({"scope": "global", "param": "content_gutter", "value": 20}))            # off-step
        cfg = {"template": "t", "global": {"focus_ring": "thin"}, "pages": {"orders": {"focus_ring": "thick", "content_gutter": 32}},
               "components": {"table": {"focus_ring": "regular"}}}
        out = theme.compile(cfg)
        root, rest = out["css"].split("/* scope ", 1)
        self.assertIn("--ade-focus-ring-width: 1px;", root)
        self.assertIn("--ade-content-gutter: 16px;", root)
        self.assertIn('[data-page="orders"] {\n', rest)
        orders = rest.split('[data-page="orders"] {')[1].split("}")[0]
        self.assertIn("--ade-focus-ring-width: 3px;", orders)
        self.assertIn("--ade-content-gutter: 32px;", orders)
        table = rest.split('[data-component="table"] {')[1].split("}")[0]
        self.assertIn("--ade-focus-ring-width: 2px;", table)
        self.assertNotIn("content-gutter", table)                 # isolation: only what the scope changes is re-declared
        self.assertNotIn("--ade-color-", orders)                  # an unrelated scoped param does not touch colours
        self.assertEqual(out["dtcg"]["extra"]["focus-ring-width"]["$value"], "1px")

    def test_tools_pick_it_up_generically(self):
        reg = P.registry_json()
        self.assertEqual((reg["content_gutter"]["control"], reg["content_gutter"]["min"], reg["content_gutter"]["max"]), ("range", 8, 32))
        self.assertEqual(reg["focus_ring"]["scopes"], ["global", "page", "component"])
        self.assertEqual(preferences.validate([{"eventId": "P-1", "action": "set", "scope": {"user": "u"}, "key": "focus_ring",
                                                "value": "thick", "source": "t", "reason": "r"}]), [])
        self.assertIn("focus_ring", templates.generate([{"params": {}}], seed=0)["params"])
        st = S.new({"org": "o", "user": "u", "project": "p"}, {}, [{"candidateId": "c", "params": {"focus_ring": "thin"}}])
        S.select(st, "c")
        S.accept(st, "test")
        lk = S.lock(st, "global", "focus_ring", "brand focus style", "test")
        self.assertEqual(lk["value"], "thin")
        with self.assertRaises(S.LockConflict):
            S.propose(st, [{"scope": "global", "param": "focus_ring", "value": "thick"}])
        S.propose(st, [{"scope": "page:orders", "param": "focus_ring", "value": "thin"}])  # same value at a page: allowed
        S.reject(st, "test")
        with self.assertRaises(S.SessionError):
            S.lock(st, "global", "content_gutter", "x", "test")                            # declared lockable: false

    def test_removing_the_extension_restores_byte_identical_output(self):
        P.activate(self.core)
        self.assertEqual(theme.compile({"template": "t", "global": {}, "pages": {}, "components": {}})["css"], self.base_css)


class Compatibility(RegistryBase):
    def test_declared_constraints_are_enforced_at_compile(self):
        P.activate(extended(dict(FOCUS, compat=[{"when": {"layout": ["stack"]}, "forbid": {"nav": ["rail"]},
                                                 "reason": "a single 880px column cannot host a rail"}])))
        theme.compile({"template": "t", "global": {"layout": "stack", "nav": "topbar"}, "pages": {}, "components": {}})
        with self.assertRaisesRegex(ValueError, "incompatible"):
            theme.compile({"template": "t", "global": {"layout": "stack", "nav": "rail"}, "pages": {}, "components": {}})

    def test_every_stored_design_is_valid_under_the_live_registry(self):
        r = registry_tools.check(SESSIONS + [ROOT / "templates"] + ([RESEARCH / "templates"] if RESEARCH.is_dir() else []))
        self.assertTrue(r["ok"], r["failed"][:3])
        self.assertGreaterEqual(r["summary"]["approved-version"], 1)
        for sd in SESSIONS:
            self.assertEqual(S.verify(S.load(sd)), [])               # historical hashes untouched


class Migration(RegistryBase):
    V2 = {"to": 2, "renameValue": {"focus_ring": {"regular": "medium"}}}

    def setUp(self):
        super().setUp()
        v1 = extended(FOCUS)
        P.activate(v1)
        st = S.new({"org": "o", "user": "u", "project": "p"}, {}, [{"candidateId": "c", "params": {"focus_ring": "regular"}}])
        S.select(st, "c")
        S.accept(st, "test")
        self.st = st
        focus2 = dict(FOCUS, values=["thin", "medium", "thick"], default="medium",
                      css={"mode": "map", "vars": {"focus-ring-width": {"thin": "1px", "medium": "2px", "thick": "3px"}}})
        self.v2 = P.extend(self.core, [focus2])
        self.v2.update(registryVersion=2, migrations=[self.V2])
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = pathlib.Path(self.tmp.name)
        tpl = json.loads(sorted((ROOT / "templates").glob("*.json"))[0].read_text(encoding="utf-8-sig"))   # a complete template
        tpl.update(templateId="t1", references=[], origin="ade-generated (test)")
        tpl["params"]["focus_ring"] = "regular"
        (self.dir / "t1.json").write_text(json.dumps(tpl), encoding="utf-8")
        self.original = (self.dir / "t1.json").read_bytes()

    def tearDown(self):
        self.tmp.cleanup()
        super().tearDown()

    def test_read_time_upgrade_keeps_history_hashes(self):
        P.activate(self.v2)
        v = self.st["versions"][0]
        self.assertEqual(S.verify(self.st), [])                       # stored config not rewritten
        self.assertEqual(v["config"]["global"]["focus_ring"], "regular")
        self.assertEqual(theme.resolve(v["config"])["focus_ring"], "medium")
        self.assertIn("--ade-focus-ring-width: 2px;", theme.compile(v["config"])["css"])

    def test_file_migration_with_backup_and_rollback(self):
        P.activate(self.v2)
        dry = registry_tools.migrate(self.dir)
        self.assertFalse(dry["applied"])
        self.assertEqual(dry["changes"][0]["after"]["focus_ring"], "medium")
        self.assertEqual((self.dir / "t1.json").read_bytes(), self.original)          # dry run writes nothing
        res = registry_tools.migrate(self.dir, apply=True)
        self.assertTrue(res["applied"], res)
        doc = json.loads((self.dir / "t1.json").read_text(encoding="utf-8"))
        self.assertEqual((doc["params"]["focus_ring"], doc["registryVersion"]), ("medium", 2))
        self.assertTrue(pathlib.Path(res["backup"], "manifest.json").exists())
        back = registry_tools.rollback(self.dir)
        self.assertEqual(back["restored"], ["t1.json"])
        self.assertEqual((self.dir / "t1.json").read_bytes(), self.original)

    def test_failed_validation_rolls_back_automatically(self):
        broken = copy.deepcopy(self.v2)
        broken["migrations"] = [{"to": 2, "renameValue": {"focus_ring": {"regular": "bogus"}}}]
        P.activate(broken)
        res = registry_tools.migrate(self.dir, apply=True)
        self.assertFalse(res["applied"])
        self.assertTrue(res["rolledBack"])
        self.assertEqual((self.dir / "t1.json").read_bytes(), self.original)

    def test_rollback_refuses_to_overwrite_later_edits(self):
        P.activate(self.v2)
        registry_tools.migrate(self.dir, apply=True)
        (self.dir / "t1.json").write_text("{}", encoding="utf-8")
        self.assertIn("error", registry_tools.rollback(self.dir))
        self.assertEqual(registry_tools.rollback(self.dir, force=True)["restored"], ["t1.json"])


@unittest.skipUnless(capture.find_node(), "Node not available")
class EngineParity(RegistryBase):
    """Python theme.compile and the Studio's engine.js must produce byte-identical CSS from the same registry."""

    def js(self, configs):
        with tempfile.TemporaryDirectory() as d:
            jf = pathlib.Path(d) / "job.json"
            jf.write_text(json.dumps({"engine": str(ENGINE), "registry": P.registry_json(), "configs": configs}), encoding="utf-8")
            p = subprocess.run([capture.find_node(), str(ROOT / "tools" / "js" / "engine_parity.mjs"), str(jf)], capture_output=True,
                               text=True, encoding="utf-8", timeout=120)
        self.assertEqual(p.returncode, 0, p.stderr[-800:])
        return json.loads(p.stdout)

    def configs(self):
        cfgs = {}
        for t in (templates.load(RESEARCH / "templates") if RESEARCH.is_dir() else []):
            cfgs["tpl:" + t["templateId"]] = {"template": t["templateId"], "global": t["params"], "pages": {}, "components": {}}
        for sd in SESSIONS:
            st = S.load(sd)
            cfgs.update({f"{sd.parent.name}:{v['versionId']}": v["config"] for v in st["versions"]})
            cfgs.update({f"{sd.parent.name}:cand:{c['candidateId']}": previews.candidate_config(c) for c in st["candidates"]})
        cfgs["scoped"] = {"template": "x", "global": {"accent": "#0ca678", "theme": "dark", "backdrop": "tint"},
                          "pages": {"orders": {"table": "zebra", "accent": "#d6336c", "card": "brutal"}},
                          "components": {"nav": {"radius": "large"}, "table": {"density": "compact", "button": "pill"}}}
        return cfgs

    def test_core_registry_parity(self):
        cfgs = self.configs()
        out = self.js(cfgs)
        bad = [k for k, c in cfgs.items() if out[k].get("css") != theme.compile(c)["css"]]
        self.assertEqual(bad, [], {k: out[k].get("error") for k in bad[:3]})
        self.assertGreaterEqual(len(cfgs), 20 if RESEARCH.is_dir() else 8)  # a release has no research templates

    def test_extended_registry_parity(self):
        P.activate(extended(FOCUS, GUTTER, registryVersion=2))
        cfgs = {"ext": {"template": "t", "global": {"focus_ring": "thick", "content_gutter": 8},
                        "pages": {"orders": {"focus_ring": "thin", "content_gutter": 32}}, "components": {"table": {"focus_ring": "regular"}}}}
        out = self.js(cfgs)
        self.assertEqual(out["ext"].get("css"), theme.compile(cfgs["ext"])["css"], out["ext"].get("error"))


class SessionDecisions(unittest.TestCase):
    """User decisions of 2026-12-07 recorded in the committed demo session (D-050)."""

    def test_c002_rejected_kept_and_excluded_from_learning(self):
        st = S.load(SESSIONS[0])
        self.assertIsNone(st["pending"])
        r = next(x for x in st["rejected"] if x["changeId"] == "C-002")
        self.assertTrue(r["excludeFromLearning"])
        self.assertEqual(r["ops"][0]["param"], "table")                  # the proposal itself is preserved
        self.assertNotIn("C-002", [c.get("changeId") for c in S.learnable_changes(st)])
        self.assertEqual(S.learnable_changes(st), [])                     # nothing in this session is user-confirmed

    def test_v1_retained_but_not_user_confirmed(self):
        st = S.load(SESSIONS[0])
        c = S.confirmation(st, "v1")
        self.assertEqual((c["userConfirmed"], c["latest"]["decision"]), (False, "retain-as-working-baseline"))
        self.assertEqual(S.verify(st), [])

    def test_reject_and_annotate_never_edit_history(self):
        st = S.new({"org": "o", "user": "u", "project": "p"}, {}, [{"candidateId": "c", "params": {}}])
        S.select(st, "c")
        v = S.accept(st, "test", user_confirmed=False)
        before = json.dumps(st["versions"], sort_keys=True)
        S.propose(st, [{"scope": "global", "param": "radius", "value": "large"}])
        S.reject(st, "test", "no", exclude_from_learning=True)
        S.annotate(st, v["versionId"], "test", "confirmed-by-user", user_confirmed=True)
        self.assertEqual(json.dumps(st["versions"], sort_keys=True), before)
        self.assertTrue(S.confirmation(st, v["versionId"])["userConfirmed"])
        self.assertEqual(st["rejected"][0]["ops"][0]["value"], "large")


if __name__ == "__main__":
    unittest.main()
