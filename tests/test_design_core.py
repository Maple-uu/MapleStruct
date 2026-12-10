"""Phase 02 design-workflow tests: generator, contracts, preferences, URL/asset/research policy, demo-site hygiene."""
import hashlib
import json
import pathlib
import re
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from maplestruct import assets, color, package, preferences, research, tokens, url_policy  # noqa: E402

DEMO = ROOT / "examples" / "admin-demo"
SITE = DEMO / "site"


def _j(p):
    return json.loads(pathlib.Path(p).read_text(encoding="utf-8-sig"))


BRIEF = _j(DEMO / "design" / "brief.json")
EVENTS = _j(DEMO / "design" / "preferences.json")["events"]
CARDS = _j(DEMO / "design" / "references.json")["references"]
ORG = BRIEF["project"]["orgId"]


class Generator(unittest.TestCase):
    def setUp(self):
        self.prefs = preferences.effective(EVENTS, ORG)["values"]
        self.m = tokens.build(BRIEF, self.prefs)

    def test_contrast_hard_constraint(self):
        fails = [r for r in self.m["contrast"] if not r["pass"]]
        self.assertEqual(fails, [])
        self.assertGreaterEqual(len(self.m["contrast"]), 10)

    def test_contrast_formula_known_values(self):
        self.assertAlmostEqual(color.contrast("#000000", "#ffffff"), 21.0, places=2)
        self.assertAlmostEqual(color.contrast("#777777", "#ffffff"), 4.48, places=2)

    def test_deterministic(self):
        again = tokens.build(BRIEF, self.prefs)
        self.assertEqual(tokens.to_css(self.m), tokens.to_css(again))
        self.assertEqual(json.dumps(tokens.to_dtcg(self.m), sort_keys=True), json.dumps(tokens.to_dtcg(again), sort_keys=True))

    def test_preferences_change_tokens(self):
        comfy = tokens.build(BRIEF, {**self.prefs, "density": "comfortable", "motion": "standard"})
        self.assertNotEqual(tokens.to_css(self.m), tokens.to_css(comfy))
        self.assertIn("--ade-duration-base: 0ms", tokens.to_css(self.m).replace("0ms;", "0ms"))

    def test_dtcg_shape(self):
        t = tokens.to_dtcg(self.m)
        found = {"color": 0, "dimension": 0}

        def walk(n):
            if isinstance(n, dict):
                if "$value" in n:
                    ty, v = n.get("$type"), n["$value"]
                    if ty == "color":
                        found["color"] += 1
                        self.assertEqual(v["colorSpace"], "srgb")
                        self.assertEqual(len(v["components"]), 3)
                        self.assertRegex(v["hex"], r"^#[0-9a-f]{6}$")
                    if ty == "dimension":
                        found["dimension"] += 1
                        self.assertIn(v["unit"], ("px", "rem"))
                        self.assertIsInstance(v["value"], (int, float))
                    return
                for k, c in n.items():
                    if not k.startswith("$"):
                        walk(c)
        walk(t)
        self.assertGreater(found["color"], 20)
        self.assertGreater(found["dimension"], 10)

    def test_committed_package_matches_approved_head(self):
        # Phase 03: the official package is exported from the session's approved head, not from the Phase 02 builder.
        from maplestruct import session
        st = session.load(DEMO / "design-session")
        with tempfile.TemporaryDirectory() as d:
            package.export_session(st, BRIEF, EVENTS, CARDS, pathlib.Path(d))
            for name in ("tokens.css", "tokens.json", "contrast.json", "DESIGN.md", "RESEARCH_REPORT.md", "design-config.json"):
                self.assertEqual((pathlib.Path(d) / name).read_text(encoding="utf-8"),
                                 (DEMO / "design-system" / name).read_text(encoding="utf-8"), f"{name} drifted; re-export")

    def test_phase02_builder_still_works(self):
        with tempfile.TemporaryDirectory() as d:
            res = package.build_package(BRIEF, EVENTS, CARDS, pathlib.Path(d))
            self.assertEqual([c for c in res["model"]["contrast"] if not c["pass"]], [])

    def test_manifest_hashes(self):
        man = _j(DEMO / "design-system" / "manifest.json")
        self.assertEqual(man["schema"], "ade.design-package/0.1")
        for f in man["files"]:
            data = (DEMO / "design-system" / f["path"]).read_bytes()
            self.assertEqual(hashlib.sha256(data).hexdigest(), f["sha256"], f["path"])

    def test_build_refuses_bad_research(self):
        bad = [dict(CARDS[0], url="http://169.254.169.254/latest")]
        with tempfile.TemporaryDirectory() as d, self.assertRaises(ValueError):
            package.build_package(BRIEF, EVENTS, bad, pathlib.Path(d))


class Preferences(unittest.TestCase):
    def test_effective_scope_and_revoke(self):
        eff = preferences.effective(EVENTS, ORG)
        v = eff["values"]
        self.assertEqual(v.get("density"), "compact")
        self.assertEqual(v.get("radius"), "small")          # P-007 (other org, medium) must not leak
        self.assertNotIn("table_zebra", v)                   # P-004 revoked by P-005
        self.assertEqual(v.get("summary_layout"), "horizontal")
        self.assertNotIn("P-007", json.dumps(eff["provenance"]))

    def test_other_org_isolated(self):
        v = preferences.effective(EVENTS, "another-synthetic-org")["values"]
        self.assertEqual(v, {"radius": "medium"})

    def test_validate_rejects(self):
        self.assertEqual(preferences.validate(EVENTS), [])
        self.assertTrue(preferences.validate([{"eventId": "X", "action": "set", "key": "density", "value": "compact"}]))  # no scope
        self.assertTrue(preferences.validate([{"eventId": "X", "action": "revoke", "revokes": "NOPE"}]))
        self.assertTrue(preferences.validate([{"eventId": "X", "action": "set", "scope": {"org": "o"}, "key": "density", "value": "huge"}]))


class UrlPolicy(unittest.TestCase):
    def test_allowed(self):
        self.assertEqual(url_policy.check_url("https://design-system.service.gov.uk/patterns/question-pages/"), (True, "ok"))

    def test_blocked(self):
        for u in ["http://example.com/", "file:///C:/Windows/win.ini", "https://localhost/", "https://127.0.0.1/",
                  "https://169.254.169.254/latest/meta-data", "https://[::1]/", "https://10.0.0.5/", "https://[::ffff:127.0.0.1]/",
                  "https://user:pw@example.com/", "https://example.com:8080/", "https://2130706433/", "https://0x7f000001/",
                  "https://metadata.google.internal/", "https://printer.local/", "https://100.64.0.1/", "ftp://example.com/"]:
            ok, why = url_policy.check_url(u)
            self.assertFalse(ok, f"{u} should be blocked")
            self.assertTrue(why)

    def test_reason_for_metadata_ip(self):
        self.assertIn("link", url_policy.check_url("https://169.254.169.254/")[1])

    def test_allow_list(self):
        self.assertFalse(url_policy.check_url("https://evil.example/", allow_domains={"gov.uk"})[0])
        self.assertTrue(url_policy.check_url("https://www.gov.uk/x", allow_domains={"gov.uk"})[0])

    def test_resolved_addresses(self):
        self.assertFalse(url_policy.check_resolved(["93.184.216.34", "10.1.2.3"])[0])  # DNS rebinding style mix
        self.assertTrue(url_policy.check_resolved(["93.184.216.34"])[0])


class Assets(unittest.TestCase):
    def test_demo_manifest_valid(self):
        self.assertEqual(assets.validate(_j(DEMO / "design-system" / "asset-manifest.json"), DEMO), [])

    def _base(self, d, svg='<svg xmlns="http://www.w3.org/2000/svg"><path d="M0 0h1"/></svg>'):
        p = pathlib.Path(d) / "a.svg"
        p.write_text(svg, encoding="utf-8")
        return {"assetId": "A", "kind": "svg", "title": "t", "source": "s", "creator": "c", "license": "MIT",
                "usage": "distribute", "checkedAt": "2026-12-05", "path": "a.svg", "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}

    def test_rules(self):
        with tempfile.TemporaryDirectory() as d:
            base = pathlib.Path(d)
            good = self._base(d)
            self.assertEqual(assets.validate({"assets": [good]}, base), [])
            cases = {
                "licence": dict(good, license="All rights reserved"),
                "sha256": dict(good, sha256="0" * 64),
                "escapes": dict(good, path="../outside.svg"),
                "reference-only": dict(good, usage="reference"),
                "missing title": dict(good, title=""),
            }
            for needle, a in cases.items():
                probs = assets.validate({"assets": [a]}, base)
                self.assertTrue(any(needle in x for x in probs), f"{needle}: {probs}")
            evil = self._base(d, '<svg xmlns="http://www.w3.org/2000/svg" onload="alert(1)"><script>x</script></svg>')
            self.assertTrue(any("unsafe SVG" in x for x in assets.validate({"assets": [evil]}, base)))

    def test_svg_patterns(self):
        for s in ['<a href="javascript:alert(1)">', "<foreignObject>", '<image href="https://x/y.png"/>', "<!ENTITY x SYSTEM 'f'>"]:
            self.assertTrue(assets.svg_problems(s), s)
        self.assertEqual(assets.svg_problems('<svg><use href="#i"/></svg>'), [])


class Research(unittest.TestCase):
    def test_cards_valid_and_reference_only(self):
        self.assertEqual(research.validate(CARDS), [])
        self.assertTrue(all(c["usage"] == "reference" for c in CARDS))

    def test_rank_and_license_clarity(self):
        r = research.rank(CARDS, BRIEF)
        self.assertEqual(len(r), len(CARDS))
        self.assertEqual([x["score"] for x in r], sorted((x["score"] for x in r), reverse=True))
        primer = next(x for x in r if x["refId"] == "REF-PRIMER-TYPE")
        self.assertEqual(primer["features"]["license_clarity"], 0.5)

    def test_applied_rules_traceable(self):
        rules = {d["ruleId"] for c in CARDS for d in c["derivedRules"]}
        for rid in BRIEF.get("appliedRules", []):
            self.assertIn(rid, rules, f"{rid} not traceable to a reference card")
        self.assertTrue(rules)

    def test_rejects_non_reference_usage(self):
        self.assertTrue(research.validate([dict(CARDS[0], usage="distribute")]))


class DemoSite(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Site + Phase 03 tool pages (studio, gallery): all must load nothing external.
        cls.files = {f"{p.parent.name}/{p.name}": p.read_text(encoding="utf-8")
                     for folder in (SITE, DEMO / "studio", DEMO / "gallery") for p in folder.iterdir()
                     if p.suffix in (".html", ".js", ".css")}
        for n in ("app.css", "index.html", "content.js"):
            cls.files[n] = (SITE / n).read_text(encoding="utf-8")
        cls.tokens_css = (DEMO / "design-system" / "tokens.css").read_text(encoding="utf-8")

    def test_css_uses_only_defined_tokens(self):
        defined = set(re.findall(r"(--ade-[\w-]+)\s*:", self.tokens_css))
        used = set(re.findall(r"var\((--ade-[\w-]+)\s*[,)]", self.files["app.css"]))
        self.assertTrue(used)
        self.assertEqual(used - defined, set(), "undefined tokens used")

    def test_no_literal_colours_in_app_css(self):
        css = re.sub(r"/\*.*?\*/", "", self.files["app.css"], flags=re.S)
        self.assertEqual(re.findall(r"#[0-9a-fA-F]{3,8}\b|rgba?\(|hsla?\(", css), [])

    def test_no_external_urls_or_dangerous_js(self):
        allowed = {"http://www.w3.org/2000/svg"}
        self.assertTrue(any(n.startswith("studio/") for n in self.files) and any(n.startswith("gallery/") for n in self.files))
        for name, text in self.files.items():
            if name == "gallery/index.html":
                # Reference URLs are shown as plain text for provenance, never loaded or linked.
                self.assertIsNone(re.search(r"""(?:src|href|action|srcset)\s*=\s*["']?\s*(?:https?:)?//""", text), name)
                self.assertNotIn("<a href=\"http", text)
            else:
                urls = set(re.findall(r"https?://[^\s\"')]+", text)) - allowed
                self.assertEqual(urls, set(), f"{name} references external URLs")
            if name.endswith(".js"):
                for bad in (r"\beval\(", r"new Function\(", r"\.innerHTML\s*=", r"insertAdjacentHTML", r"document\.write", r"\bfetch\(",
                            r"XMLHttpRequest", r"localStorage"):
                    self.assertIsNone(re.search(bad, text), f"{name}: {bad}")
            if name.endswith(".html"):
                self.assertIsNone(re.search(r"\son[a-z]+\s*=", text), f"{name}: inline handler")
                self.assertIn("Content-Security-Policy", text)

    def test_index_links_tokens(self):
        self.assertIn('href="../design-system/tokens.css"', self.files["index.html"])

    def test_synthetic_data_marked(self):
        self.assertIn("Synthetic business scenarios", self.files["content.js"])
        self.assertIn("synthetic", self.files["content.js"].split("dashSub")[1][:80])


if __name__ == "__main__":
    unittest.main()
