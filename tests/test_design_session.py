"""Phase 03 tests: parameter registry, theme compiler (scopes, dark theme, contrast), template recommendation,
design session (pending/approved, locks, undo/redo, rollback, export), preference levels, NL parser, CLI."""
import json
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from maplestruct import intent, package, preferences, previews, session, templates, theme, tokens  # noqa: E402
from maplestruct import params as P  # noqa: E402

DEMO = ROOT / "examples" / "admin-demo"
TPL = ROOT / "templates"


def _j(p):
    return json.loads(pathlib.Path(p).read_text(encoding="utf-8-sig"))


BRIEF = _j(DEMO / "design" / "brief.json")
EVENTS = _j(DEMO / "design" / "preferences.json")["events"]
CARDS = _j(DEMO / "design" / "references.json")["references"]
ORG = BRIEF["project"]["orgId"]
# The Phase 03 mechanics tests run against the original six-template library (Phase 08 added more directions, D-079;
# those are covered by tests/test_phase08.py). Recommendation results depend on the library, so it is pinned here.
PHASE03_LIBRARY = ("atelier", "civic", "ledger", "meridian", "nocturne", "poster")
LIB = [t for t in templates.load(TPL) if t["templateId"] in PHASE03_LIBRARY]
MER = next(t for t in LIB if t["templateId"] == "meridian")
CTX = {"user": "u-test", "org": ORG, "project": "meridian-ops"}


def cfg(params, pages=None, components=None, name="t"):
    return {"template": name, "global": dict(params), "pages": pages or {}, "components": components or {}}


def root_block(css):
    return re.search(r":root \{(.*?)\n\}", css, re.S).group(1)


def scope_block(css, sel):
    m = re.search(re.escape(sel) + r" \{(.*?)\n\}", css, re.S)
    return m.group(1) if m else None


def fresh_session(brand_events=None):
    rec = templates.recommend(LIB, BRIEF, {}, {e["key"]: e["value"] for e in brand_events or []})
    return session.new(dict(CTX), {}, rec["candidates"], rec["notRecommended"], brand_events)


def approved(st, cid="meridian"):
    session.select(st, cid)
    return session.accept(st, by="tester")


class Registry(unittest.TestCase):
    def test_required_parameters_present(self):
        for k in ("theme", "accent", "font", "font_size", "spacing", "radius", "shadow", "density", "nav", "card", "table",
                  "chart", "icon", "motion"):
            self.assertIn(k, P.REGISTRY)

    def test_scope_rules(self):
        self.assertIsNone(P.check_scope("page:orders"))
        self.assertTrue(P.check_scope("page:nope"))
        self.assertTrue(P.check_scope("component:nope"))
        self.assertTrue(P.check_op({"scope": "page:orders", "param": "theme", "value": "dark"}))  # global-only
        self.assertEqual(P.check_op({"scope": "page:orders", "param": "density", "value": "spacious"}), [])
        self.assertTrue(P.check_op({"scope": "global", "param": "density", "value": None}))  # cannot clear global
        self.assertTrue(P.check_op({"scope": "global", "param": "radius", "value": "huge"}))
        self.assertTrue(P.check_op({"scope": "global", "param": "accent", "value": "blue"}))

    def test_normalize_and_legacy(self):
        n = P.normalize({"accent_hex": "#ABCDEF", "table_zebra": True})
        self.assertEqual(n["accent"], "#abcdef")
        self.assertEqual(n["table"], "zebra")
        self.assertEqual(set(n), set(P.REGISTRY))
        with self.assertRaises(ValueError):
            P.normalize({"spacing": "enormous"})


class Theme(unittest.TestCase):
    def test_baseline_equivalent_to_phase02(self):
        prefs = preferences.effective(EVENTS, ORG)["values"]
        old = tokens.build(BRIEF, prefs)
        meridian = next(t for t in LIB if t["templateId"] == "meridian")
        new = theme.build(meridian["params"])
        self.assertEqual(old["color"], new["color"])
        old_vars = re.findall(r"(--ade-[\w-]+): ([^;]+);", tokens.to_css(old).split("@media")[0])
        new_vars = dict(re.findall(r"(--ade-[\w-]+): ([^;]+);", root_block(theme.compile(cfg(meridian["params"]))["css"])))
        self.assertTrue(old_vars)
        for k, v in old_vars:
            self.assertEqual(new_vars.get(k), v, k)

    def test_deterministic(self):
        c = cfg(MER["params"], pages={"orders": {"density": "spacious"}})
        self.assertEqual(theme.compile(c)["css"], theme.compile(json.loads(json.dumps(c)))["css"])

    def test_all_templates_and_dark_theme_pass_contrast(self):
        for t in LIB:
            comp = theme.compile(cfg(t["params"], name=t["templateId"]))
            self.assertEqual([r for r in comp["contrast"] if not r["pass"]], [], t["templateId"])
        for accent in ("#3b5bdb", "#22b8cf", "#fab005", "#e64980", "#40c057", "#7048e8"):
            for th in ("light", "dark"):
                comp = theme.compile(cfg({"theme": th, "accent": accent}))
                self.assertEqual([r for r in comp["contrast"] if not r["pass"]], [], f"{th} {accent}")

    def test_dark_theme_is_dark(self):
        from maplestruct import color
        m = theme.build({"theme": "dark"})
        self.assertLess(color.luminance(m["color"]["bg"]), color.luminance(m["color"]["surface"]))  # surfaces rise lighter
        self.assertGreater(color.contrast(m["color"]["fg"], m["color"]["bg"]), 10)

    def test_page_scope_is_isolated(self):
        base = MER["params"]
        css = theme.compile(cfg(base, pages={"orders": {"density": "spacious", "table": "zebra"}}))["css"]
        self.assertIn("--ade-size-row: 32px;", root_block(css))  # meridian compact, unchanged globally
        orders = scope_block(css, '[data-page="orders"]')
        self.assertIn("--ade-size-row: 48px;", orders)
        self.assertIn("--ade-table-stripe: var(--ade-color-surface-subtle);", orders)
        self.assertNotIn("--ade-color-accent", orders)  # only the variables the overridden params control
        self.assertIsNone(scope_block(css, '[data-page="dashboard"]'))

    def test_component_scope(self):
        css = theme.compile(cfg(MER["params"], components={"chart": {"chart": "bold"}}))["css"]
        block = scope_block(css, '[data-component="chart"]')
        self.assertIn("--ade-chart-line-width: 3px;", block)
        self.assertNotIn("--ade-size-row", block)
        self.assertIn("--ade-chart-line-width: 2px;", root_block(css))

    def test_scoped_accent_contrast_checked(self):
        comp = theme.compile(cfg(MER["params"], pages={"analytics": {"accent": "#fab005"}}))
        self.assertTrue(any(r["scope"] == "page:analytics" for r in comp["contrast"]))
        self.assertEqual([r for r in comp["contrast"] if not r["pass"]], [])

    def test_global_only_param_rejected_in_scope(self):
        with self.assertRaises(ValueError):
            theme.compile(cfg(MER["params"], pages={"orders": {"theme": "dark"}}))


class Templates(unittest.TestCase):
    def test_library_valid(self):
        self.assertEqual(templates.validate(LIB, {c["refId"] for c in CARDS}), [])
        for t in LIB:
            for k in ("summary", "suitableFor", "layout", "components", "references", "strengths", "limitations", "license"):
                self.assertTrue(t[k], f"{t['templateId']}.{k}")

    def test_recommend_three_to_six_distinct(self):
        rec = templates.recommend(LIB, BRIEF, {}, {})
        self.assertTrue(3 <= rec["returned"] <= 6)
        ps = [c["params"] for c in rec["candidates"]]
        for i in range(len(ps)):
            for j in range(i + 1, len(ps)):
                self.assertGreaterEqual(P.distance(ps[i], ps[j]), templates.MIN_DISTANCE)
        self.assertEqual(rec["returned"] + len(rec["notRecommended"]), len(LIB))
        for n in (1, 3, 5, 9):
            self.assertEqual(templates.recommend(LIB, BRIEF, count=n)["requested"], max(3, min(6, n)))

    def test_count_and_library_not_hardcoded(self):
        extra = dict(MER, templateId="extra-test", name="Extra",
                     params={**MER["params"], "theme": "dark", "nav": "topbar", "radius": "large", "font": "serif",
                             "card": "floating", "table": "zebra", "spacing": "airy", "density": "spacious"})
        rec = templates.recommend(LIB + [extra], BRIEF, count=6)
        self.assertIn("extra-test", [c["candidateId"] for c in rec["candidates"]])
        self.assertEqual(rec["returned"], 6)

    def test_too_similar_template_is_skipped(self):
        clone = dict(MER, templateId="near-copy", params={**MER["params"], "accent": "#1c7ed6"})
        rec = templates.recommend(LIB + [clone], BRIEF, count=6)
        reasons = {s["templateId"]: s["reason"] for s in rec["notRecommended"]}
        ids = [c["candidateId"] for c in rec["candidates"]]
        self.assertFalse("near-copy" in ids and MER["templateId"] in ids)
        self.assertTrue(any("too similar" in r for r in reasons.values()))

    def test_preferences_influence_ranking(self):
        # atelier and nocturne tie on brief relevance; stored editorial preferences must move atelier ahead.
        editorial = templates.recommend(LIB, BRIEF, {"layout": "editorial", "font": "humanist", "backdrop": "tint"})
        neutral = templates.recommend(LIB, BRIEF, {})
        order = lambda r: [c["candidateId"] for c in r["candidates"]]  # noqa: E731
        self.assertGreater(order(neutral).index("atelier"), order(neutral).index("nocturne"))
        self.assertLess(order(editorial).index("atelier"), order(editorial).index("nocturne"))

    def test_brand_applied_to_every_candidate(self):
        rec = templates.recommend(LIB, BRIEF, {}, {"accent_hex": "#2b8a3e"})
        self.assertTrue(all(c["params"]["accent"] == "#2b8a3e" for c in rec["candidates"]))
        self.assertTrue(all("accent_hex" in c["brandAdjusted"] for c in rec["candidates"]))

    def test_generate_distinct_and_accessible(self):
        g = templates.generate(LIB, seed=0)
        self.assertGreaterEqual(g["minDistance"], templates.MIN_DISTANCE)
        self.assertEqual([r for r in theme.compile(cfg(g["params"]))["contrast"] if not r["pass"]], [])
        self.assertNotEqual(templates.generate(LIB, seed=3)["params"], g["params"])

    def test_mix(self):
        a, b = MER["params"], next(t for t in LIB if t["templateId"] == "atelier")["params"]
        m = templates.mix(a, [(b, ["font", "heading_font", "radius"])])
        self.assertEqual(m["font"], P.normalize(b)["font"])
        self.assertEqual(m["radius"], P.normalize(b)["radius"])
        self.assertEqual(m["nav"], P.normalize(a)["nav"])
        with self.assertRaises(ValueError):
            templates.mix(a, [(b, ["nonsense"])])


class Session(unittest.TestCase):
    def test_states_candidate_pending_approved(self):
        st = fresh_session()
        self.assertIsNone(st["head"])
        with self.assertRaises(session.SessionError):
            session.propose(st, [{"scope": "global", "param": "radius", "value": "large"}])  # nothing approved yet
        session.select(st, "ledger")
        self.assertEqual(st["pending"]["kind"], "select")
        self.assertIsNone(st["head"])  # pending is not approved
        with self.assertRaises(session.SessionError):
            session.select(st, "atelier")  # one pending change at a time
        v = session.accept(st, by="tester")
        self.assertEqual((v["versionId"], st["head"], st["pending"]), ("v1", "v1", None))
        self.assertEqual(session.head_config(st)["global"]["layout"], "panels")

    def test_select_with_mix(self):
        st = fresh_session()
        session.select(st, "meridian", takes=[("atelier", ["font", "heading_font"])])
        session.accept(st, by="tester")
        g = session.head_config(st)["global"]
        self.assertEqual((g["font"], g["heading_font"], g["nav"]), ("humanist", "serif", "sidebar"))
        self.assertIn("atelier", session.head_config(st)["template"])

    def test_page_change_does_not_touch_other_pages(self):
        st = fresh_session(); approved(st)
        before = session.resolved(session.head_config(st))["global"]
        session.propose(st, [{"scope": "page:orders", "param": "table", "value": "zebra"},
                             {"scope": "page:orders", "param": "density", "value": "spacious"}])
        self.assertTrue(all(d["scope"] == "page:orders" for d in st["pending"]["diff"]))
        session.accept(st, by="tester")
        c = session.head_config(st)
        for page in P.PAGES:
            r = theme.resolve(c, f"page:{page}")
            if page == "orders":
                self.assertEqual((r["table"], r["density"]), ("zebra", "spacious"))
            else:
                self.assertEqual(r, before, page)
        self.assertEqual(theme.resolve(c), before)

    def test_component_change_and_clearing_override(self):
        st = fresh_session(); approved(st)
        session.propose(st, [{"scope": "component:chart", "param": "chart", "value": "bold"}]); session.accept(st, by="t")
        self.assertEqual(session.head_config(st)["components"], {"chart": {"chart": "bold"}})
        session.propose(st, [{"scope": "component:chart", "param": "chart", "value": None}]); session.accept(st, by="t")
        self.assertEqual(session.head_config(st)["components"], {})

    def test_select_keeps_scoped_overrides(self):
        st = fresh_session(); approved(st)
        session.propose(st, [{"scope": "page:orders", "param": "density", "value": "spacious"}]); session.accept(st, by="t")
        session.select(st, "atelier"); session.accept(st, by="t")
        self.assertEqual(session.head_config(st)["pages"], {"orders": {"density": "spacious"}})

    def test_lock_conflict_reported_and_nothing_changes(self):
        st = fresh_session(); approved(st)
        lk = session.lock(st, "global", "accent", "brand blue agreed with the user", by="user")
        head = st["head"]
        with self.assertRaises(session.LockConflict) as cm:
            session.propose(st, [{"scope": "global", "param": "accent", "value": "#c2255c"}])
        self.assertEqual(cm.exception.conflicts[0]["lockId"], lk["lockId"])
        self.assertIsNone(st["pending"]); self.assertEqual(st["head"], head)
        self.assertEqual(st["log"][-1]["action"], "refused")
        # a page-level override of a globally locked value is also a conflict
        with self.assertRaises(session.LockConflict):
            session.propose(st, [{"scope": "page:analytics", "param": "accent", "value": "#c2255c"}])
        with self.assertRaises(session.LockConflict):
            session.select(st, "ledger")  # template switch would change the locked accent
        # changes that leave the lock intact are fine
        session.propose(st, [{"scope": "global", "param": "radius", "value": "medium"}])
        self.assertIsNotNone(st["pending"])

    def test_page_lock_only_protects_that_page(self):
        st = fresh_session(); approved(st)
        session.lock(st, "page:orders", "density", "orders table must stay compact", by="user")
        with self.assertRaises(session.LockConflict):
            session.propose(st, [{"scope": "page:orders", "param": "density", "value": "spacious"}])
        with self.assertRaises(session.LockConflict):
            session.propose(st, [{"scope": "global", "param": "density", "value": "spacious"}])  # would reach orders via inheritance
        session.propose(st, [{"scope": "page:dashboard", "param": "density", "value": "spacious"}])
        self.assertIsNotNone(st["pending"])

    def test_unlock_requires_confirmation(self):
        st = fresh_session(); approved(st)
        lk = session.lock(st, "global", "radius", "user likes small radius", by="user")
        with self.assertRaises(session.SessionError):
            session.unlock(st, lk["lockId"], by="agent")
        self.assertEqual(len(st["locks"]), 1)
        session.unlock(st, lk["lockId"], by="user", confirm=True)
        self.assertEqual(st["locks"], [])
        session.propose(st, [{"scope": "global", "param": "radius", "value": "large"}])

    def test_brand_lock_from_org_preference(self):
        ev = [{"eventId": "P-900", "action": "set", "scope": {"org": ORG}, "key": "accent", "value": "#2b8a3e", "lock": True,
               "reason": "brand colour"}]
        self.assertEqual(preferences.validate(ev), [])
        st = fresh_session(preferences.brand_events(ev, ORG))
        self.assertEqual(st["brandLocks"][0]["value"], "#2b8a3e")
        approved(st)
        self.assertEqual(session.head_config(st)["global"]["accent"], "#2b8a3e")
        with self.assertRaises(session.LockConflict):
            session.propose(st, [{"scope": "global", "param": "accent", "value": "#3b5bdb"}])
        with self.assertRaises(session.SessionError):
            session.unlock(st, "BRAND-accent", by="user", confirm=True)  # only the org can revoke it

    def test_reject(self):
        st = fresh_session(); approved(st)
        session.propose(st, [{"scope": "global", "param": "spacing", "value": "airy"}])
        session.reject(st, by="user", reason="too loose")
        self.assertIsNone(st["pending"]); self.assertEqual(st["head"], "v1"); self.assertEqual(len(st["versions"]), 1)

    def test_undo_redo(self):
        st = fresh_session(); approved(st)
        session.propose(st, [{"scope": "global", "param": "radius", "value": "large"}]); session.accept(st, by="t")
        self.assertEqual(session.undo(st, by="user"), "v1")
        self.assertEqual(session.head_config(st)["global"]["radius"], P.normalize(session.version(st, "v1")["config"]["global"])["radius"])
        self.assertEqual(session.redo(st, by="user"), "v2")
        session.undo(st, by="user")
        session.propose(st, [{"scope": "global", "param": "shadow", "value": "none"}]); session.accept(st, by="t")
        self.assertEqual(st["redo"], [])  # a new approval clears redo
        with self.assertRaises(session.SessionError):
            session.redo(st, by="user")

    def test_undo_respects_locks(self):
        st = fresh_session(); approved(st)
        session.propose(st, [{"scope": "global", "param": "radius", "value": "large"}]); session.accept(st, by="t")
        session.lock(st, "global", "radius", "keep large", by="user")
        with self.assertRaises(session.LockConflict):
            session.undo(st, by="user")
        self.assertEqual(st["head"], "v2")

    def test_rollback_creates_new_version(self):
        st = fresh_session(); approved(st)
        for v in ("medium", "large"):
            session.propose(st, [{"scope": "global", "param": "radius", "value": v}]); session.accept(st, by="t")
        session.rollback(st, "v1")
        self.assertEqual(st["pending"]["kind"], "rollback"); self.assertEqual(st["head"], "v3")
        v = session.accept(st, by="user")
        self.assertEqual(v["versionId"], "v4")
        self.assertEqual(v["config"], session.version(st, "v1")["config"])
        self.assertEqual([x["versionId"] for x in st["versions"]], ["v1", "v2", "v3", "v4"])  # history kept

    def test_diff_and_integrity(self):
        st = fresh_session(); approved(st)
        p = session.propose(st, [{"scope": "global", "param": "font_size", "value": {"step": 1}}])
        self.assertEqual(p["diff"], [{"scope": "global", "param": "font_size", "from": 14, "to": 15}])
        session.accept(st, by="t")
        self.assertEqual(session.verify(st), [])
        st["versions"][0]["config"]["global"]["radius"] = "large"  # tamper with an approved version
        self.assertTrue(session.verify(st))

    def test_inaccessible_change_refused(self):
        st = fresh_session(); approved(st)
        # dark theme + light-only accent still has to produce an accessible palette; an invalid hex is refused outright
        with self.assertRaises(session.SessionError):
            session.propose(st, [{"scope": "global", "param": "accent", "value": "#zzzzzz"}])
        self.assertIsNone(st["pending"])

    def test_export_only_approved(self):
        st = fresh_session(); approved(st)
        session.propose(st, [{"scope": "global", "param": "theme", "value": "dark"}])  # pending, not accepted
        with tempfile.TemporaryDirectory() as d:
            package.export_session(st, BRIEF, EVENTS, CARDS, pathlib.Path(d))
            css = (pathlib.Path(d) / "tokens.css").read_text(encoding="utf-8")
            self.assertEqual(css, theme.compile(session.head_config(st))["css"])
            self.assertIn("--ade-color-scheme: light;", css)
            conf = _j(pathlib.Path(d) / "design-config.json")
            self.assertEqual(conf["versionId"], "v1")
        with tempfile.TemporaryDirectory() as d, self.assertRaises(ValueError):
            package.export_session(fresh_session(), BRIEF, EVENTS, CARDS, pathlib.Path(d))  # nothing approved

    def test_previews_render_all_states(self):
        st = fresh_session(); approved(st)
        session.propose(st, [{"scope": "page:orders", "param": "table", "value": "zebra"}])
        with tempfile.TemporaryDirectory() as d:
            files = previews.render(st, pathlib.Path(d))
            self.assertIn("pending.css", files); self.assertIn("version-v1.css", files)
            self.assertEqual(sum(f.startswith("candidate-") for f in files), len(st["candidates"]))


class PreferenceLevels(unittest.TestCase):
    EV = [
        {"eventId": "U-1", "action": "set", "scope": {"user": "alice"}, "key": "theme", "value": "dark"},
        {"eventId": "U-2", "action": "set", "scope": {"user": "bob"}, "key": "radius", "value": "large"},
        {"eventId": "O-1", "action": "set", "scope": {"org": "org-a"}, "key": "density", "value": "compact"},
        {"eventId": "O-2", "action": "set", "scope": {"org": "org-b"}, "key": "density", "value": "spacious"},
        {"eventId": "R-1", "action": "set", "scope": {"org": "org-a", "project": "p1"}, "key": "spacing", "value": "airy"},
        {"eventId": "G-1", "action": "set", "scope": {"org": "org-a", "project": "p1", "page": "orders"}, "key": "density",
         "value": "spacious"},
        {"eventId": "C-1", "action": "set", "scope": {"org": "org-a", "project": "p1", "component": "chart"}, "key": "chart",
         "value": "bold"},
    ]

    def test_levels_override_in_order(self):
        self.assertEqual(preferences.validate(self.EV), [])
        v = preferences.effective(self.EV, "org-a", user="alice", project="p1")["values"]
        self.assertEqual(v, {"theme": "dark", "density": "compact", "spacing": "airy"})
        self.assertEqual(preferences.effective(self.EV, "org-a", "orders", user="alice", project="p1")["values"]["density"], "spacious")
        self.assertEqual(preferences.effective(self.EV, "org-a", user="alice", project="p1", component="chart")["values"]["chart"], "bold")

    def test_no_cross_user_or_org_leak(self):
        v = preferences.effective(self.EV, "org-b", user="bob", project="p1")["values"]
        self.assertEqual(v, {"radius": "large", "density": "spacious"})  # no alice theme, no org-a project prefs
        self.assertNotIn("theme", preferences.effective(self.EV, "org-a", project="p1")["values"])  # no user given → none
        self.assertEqual(preferences.effective(self.EV, "org-a", user="alice", project="p2")["values"], {"theme": "dark", "density": "compact"})

    def test_scope_validation(self):
        bad = [{"eventId": "X", "action": "set", "scope": {"user": "alice", "org": "org-a"}, "key": "theme", "value": "dark"}]
        self.assertTrue(preferences.validate(bad))
        lock_user = [{"eventId": "X", "action": "set", "scope": {"user": "alice"}, "key": "theme", "value": "dark", "lock": True}]
        self.assertTrue(preferences.validate(lock_user))

    def test_events_for_levels(self):
        ops = [{"scope": "page:orders", "param": "table", "value": "zebra"}, {"scope": "global", "param": "radius", "value": "large"}]
        u = preferences.events_for(ops, "user", CTX, 1, "s", "r")
        self.assertTrue(all(e["scope"] == {"user": "u-test"} for e in u))
        p = preferences.events_for(ops, "project", CTX, 1, "s", "r")
        self.assertEqual(p[0]["scope"], {"org": ORG, "project": "meridian-ops", "page": "orders"})
        self.assertEqual(preferences.validate(EVENTS + preferences.events_for(ops, "org", CTX, 900, "s", "r")), [])


class NaturalLanguage(unittest.TestCase):
    def test_chinese_page_scoped(self):
        r = intent.parse("订单页表格改成斑马纹，行高宽松一点")
        self.assertEqual(r["unmatched"], [])
        self.assertEqual({(o["scope"], o["param"]) for o in r["ops"]}, {("page:orders", "table"), ("page:orders", "density")})

    def test_english_global(self):
        r = intent.parse("switch to dark mode and use larger rounded corners")
        ops = {o["param"]: o["value"] for o in r["ops"]}
        self.assertEqual(ops.get("theme"), "dark")
        self.assertTrue(all(o["scope"] == "global" for o in r["ops"]))

    def test_vague_request_not_guessed(self):
        r = intent.parse("make it feel more premium")
        self.assertEqual(r["ops"], [])
        self.assertTrue(r["unmatched"])

    def test_relative_step_resolved(self):
        r = intent.parse("bigger font")
        ops = intent.resolve_steps(r["ops"], {"global": P.normalize({"font_size": 14})})
        self.assertEqual(ops[0]["value"], 15)
        top = intent.resolve_steps([{"scope": "global", "param": "font_size", "value": {"step": 1}}],
                                   {"global": P.normalize({"font_size": 16})})
        self.assertEqual(top[0]["value"], 16)  # clamps at the end of the scale


class Cli(unittest.TestCase):
    """End-to-end on a temporary copy of the demo (the committed session is never mutated by tests)."""

    def run_cli(self, *args, ok=(0,)):
        r = subprocess.run([sys.executable, str(ROOT / "scripts" / "maplestruct.py"), "design", *args], capture_output=True, text=True,
                           encoding="utf-8", cwd=self.tmp)
        self.assertIn(r.returncode, ok, r.stdout + r.stderr)
        return json.loads(r.stdout)

    def setUp(self):
        self._d = tempfile.TemporaryDirectory()
        self.tmp = pathlib.Path(self._d.name)
        shutil.copytree(DEMO / "design", self.tmp / "design")
        shutil.copytree(TPL, self.tmp / "templates",
                        ignore=lambda d, names: [n for n in names if n.endswith(".json") and n[:-5] not in PHASE03_LIBRARY])

    def tearDown(self):
        self._d.cleanup()

    def test_full_lifecycle(self):
        s = "sess"
        init = self.run_cli("session", "init", s, "--design", "design", "--templates", "templates", "--design-system", "ds",
                            "--user", "u-test", "--project", "meridian-ops")
        self.assertTrue(3 <= len(init["candidates"]) <= 6)
        self.run_cli("session", "select", s, "ledger", "--take", "atelier:font,heading_font")
        acc = self.run_cli("session", "accept", s, "--by", "tester")
        self.assertEqual(acc["head"], "v1")
        self.assertTrue((self.tmp / "ds" / "tokens.css").exists())
        self.run_cli("session", "propose", s, "--nl", "订单页表格改成斑马纹")
        self.assertTrue((self.tmp / s / "preview" / "pending.css").exists())
        self.run_cli("session", "accept", s, "--by", "tester", "--remember", "project")
        prefs = _j(self.tmp / "design" / "preferences.json")["events"]
        self.assertEqual(prefs[-1]["scope"], {"org": ORG, "project": "meridian-ops", "page": "orders"})
        self.run_cli("session", "lock", s, "global", "accent", "--reason", "agreed", "--by", "user")
        bad = self.run_cli("session", "propose", s, "--set", "accent=#c2255c", ok=(4,))
        self.assertTrue(bad["conflicts"])
        self.assertTrue("error" in self.run_cli("session", "unlock", s, "L-001", "--by", "agent", ok=(2,)))
        vague = self.run_cli("session", "propose", s, "--nl", "make it pop", ok=(3,))
        self.assertTrue(vague["unmatched"])
        self.run_cli("session", "propose", s, "--set", "global.radius=large", "--set", "page:analytics.chart=bold")
        self.run_cli("session", "accept", s, "--by", "tester")
        self.assertEqual(self.run_cli("session", "undo", s, "--by", "user")["head"], "v2")
        self.assertEqual(self.run_cli("session", "redo", s, "--by", "user")["head"], "v3")
        self.run_cli("session", "rollback", s, "v1")
        self.run_cli("session", "accept", s, "--by", "user")
        st = self.run_cli("session", "status", s)
        self.assertEqual(st["head"], "v4"); self.assertEqual(st["integrity"], "ok")
        self.assertEqual(_j(self.tmp / "ds" / "design-config.json")["versionId"], "v4")
        ops_file = self.tmp / "ops.json"
        ops_file.write_text(json.dumps({"ops": [{"scope": "component:table", "param": "table", "value": "minimal"}]}), encoding="utf-8")
        self.run_cli("session", "propose", s, "--ops", str(ops_file))
        self.run_cli("session", "reject", s, "--by", "user")
        self.assertEqual(self.run_cli("session", "status", s)["pending"], None)


class StructuralStyles(unittest.TestCase):
    """Phase 03.1 — user feedback 2026-12-06: candidates looked like one style in different colours."""

    def test_library_templates_differ_in_structure_not_just_colour(self):
        for i, a in enumerate(LIB):
            for b in LIB[i + 1:]:
                diffs = P.structural_differences(a["params"], b["params"])
                self.assertGreaterEqual(len(diffs), 3, f"{a['templateId']} vs {b['templateId']}: only {diffs}")
        layouts = {P.normalize(t["params"])["layout"] for t in LIB}
        self.assertGreaterEqual(len(layouts), 4, layouts)

    def test_recommended_candidates_cover_distinct_compositions(self):
        rec = templates.recommend(LIB, BRIEF, {})
        comps = {(c["params"]["layout"], c["params"]["card"], c["params"]["theme"]) for c in rec["candidates"]}
        self.assertEqual(len(comps), len(rec["candidates"]))
        self.assertGreaterEqual(len({c["params"]["layout"] for c in rec["candidates"]}), 3)

    def test_weighted_distance_ignores_colour_only_changes(self):
        base = MER["params"]
        self.assertLess(P.distance(base, {**base, "accent": "#c2255c", "neutral": "zinc"}), 0.05)
        self.assertGreater(P.distance(base, {**base, "layout": "editorial", "card": "flat"}), 0.2)
        self.assertEqual(set(P.VISUAL_WEIGHT), set(P.REGISTRY))

    def test_structural_params_compile_to_tokens(self):
        css = root_block(theme.compile(cfg({"layout": "bento", "card": "brutal", "heading": "display", "button": "block",
                                             "badge": "tag", "nav_style": "accent", "backdrop": "dots"}))["css"])
        for line in ("--ade-layout: bento;", "--ade-card-border-width: 2px;", "--ade-btn-transform: uppercase;",
                     "--ade-badge-transform: uppercase;", "--ade-h1-weight: 400;"):
            self.assertIn(line, css)
        self.assertIn("--ade-backdrop-image: radial-gradient", css)

    def test_scoped_override_redeclares_referencing_variables(self):
        # --ade-btn-primary-bg is var(--ade-color-accent); without re-declaration a page accent would not reach buttons.
        css = theme.compile(cfg(MER["params"], pages={"orders": {"accent": "#c2255c"}}))["css"]
        block = scope_block(css, '[data-page="orders"]')
        self.assertIn("--ade-btn-primary-bg: var(--ade-color-accent);", block)
        self.assertIn("--ade-color-accent:", block)
        self.assertNotIn("--ade-layout:", block)

    def test_navigation_colours_contrast_checked(self):
        for style in P.REGISTRY["nav_style"][0]:
            for th in ("light", "dark"):
                rows = [r for r in theme.build({"nav_style": style, "theme": th})["contrast"] if r["fg"].startswith("nav-")]
                self.assertEqual(len(rows), 3)
                self.assertTrue(all(r["pass"] for r in rows), (style, th, rows))

    def test_structural_globals_cannot_be_scoped(self):
        for prm in ("layout", "nav_style", "backdrop"):
            self.assertTrue(P.check_op({"scope": "page:orders", "param": prm, "value": P.REGISTRY[prm][1]}))
        self.assertEqual(P.check_op({"scope": "page:orders", "param": "button", "value": "pill"}), [])

    def test_site_css_implements_every_layout_value(self):
        css = (DEMO / "site" / "app.css").read_text(encoding="utf-8")
        for v in P.REGISTRY["layout"][0]:
            if v != "cards":  # default composition needs no override
                self.assertIn(f'[data-layout="{v}"]', css, v)
        js = (DEMO / "site" / "app.js").read_text(encoding="utf-8")
        self.assertIn("|".join(P.REGISTRY["layout"][0]), js)

    def test_nl_structural_requests(self):
        r = intent.parse("改成杂志风，按钮用胶囊")
        self.assertEqual({(o["param"], o["value"]) for o in r["ops"]}, {("layout", "editorial"), ("button", "pill")})
        r = intent.parse("dark sidebar")
        self.assertIn(("nav_style", "contrast"), {(o["param"], o.get("value")) for o in r["ops"]})
        self.assertNotIn("theme", {o["param"] for o in r["ops"]})
        r = intent.parse("订单页改成单栏")
        self.assertEqual(r["ops"][0]["scope"], "global")  # layout is global-only: reported, not silently scoped
        self.assertTrue(r["notes"])


class CliRecommend(Cli):
    def test_recommend_refreshes_candidates_and_keeps_history(self):
        s = "sess"
        self.run_cli("session", "init", s, "--design", "design", "--templates", "templates", "--design-system", "ds",
                     "--user", "u-test", "--project", "meridian-ops", "--count", "3")
        self.run_cli("session", "select", s, "meridian")
        self.run_cli("session", "accept", s, "--by", "tester")
        self.run_cli("session", "propose", s, "--set", "global.radius=large")
        out = self.run_cli("session", "recommend", s, "--count", "6")
        self.assertEqual(len(out["candidates"]), 6)
        st = self.run_cli("session", "status", s)
        self.assertEqual((st["head"], st["integrity"]), ("v1", "ok"))
        self.assertIsNotNone(st["pending"])
        self.assertEqual(len(st["candidates"]), 6)

    test_full_lifecycle = None  # inherited lifecycle runs once, in Cli


class CommittedDemo(unittest.TestCase):
    def test_session_state_is_honest(self):
        st = session.load(DEMO / "design-session")
        self.assertEqual(session.verify(st), [])
        v1 = session.version(st, "v1")
        self.assertFalse(v1["userConfirmed"])  # imported baseline, not a user decision
        self.assertTrue(v1["approvedBy"].startswith("import:"))
        self.assertTrue(all(not v["userConfirmed"] for v in st["versions"]))  # no fabricated user approvals
        self.assertGreaterEqual(len(st["candidates"]), 3)

    def test_previews_and_studio_state_current(self):
        st = session.load(DEMO / "design-session")
        for c in st["candidates"]:
            self.assertEqual((DEMO / "design-session" / "preview" / f"candidate-{c['candidateId']}.css").read_text(encoding="utf-8"),
                             theme.compile(previews.candidate_config(c))["css"], c["candidateId"])
        lib = templates.load(ROOT / "templates")   # Phase 08: the Studio also offers the other library directions for mixing
        self.assertEqual((DEMO / "studio" / "state.js").read_text(encoding="utf-8"),
                         previews.studio_state(st, library=lib, session_hint=previews.session_label(DEMO / "design-session")))

    @unittest.skipUnless((DEMO / "screenshots").is_dir(), "evidence screenshots are kept in the development folder, not in the release")
    def test_candidate_screenshots_exist(self):
        st = session.load(DEMO / "design-session")
        for c in st["candidates"]:
            for name in (f"{c['candidateId']}-dashboard-1440x900.png", f"{c['candidateId']}-dashboard-390x844.png"):
                self.assertTrue((DEMO / "screenshots" / "candidates" / name).exists(), name)


if __name__ == "__main__":
    unittest.main()
