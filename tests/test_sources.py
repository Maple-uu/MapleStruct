"""Phase 03.2 — research source classification (D-052): the source type decides which design conclusions a card may
support. Documentation sites are not product style; legacy cards and catalogs stay valid."""
import json
import pathlib
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))
from maplestruct import capture, discover, pipeline, research  # noqa: E402
import fixtures_phase031 as F  # noqa: E402


class Classification(unittest.TestCase):
    def test_required_types_and_their_claims(self):
        for t in ("design-documentation", "component-demo", "live-application", "template-gallery", "asset-repository"):
            self.assertIn(t, research.SOURCE_TYPES)
        doc = research.classify({"sourceType": "design-documentation"})
        self.assertEqual(doc["styleParams"], [])
        self.assertIn("stated-tokens", doc["supports"])
        self.assertIn("visual-style", doc["notSupports"])
        self.assertEqual(research.classify({"sourceType": "live-application"})["styleParams"], "*")
        self.assertNotIn("layout", research.classify({"sourceType": "component-demo"})["styleParams"])
        self.assertEqual(research.classify({"sourceType": "asset-repository"})["styleParams"], [])

    def test_legacy_records_are_inferred_not_rejected(self):
        self.assertEqual(research.classify({"kind": "design-system-docs"})["sourceType"], "design-documentation")
        self.assertEqual(research.classify({"kind": "live-demo"})["basis"], "inferred-from-legacy-fields")
        self.assertEqual(research.classify({"evidenceType": "documentation_text"})["sourceType"], "design-documentation")
        self.assertEqual(research.classify({})["sourceType"], "unclassified")
        cards = json.loads((ROOT / "examples" / "admin-demo" / "design" / "references.json").read_text(encoding="utf-8"))["references"]
        self.assertEqual(research.validate(cards), [])              # Phase 02/03 cards without sourceType stay valid
        self.assertTrue(all(research.score(c, {"modules": []})["sourceType"] for c in cards))

    def test_unknown_source_type_is_rejected(self):
        s = capture.summarize(F.capture())
        card = capture.card_for(s, "REF-X", "X", ["dashboard"], "MIT", source={"sourceType": "template-gallery"})
        card["sourceType"] = "blog-post"
        self.assertTrue(any("unknown sourceType" in p for p in research.validate([card])))

    def test_catalog_is_fully_classified(self):
        cat = json.loads((ROOT / "research" / "sources.json").read_text(encoding="utf-8"))
        self.assertTrue(all(s.get("sourceType") in research.SOURCE_TYPES for s in cat["sources"]))
        with tempfile.TemporaryDirectory() as d, self.assertRaises(ValueError):
            discover.add(pathlib.Path(d) / "c.json", "https://example.org/x", "X", "blog", [], [], "t", "q")   # no type → refused


class DocumentationIsNotProductStyle(unittest.TestCase):
    def setUp(self):
        self.s = capture.summarize(F.capture())

    def test_doc_capture_card_has_no_style_rules_or_params(self):
        card = capture.card_for(self.s, "REF-CAP-DOC", "Docs", ["orders"], "MIT", source={"sourceType": "design-documentation"})
        self.assertEqual(research.validate([card]), [])
        self.assertEqual(card["derivedRules"], [])
        self.assertTrue(all(o.startswith("[design-documentation — page chrome") for o in card["observations"]))
        kept, dropped = research.allowed_style_params({"sourceType": "design-documentation"}, capture.to_params(self.s))
        self.assertEqual(kept, {})
        self.assertIn("layout", dropped)

    def test_component_demo_keeps_component_params_only(self):
        kept, dropped = research.allowed_style_params({"sourceType": "component-demo"}, capture.to_params(self.s))
        self.assertTrue(set(kept) <= set(research.SOURCE_TYPES["component-demo"]["styleParams"]))
        self.assertTrue({"layout", "nav"} & set(dropped) or "layout" not in capture.to_params(self.s))

    def test_ranking_keeps_a_style_capable_source(self):
        srcs = [{"id": f"d{i}", "url": f"https://docs{i}.example.org/", "title": f"D{i}", "sourceType": "design-documentation",
                 "modules": ["orders"], "tags": ["dense"], "codeLicense": "MIT"} for i in range(4)]
        srcs.append({"id": "g", "url": "https://demo.example.org/", "title": "G", "sourceType": "template-gallery", "modules": [], "tags": [],
                     "codeLicense": "MIT"})
        ranked = discover.rank(srcs, {"modules": ["orders"], "style": {"keywords": ["dense"]}}, top=3)
        self.assertTrue(any(r["styleEvidence"] for r in ranked))

    def test_pipeline_does_not_turn_documentation_into_a_style_template(self):
        with tempfile.TemporaryDirectory() as d:
            d = pathlib.Path(d)
            cat = {"sources": [
                {"id": "docs-a", "url": "https://docs.example.org/table", "title": "Docs A", "sourceType": "design-documentation",
                 "modules": ["orders"], "tags": ["dense"], "codeLicense": "MIT"},
                {"id": "demo-b", "url": "https://demo.example.org/", "title": "Demo B", "sourceType": "template-gallery",
                 "modules": ["dashboard"], "tags": ["dense"], "codeLicense": "MIT"}]}
            (d / "cat.json").write_text(json.dumps(cat), encoding="utf-8")
            caps = d / "caps"
            for sid in ("docs-a", "demo-b"):
                c = F.capture()
                c["id"] = sid
                (caps / sid).mkdir(parents=True)
                (caps / sid / "capture.json").write_text(json.dumps(c), encoding="utf-8")
            rec = pipeline.run(ROOT / "examples" / "admin-demo" / "design", d / "ws", catalogs=[d / "cat.json"], top=2,
                               capture_mode="reuse", captures_dir=caps, use_uupm=False, core_templates=ROOT / "templates")
            tids = {t.name for t in (d / "ws" / "templates").glob("res-*.json")}
            self.assertIn("res-demo-b.json", tids)
            self.assertNotIn("res-docs-a.json", tids)
            cap_step = next(s for s in rec["log"] if s["step"] == "capture")
            self.assertEqual([x["id"] for x in cap_step["notCapturedForStyle"]], ["docs-a"])


if __name__ == "__main__":
    unittest.main()
