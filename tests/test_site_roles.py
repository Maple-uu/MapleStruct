"""Roles (D-111): build the system per account type — who sees which page, section, element, table column, form field or
button; each person's own rows; the AI change format and the templates know roles too."""
from __future__ import annotations

import copy
import os
import pathlib
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
TMP_ENV = tempfile.mkdtemp(prefix="ade-roles-env-")
os.environ["MAPLESTRUCT_CONFIG_HOME"] = str(pathlib.Path(TMP_ENV) / "cfg")
os.environ["MAPLESTRUCT_DATA_DIR"] = str(pathlib.Path(TMP_ENV) / "data")
from maplestruct import ai_assist as AI, site as SITE, site_templates as ST  # noqa: E402


def doc_with_roles():
    d = SITE.blank_site("zh")
    d["roles"] = SITE.localise(ST.DEFAULT_ROLES, "zh")
    for k in ("leave-request", "leave-approval", "attendance"):
        SITE.add_page(d, k)
    return d


def blocks(d, typ):
    return [b for p in d["pages"] for s in p["sections"] for b in s["blocks"] if b["type"] == typ]


class Roles(unittest.TestCase):
    def test_default_roles_and_template_suggestions(self):
        d = doc_with_roles()
        self.assertEqual([r["name"] for r in d["roles"]], ["管理员", "员工"])
        by = {p["nav"]: p.get("roles") for p in d["pages"]}
        self.assertEqual(by["请假审批"], ["admin"])
        self.assertEqual(by["考勤统计"], ["admin"])
        self.assertIsNone(by["请假申请"])  # everyone requests leave
        self.assertEqual(SITE.validate(d), [])
        self.assertEqual(SITE.lint(d), [])
        plain = SITE.blank_site("zh")
        self.assertNotIn("roles", SITE.add_page(plain, "leave-approval"))  # no roles in the site: no restriction

    def test_every_level_can_name_roles_and_unknown_roles_are_refused(self):
        d = doc_with_roles()
        page = d["pages"][1]
        sec = page["sections"][1]
        table = blocks(d, "table")[0]
        form = blocks(d, "form")[0]
        sec["roles"] = ["employee"]
        table["roles"] = ["admin", "employee"]
        table["props"]["columns"][-1]["roles"] = ["admin"]
        form["props"]["fields"][0]["roles"] = ["admin"]
        blocks(d, "header")[0]["props"]["actions"] = [{"label": "导出", "roles": ["admin"]}]
        self.assertEqual(SITE.validate(d), [])
        for where in (lambda x: x["pages"][1].__setitem__("roles", ["boss"]),
                      lambda x: blocks(x, "table")[0]["props"]["columns"][0].__setitem__("roles", ["boss"]),
                      lambda x: blocks(x, "form")[0]["props"]["fields"][0].__setitem__("roles", "admin")):
            bad = copy.deepcopy(d)
            where(bad)
            self.assertTrue(SITE.validate(bad), "should be refused")
        bad = copy.deepcopy(d)
        bad["roles"].append({"id": "admin", "name": "重复"})
        self.assertTrue(any("roles[2].id" in p for p in SITE.validate(bad)))

    def test_role_home_and_lint(self):
        d = doc_with_roles()
        approval = next(p for p in d["pages"] if p["nav"] == "请假审批")
        d["roles"][1]["home"] = approval["id"]
        self.assertEqual(SITE.validate(d), [])
        self.assertTrue(any("home page is hidden" in x for x in SITE.lint(d)))
        d["roles"][1]["home"] = "p-nowhere"
        self.assertTrue(any("roles[1].home" in p for p in SITE.validate(d)))
        e = doc_with_roles()
        for p in e["pages"]:
            p["roles"] = ["admin"]
        self.assertTrue(any("sees no page" in x for x in SITE.lint(e)))

    def test_visible_to(self):
        self.assertTrue(SITE.visible_to({}, "employee"))
        self.assertTrue(SITE.visible_to({"roles": []}, "employee"))
        self.assertTrue(SITE.visible_to({"roles": ["admin"]}, None))  # design view: everyone
        self.assertFalse(SITE.visible_to({"roles": ["admin"]}, "employee"))

    def test_own_rows_and_diff(self):
        d = doc_with_roles()
        req = next(b for b in blocks(d, "table") if b["props"]["source"] == "sample-leave" and not b["props"].get("selectable"))
        self.assertEqual(req["props"]["ownRows"], "person")  # “请假记录” shows each person their own requests
        e = copy.deepcopy(d)
        e["pages"][0]["roles"] = ["admin"]
        e["roles"][0]["name"] = "主管"
        params = {r["param"] for r in SITE.summary_diff(d, e)}
        self.assertIn("roles", params)
        self.assertTrue(any(p.endswith("· roles") for p in params))

    def test_ai_can_set_roles(self):
        d = doc_with_roles()
        pid = d["pages"][0]["id"]
        new, _ = AI.merge(d, {"update": [{"id": pid, "set": {"roles": ["admin"]}}]})
        self.assertEqual(SITE.validate(new), [])
        self.assertEqual(new["pages"][0]["roles"], ["admin"])
        self.assertIn("roles (account types)", AI.reference([], []))
        new, _ = AI.merge(d, {"site": {"roles": [{"id": "admin", "name": "管理员"}, {"id": "manager", "name": "部门主管"}]}})
        self.assertEqual([r["id"] for r in new["roles"]], ["admin", "manager"])


if __name__ == "__main__":
    unittest.main()
