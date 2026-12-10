"""Attendance and leave templates (D-109): clock-in, attendance overview, leave request and leave approval pages."""
from __future__ import annotations

import os
import pathlib
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
TMP_ENV = tempfile.mkdtemp(prefix="ade-hr-env-")
os.environ["MAPLESTRUCT_CONFIG_HOME"] = str(pathlib.Path(TMP_ENV) / "cfg")
os.environ["MAPLESTRUCT_DATA_DIR"] = str(pathlib.Path(TMP_ENV) / "data")
from maplestruct import site as SITE, site_templates as ST  # noqa: E402

HR_PAGES = ("clock-in", "attendance", "leave-request", "leave-approval")


class Templates(unittest.TestCase):
    def test_pages_validate_in_both_languages_and_bring_their_data(self):
        for lang in ("zh", "en"):
            d = SITE.blank_site(lang)
            for k in HR_PAGES:
                SITE.add_page(d, k)
            self.assertEqual(SITE.validate(d), [], lang)
            self.assertEqual(SITE.lint(d), [], lang)
            self.assertTrue({"sample-attendance", "sample-my-attendance", "sample-leave"} <= set(d["data"]["tables"]))
            text = str(d)
            self.assertNotIn("'zh':", text)  # one language only once used

    def test_registry_groups_them_as_attendance_and_leave(self):
        reg = SITE.registry()
        # attendance-live (0.12) is the same group bound to imported attendance data instead of sample rows
        self.assertEqual({k for k, v in reg["pages"].items() if v.get("kind") == "hr"}, set(HR_PAGES) | {"attendance-live"})
        for k in HR_PAGES:
            for sid in ST.PAGES[k]["sections"]:
                self.assertIn(sid, ST.SECTIONS)
                for tid in ST.SECTIONS[sid].get("tables", []):
                    self.assertIn(tid, ST.SAMPLE_TABLES)

    def test_page_subtitle_and_title(self):
        d = SITE.blank_site("zh")
        p = SITE.add_page(d, "leave-request", "请假")
        head = p["sections"][0]["blocks"][0]
        self.assertEqual(head["props"]["title"], "请假")
        self.assertEqual(head["props"]["subtitle"], "查看假期余额，提交请假，跟踪审批进度")

    def test_leave_form_writes_into_the_leave_table(self):
        form = next(b for b in ST.SECTIONS["leave-form"]["blocks"] if b["type"] == "form")["props"]
        cols = {c["key"] for c in ST.SAMPLE_TABLES[form["target"]]["columns"]}
        self.assertTrue({"person", "type", "start", "end", "days", "reason"} <= {f["id"] for f in form["fields"]} & cols)
        self.assertEqual(ST.SAMPLE_TABLES["sample-leave"]["statuses"][0]["key"], "pending")  # a new request waits for approval

    def test_clock_in_page_shows_only_my_records_matching_its_figures(self):
        mine = ST.SAMPLE_TABLES["sample-my-attendance"]["rows"]
        self.assertEqual({r["person"]["zh"] for r in mine}, {"李明"})
        self.assertEqual(sum(1 for r in mine if r["clockIn"]), 5)  # “本月出勤 5 天”
        self.assertFalse(any(r["status"] in ("late", "missing") for r in mine))  # “迟到 0 次”, “缺卡 0 次”
        over = sum(max(0, r["hours"] - 8) for r in mine if r["hours"])
        self.assertAlmostEqual(over, 2.5, delta=0.1)  # “加班 2.5 小时”

    def test_overview_figures_agree_with_the_sample_data(self):
        rows = ST.SAMPLE_TABLES["sample-attendance"]["rows"]
        today = [r for r in rows if r["date"] == "2026-12-08"]
        self.assertEqual((len([r for r in today if r["clockIn"]]), len(today)), (3, 3))  # “今日出勤 3 / 3”
        self.assertEqual(sum(r["status"] == "late" for r in today), 1)  # “今日迟到 1”
        st = [r["status"] for r in rows]
        self.assertEqual((st.count("late"), st.count("early"), st.count("missing")), (2, 1, 1))  # summary: 迟到 2, 早退 1, 缺卡 1
        hours = [r["hours"] for r in rows if r["hours"]]
        self.assertAlmostEqual(sum(hours) / len(hours), 8.3, delta=0.05)  # “平均工时 8.3 小时”
        leave = ST.SAMPLE_TABLES["sample-leave"]["rows"]
        self.assertEqual(sum(r["status"] == "pending" for r in leave), 3)  # “待我审批 3”
        self.assertEqual(sum(r["status"] == "approved" and r["start"].startswith("2026-12") for r in leave), 1)  # “本月已批准 1”

    def test_attendance_hours_follow_the_clock_times(self):
        for r in ST.SAMPLE_TABLES["sample-attendance"]["rows"]:
            if r["clockIn"] and r["clockOut"]:
                self.assertGreater(r["hours"], 6)
            else:
                self.assertIsNone(r["hours"])


if __name__ == "__main__":
    unittest.main()
