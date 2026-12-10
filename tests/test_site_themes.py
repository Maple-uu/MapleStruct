"""Phase 08.2b — site themes (D-101): the local theme library, its 8-dimension difference rule, local fonts with
Chinese first-class, contrast, the theme fields of the site document, and the theme list in the workspace state.

Visual quality is judged by the user from evals/results/phase082/themes/ (same page, same content, same size);
the format audit in real Edge is evals/phase082_themes.py.
"""
import copy
import json
import os
import pathlib
import re
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.dont_write_bytecode = True
TMP_ENV = tempfile.mkdtemp(prefix="ade-themes-env-")
os.environ["MAPLESTRUCT_CONFIG_HOME"] = str(pathlib.Path(TMP_ENV) / "cfg")
os.environ["MAPLESTRUCT_DATA_DIR"] = str(pathlib.Path(TMP_ENV) / "data")
from maplestruct import params as P, site as SITE, site_themes as TH, theme  # noqa: E402

CJK_WINDOWS = {"Microsoft YaHei UI", "Microsoft YaHei", "DengXian", "SimSun", "SimHei", "KaiTi", "FangSong", "YouYuan", "STZhongsong", "STSong"}
UNSAFE = re.compile(r"url\s*\(|@import|expression\s*\(|javascript:|</?\s*style|\\", re.I)


class Library(unittest.TestCase):
    def test_six_to_eight_valid_themes_with_both_languages(self):
        lib = TH.library()
        self.assertTrue(6 <= len(lib) <= 8, len(lib))
        self.assertEqual(len({t["id"] for t in lib}), len(lib))
        for t in lib:
            self.assertEqual(TH.check(t), [], t["id"])
            for k in ("name", "summary"):
                self.assertTrue(t[k]["zh"] and t[k]["en"])

    def test_any_two_themes_differ_in_at_least_four_of_eight_dimensions(self):
        rows = TH.difference_table()
        self.assertEqual(len(rows), len(TH.library()) * (len(TH.library()) - 1) // 2)
        weak = [r for r in rows if r["count"] < 4]
        self.assertEqual(weak, [], "spec §3.6: at least 4 of the 8 dimensions must differ visibly")

    def test_light_dark_and_colour_usage_are_all_represented(self):
        usages = {TH._usage(TH._p(t)) for t in TH.library()}
        self.assertEqual(usages, {"restrained", "bold", "dark"})

    def test_fonts_are_local_with_a_chinese_face_and_a_generic_fallback(self):
        for t in TH.library():
            for role in ("body", "heading"):
                stack = t["fonts"][role]
                self.assertTrue(CJK_WINDOWS & set(stack), f"{t['id']}.{role}: needs a local Chinese face")
                self.assertIn(stack[-1], ("sans-serif", "serif", "monospace"))
        css = TH.css("editorial")
        self.assertNotIn("@font-face", css)
        self.assertNotRegex(css, r"https?://")

    def test_css_passes_the_engine_contrast_gate_and_the_renderer_filter(self):
        for t in TH.library():
            css = TH.css(t["id"])
            self.assertIsNone(UNSAFE.search(css), t["id"])  # site-render.js refuses CSS matching this
            self.assertIn("--ade-font-sans:", css.split("site theme")[-1])
            out = theme.compile({"template": t["id"], "global": P.normalize(t["params"]), "pages": {}, "components": {}})
            self.assertEqual([r for r in out["contrast"] if not r["pass"]], [], t["id"])

    def test_unsafe_or_broken_theme_files_are_refused(self):
        t = copy.deepcopy(TH.get("clean"))
        t["fonts"]["body"] = ["Evil); } body { background: url(x", "sans-serif"]
        self.assertTrue(any(p.startswith("fonts.body") for p in TH.check(t)))
        t = copy.deepcopy(TH.get("clean"))
        t["params"]["nav"] = "teleport"
        self.assertTrue(TH.check(t))
        t = copy.deepcopy(TH.get("clean"))
        del t["name"]["en"]
        self.assertTrue(any(p.startswith("name") for p in TH.check(t)))

    def test_describe_covers_the_eight_dimensions_in_both_languages(self):
        for t in TH.library():
            d = TH.describe(t)
            self.assertEqual(set(d), {k for k, _, _ in TH.DIMENSIONS})
            self.assertTrue(all(v["zh"] and v["en"] for v in d.values()))
        md = TH.difference_md()
        self.assertIn("Minimum over all pairs", md)


class SiteDocument(unittest.TestCase):
    def doc(self):
        d = SITE.blank_site("zh")
        SITE.add_page(d, "form", "仪器申请")
        return d

    def test_site_and_page_themes_validate_by_id(self):
        d = self.doc()
        d["theme"] = "poster"
        d["pages"][1]["theme"] = "console"
        self.assertEqual(SITE.validate(d), [])
        d["theme"] = "nope"
        self.assertTrue(any(p.startswith("site.theme") for p in SITE.validate(d)))
        d["theme"] = "clean"
        d["pages"][0]["theme"] = {"css": "body{}"}
        self.assertTrue(any(".theme" in p for p in SITE.validate(d)))

    def test_switching_theme_changes_nothing_but_the_theme(self):
        a = self.doc()
        b = copy.deepcopy(a)
        b["theme"] = "nocturne"
        b["pages"][0]["theme"] = "civic"
        rows = SITE.summary_diff(a, b)
        self.assertEqual({r["param"].split(" · ")[-1] for r in rows}, {"theme"}, rows)
        strip = lambda d: json.dumps({**d, "theme": None, "pages": [{**p, "theme": None} for p in d["pages"]]}, sort_keys=True)  # noqa: E731
        self.assertEqual(strip(a), strip(b))


class WorkspaceState(unittest.TestCase):
    def test_builder_list_has_css_names_and_dimensions(self):
        lst = TH.builder_list()
        self.assertEqual([x["id"] for x in lst], TH.ids())
        for x in lst:
            self.assertTrue(x["css"].startswith("/* Generated by ADE"))
            self.assertEqual(len(x["dims"]), 8)
            self.assertRegex(x["accent"], r"^#[0-9a-f]{6}$")
        self.assertEqual({x["id"] for x in lst if x["dark"]}, {"console", "nocturne"})


if __name__ == "__main__":
    unittest.main()
