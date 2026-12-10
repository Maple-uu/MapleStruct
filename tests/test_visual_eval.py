"""Phase 05 visual evaluation: classification rules (no browser) and detector validation on injected defects (browser)."""
import json
import pathlib
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "evals")]
from maplestruct import capture, session, visual_eval as V  # noqa: E402


def run_(page="p", width=1280, **raw):
    base = {"findings": [], "screenshot": f"shots/{page}-{width}.png", "metrics": {}, "stats": {}, "axe": []}
    base.update(raw)
    return {"page": page, "viewport": [width, 800], "raw": base}


def report(*runs, **job):
    return V.classify({"browser": "test", "axe": "test", "runs": list(runs)}, job)


def finding(kind, selector="main > p", **extra):
    return {"kind": kind, "selector": selector, "component": "main", "rect": {"x": 0, "y": 0, "w": 10, "h": 10}, "text": "t", **extra}


def step(**kw):
    base = {"index": 0, "same": False, "type": "", "selector": "main > a", "text": "x", "rect": {"x": 0, "y": 0, "w": 10, "h": 10},
            "indicator": "ring", "visible": True, "offscreen": False, "obscured": False}
    base.update(kw)
    return base


class Classification(unittest.TestCase):
    def test_same_defect_at_two_widths_is_one_issue_with_a_stable_id(self):
        f = finding("page-overflow-x", right=1500, viewportWidth=1280)
        a = report(run_(width=1280, findings=[f]), run_(width=390, findings=[dict(f, viewportWidth=390)]))
        b = report(run_(width=1280, findings=[f]))
        self.assertEqual(len(a["issues"]), 1)
        self.assertEqual(a["issues"][0]["viewports"], [1280, 390])
        self.assertEqual(a["issues"][0]["issueId"], b["issues"][0]["issueId"])
        issue = a["issues"][0]
        for key in ("issueId", "page", "component", "category", "severity", "method", "evidence", "observed", "expected",
                    "designRule", "suggestedFix", "confidence", "status"):
            self.assertIn(key, issue)
        self.assertEqual((issue["method"], issue["status"]), ("measured", "open"))

    def test_intentional_scroll_region_is_not_a_defect_but_an_unreachable_one_is(self):
        ok = finding("scroll-region", keyboard=True, named=True, scrollWidth=900, clientWidth=300)
        unnamed = dict(ok, selector="div.b", named=False)
        locked = dict(ok, selector="div.c", keyboard=False)
        rep = report(run_(findings=[ok, unnamed, locked]))
        got = {i["selector"]: (i["severity"], i["method"]) for i in rep["issues"]}
        self.assertNotIn("main > p", got)
        self.assertEqual(got["div.b"], ("minor", "heuristic"))
        self.assertEqual(got["div.c"], ("serious", "measured"))

    def test_keyboard_walk_rules(self):
        kb = {"tabbable": 3, "steps": [step(index=0), step(index=1, type="date", selector="input.d"),
                                       step(index=1, same=True, type="date", selector="input.d", indicator="none"),
                                       step(index=2, selector="input.t", indicator="none"), {"lost": True, "after": 2, "total": 3}]}
        rules = [(i["rule"], i["selector"]) for i in report(run_(keyboard=kb))["issues"]]
        self.assertIn(("A-FOCUS-INVISIBLE", "input.t"), rules)           # a real control without any indicator
        self.assertNotIn(("A-FOCUS-INVISIBLE", "input.d"), rules)        # native date segment: not measurable, not a defect
        self.assertFalse([r for r in rules if r[0] == "A-FOCUS-LOST"])   # leaving the last control is the natural end
        kb["steps"][-1] = {"lost": True, "after": 0, "total": 3}
        self.assertIn("A-FOCUS-LOST", [i["rule"] for i in report(run_(keyboard=kb))["issues"]])

    def test_offcanvas_root_cause_and_symptom_are_linked(self):
        f = finding("offcanvas-focusable", selector="aside#nav", count=5, examples=["aside#nav > a"], transform="matrix(1,0,0,1,-240,0)")
        kb = {"tabbable": 1, "steps": [step(selector="aside > a", offscreen=True, obscured=True)]}
        rep = report(run_(width=390, findings=[f], keyboard=kb))
        root = next(i for i in rep["issues"] if i["rule"] == "A-OFFCANVAS-FOCUS")
        symptom = next(i for i in rep["issues"] if i["rule"] == "A-FOCUS-HIDDEN")
        self.assertEqual(symptom["relatedTo"], [root["issueId"]])
        self.assertIn("off-screen", symptom["observed"])
        self.assertIn("inert", root["suggestedFix"]["change"])

    def test_contrast_fix_names_a_token_that_passes(self):
        f = finding("low-contrast", ratio=1.7, required=4.5, color="rgb(196, 196, 196)", background="rgb(255, 255, 255)", fontSize=14)
        tokens = {"--ade-color-fg-muted": "#5b6b85", "--ade-color-fg-subtle": "#c0c0c0"}
        fix = report(run_(findings=[f], rootTokens=tokens))["issues"][0]["suggestedFix"]
        self.assertIn("--ade-color-fg-muted", fix["change"])
        self.assertGreaterEqual(V.contrast(V._rgb("#5b6b85"), (255, 255, 255)), 4.5)

    def test_approved_exception_is_kept_but_not_open(self):
        f = finding("overlap", other="main > q", otherText="u", area=40, controls=False)
        rep = report(run_(findings=[f]), exceptions=[{"rule": "T-OVERLAP", "match": "main > p", "reason": "badge intentionally overlaps"}])
        self.assertEqual(rep["issues"][0]["status"], "approved-exception")
        self.assertEqual((rep["summary"]["open"], rep["summary"]["exceptions"]), (0, 1))

    def test_token_drift_against_the_approved_design(self):
        exp = {"--ade-color-accent": "#3b5bdb", "--ade-badge-bg": "initial", "--ade-color-fg": "var(--ade-x)", "--ade-x": "#111111"}
        same = {"--ade-color-accent": "#3B5BDB", "--ade-badge-bg": "", "--ade-color-fg": "#111111", "--ade-x": "#111111"}
        self.assertFalse(report(run_(rootTokens=same), expectedTokens=exp)["issues"])
        drift = report(run_(rootTokens=dict(same, **{"--ade-color-accent": "#ff0000"})), expectedTokens=exp)["issues"]
        self.assertEqual([i["rule"] for i in drift], ["C-TOKEN-DRIFT"])
        self.assertIn("--ade-color-accent", drift[0]["observed"])

    def test_design_lock_violation_is_reported(self):
        cfg = session.head_config(session.load(ROOT / "examples/admin-demo/design-session"))
        st = {"locks": [{"lockId": "L-T", "scope": "global", "param": "radius", "value": "__locked__", "reason": "test"}]}
        rep = report(run_(), sessionState=st, config=cfg)
        lock = [i for i in rep["issues"] if i["rule"] == "C-LOCK"]
        self.assertTrue(lock and lock[0]["severity"] == "serious" and "L-T" in lock[0]["observed"])
        from maplestruct import theme
        st["locks"][0]["value"] = theme.resolve(cfg, "global")["radius"]   # lock = current value → no conflict
        self.assertFalse([i for i in report(run_(), sessionState=st, config=cfg)["issues"] if i["rule"] == "C-LOCK"])

    def test_subjective_review_is_never_generated_and_needs_a_named_source(self):
        rep = report(run_())
        self.assertTrue(all(v["status"] == "not-evaluated" and not v["entries"] for v in rep["review"].values()))
        self.assertFalse([i for i in rep["issues"] if i["category"] == "subjective" and i["method"] != "heuristic"])
        with tempfile.TemporaryDirectory() as tmp:
            V.write(rep, tmp)
            path = pathlib.Path(tmp) / "report.json"
            with self.assertRaises(ValueError):
                V.record_review(path, "p", "visual-balance", "engine", "measured", "looks fine")
            with self.assertRaises(ValueError):
                V.record_review(path, "p", "visual-balance", "agent", "agent-visual-judgement", "x", rating=7)
            V.record_review(path, "p", "task-orientation", "Claude (host agent)", "agent-visual-judgement", "Primary action is below the fold.")
            saved = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(saved["review"]["task-orientation"]["status"], "reviewed")
            entry = next(i for i in saved["issues"] if i["category"] == "subjective")
            self.assertEqual((entry["method"], entry["confidence"]), ("agent-visual-judgement", "medium"))
            self.assertIn("agent-visual-judgement", (pathlib.Path(tmp) / "REPORT.md").read_text(encoding="utf-8"))

    def test_compare_flags_new_blocking_issues(self):
        a = report(run_(findings=[finding("page-overflow-x", right=1500, viewportWidth=1280)]))
        b = report(run_(findings=[finding("control-obscured", selector="main > button", by="div.x")]))
        d = V.compare(a, b)
        self.assertEqual((len(d["resolved"]), len(d["new"]), len(d["newBlocking"])), (1, 1, 1))
        self.assertEqual(V.compare(a, a)["persisting"], [a["issues"][0]["issueId"]])


@unittest.skipUnless(capture.available()[0], "Node + playwright-core + Edge not available")
class DetectorValidation(unittest.TestCase):
    """Known defects injected into a temp copy of the order desk must be found; normal design behaviour must not be."""

    @classmethod
    def setUpClass(cls):
        import order_desk_check as O
        from visual import CONTROLS, DEFECTS, inject
        cls.DEFECTS = DEFECTS
        cls.reports = {}
        with tempfile.TemporaryDirectory() as tmp:
            for name, defects in (("injected", tuple(DEFECTS)), ("controls", ())):
                target = inject(pathlib.Path(tmp) / name / "order-desk", defects=defects, controls=tuple(CONTROLS))
                with O.serve(target) as origin:
                    job = O.eval_job(origin, viewports=((1280, 800), (390, 844)), keyboard=(1280,))
                    job["pages"] = [p for p in job["pages"] if p["name"] in ("dashboard", "orders")]
                    cls.reports[name] = V.run(job, pathlib.Path(tmp) / name / "report")

    def test_every_injected_defect_is_detected(self):
        rules = {i["rule"] for i in self.reports["injected"]["issues"]}
        self.assertEqual([k for k, (r, _, _) in self.DEFECTS.items() if r not in rules], [])

    def test_normal_design_behaviour_is_not_reported(self):
        for rep in self.reports.values():
            text = " ".join(i["observed"] + " " + (i["selector"] or "") for i in rep["issues"])
            for marker in ("DECOR", "Decorated", "Neighbour", "Hidden cell", "inj-scroll-in", "table-scroll", "inj-ellipsis"):
                self.assertNotIn(marker, text)

    def test_controls_only_copy_has_no_objective_defects(self):
        s = self.reports["controls"]["summary"]
        self.assertEqual((s["byCategory"]["technical"], s["byCategory"]["accessibility"], s["objectiveBlocking"]), (0, 0, 0))


if __name__ == "__main__":
    unittest.main()
