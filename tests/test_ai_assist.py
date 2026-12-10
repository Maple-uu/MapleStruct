"""Phase 08.2 AI assistant (D-105): the fixed Claude Code command, the subscription-only guard, the change format and the
assistant's runs. The CLI is a local stand-in (tests/fixtures/fake_claude_cli.py): no network, no account, no cost."""
from __future__ import annotations

import copy
import os
import pathlib
import sys
import tempfile
import time
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
TMP_ENV = tempfile.mkdtemp(prefix="ade-ai-env-")
os.environ["MAPLESTRUCT_CONFIG_HOME"] = str(pathlib.Path(TMP_ENV) / "cfg")
os.environ["MAPLESTRUCT_DATA_DIR"] = str(pathlib.Path(TMP_ENV) / "data")
from maplestruct import ai_assist as AI, site as SITE  # noqa: E402

FAKE = str(ROOT / "tests" / "fixtures" / "fake_claude_cli.py")


def doc():
    d = SITE.blank_site("zh")
    SITE.add_page(d, "dashboard", "总览")
    return d


def first(d, typ):
    return next(b for p in d["pages"] for s in p["sections"] for b in s["blocks"] if b["type"] == typ)


class Command(unittest.TestCase):
    def test_fixed_flags_no_tools_no_bare(self):
        cmd = AI.command("claude.exe", "sonnet")
        for f in ("-p", "--safe-mode", "--strict-mcp-config", "--no-session-persistence", "--disable-slash-commands", "--json-schema"):
            self.assertIn(f, cmd)
        self.assertEqual(cmd[cmd.index("--tools") + 1], "")
        self.assertNotIn("--bare", cmd)  # bare mode only accepts an API key (billed separately)
        self.assertNotIn("--dangerously-skip-permissions", cmd)
        with self.assertRaises(AI.AIError):
            AI.command("claude.exe", "claude-opus; rm -rf /")

    def test_child_env_drops_api_keys_and_host_markers_but_keeps_the_rest(self):
        env = {"ANTHROPIC_API_KEY": "x", "ANTHROPIC_BASE_URL": "x", "CLAUDECODE": "1", "CLAUDE_CODE_USE_BEDROCK": "1",
               "CLAUDE_CODE_ENTRYPOINT": "cli", "AWS_BEARER_TOKEN_BEDROCK": "x", "CLAUDE_CODE_OAUTH_TOKEN": "sub", "PATH": "p"}
        with mock.patch.dict(os.environ, env, clear=True), mock.patch.object(AI.AP.urllib.request, "getproxies", return_value={}):
            out = AI.child_env()
        self.assertEqual(set(out), {"CLAUDE_CODE_OAUTH_TOKEN", "PATH"})


class Merge(unittest.TestCase):
    def test_update_merges_props_and_place(self):
        d = doc()
        k = first(d, "kpi")
        new, info = AI.merge(d, {"update": [{"id": k["id"], "set": {"props": {"label": "待审批申请"}, "place": {"desktop": {"w": 12}}}}]})
        k2 = first(new, "kpi")
        self.assertEqual(k2["props"]["label"], "待审批申请")
        self.assertEqual(k2["props"]["value"], k["props"]["value"])  # untouched properties stay
        self.assertEqual(k2["place"]["desktop"]["w"], 12)
        self.assertEqual(k2["place"]["desktop"]["y"], k["place"]["desktop"]["y"])
        self.assertEqual(SITE.validate(new), [])
        self.assertEqual(info["ids"], [k["id"]])
        self.assertEqual(first(d, "kpi")["props"]["label"], k["props"]["label"])  # the base is not modified

    def test_update_refuses_structural_keys(self):
        d = doc()
        with self.assertRaises(AI.AIError):
            AI.merge(d, {"update": [{"id": first(d, "kpi")["id"], "set": {"type": "image"}}]})
        with self.assertRaises(AI.AIError):
            AI.merge(d, {"site": {"schema": "x"}})

    def test_remove_page_scrubs_links_and_moves_home(self):
        d = doc()
        home, other = d["pages"][0]["id"], d["pages"][1]["id"]
        d["pages"][1]["sections"][0]["blocks"][0]["props"]["actions"] = [{"label": "回首页", "link": {"page": home}}]
        self.assertEqual(SITE.validate(d), [])
        new, info = AI.merge(d, {"remove": [home]})
        self.assertEqual(new["home"], other)
        self.assertEqual(new["pages"][0]["sections"][0]["blocks"][0]["props"]["actions"][0]["link"], {})
        self.assertEqual(SITE.validate(new), [])
        self.assertEqual(info["removedPages"], [home])

    def test_missing_ids_strict_vs_tolerant(self):
        d = doc()
        ch = {"update": [{"id": "b-gone", "set": {"name": "x"}}], "site": {"name": "新名字"}}
        with self.assertRaises(AI.AIError):
            AI.merge(d, ch, strict=True)
        new, info = AI.merge(d, ch, strict=False)
        self.assertEqual(new["name"], "新名字")
        self.assertEqual(len(info["skipped"]), 1)

    def test_check_rejects_unsafe_or_unknown_content(self):
        d = doc()
        sec = d["pages"][0]["sections"][0]["id"]
        bad = {"reply": "x", "addBlocks": [{"section": sec, "block": {"id": "b-new1", "type": "text",
                                                                        "props": {"text": "hi", "link": {"url": "javascript:alert(1)"}},
                                                                        "place": {"desktop": {"x": 0, "y": 0, "w": 6, "h": 6}}}}]}
        new, _, probs = AI.check(d, bad)
        self.assertIsNone(new)
        self.assertTrue(any("url" in p for p in probs), probs)
        self.assertEqual(AI.check(d, {"reply": "只是回答"}), (None, {}, []))

    def test_prompt_carries_document_selection_and_request(self):
        d = doc()
        k = first(d, "kpi")
        p = AI.build_prompt(d, "把这个改大一点", [{"role": "user", "text": "你好"}], d["pages"][1]["id"], [k["id"]],
                            themes=[{"id": "clean", "name": {"en": "Clean"}}], icons=["form"])
        self.assertIn('"schema":"ade.site/0.1"', p)
        self.assertIn(k["id"] + " (block: kpi", p)
        self.assertTrue(p.endswith("REQUEST:\n把这个改大一点"))
        self.assertIn("clean (Clean)", p)
        for t in SITE.BLOCKS:
            self.assertIn(f"- {t} (", p)


class Runs(unittest.TestCase):
    def setUp(self):
        self.env = mock.patch.dict(os.environ, {"MAPLESTRUCT_AI_CLI": FAKE})
        self.env.start()
        self.addCleanup(self.env.stop)
        self.dir = pathlib.Path(tempfile.mkdtemp(prefix="ade-ai-ws-"))
        self.ai = AI.Assistant(self.dir, lambda: {"themes": [], "icons": ["form"]})

    def wait(self, jid, limit=40):
        for _ in range(limit * 10):
            v = self.ai.view(jid)
            if v["status"] != "running":
                return v
            time.sleep(0.1)
        self.fail("the run did not finish")

    def test_cli_run_and_subscription_guard(self):
        r = AI.run_cli(FAKE, "sonnet", "CURRENT DOCUMENT (JSON):\n{}\n\nREQUEST:\n[question]")
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["meta"]["apiKeySource"], "none")
        with mock.patch.dict(os.environ, {"FAKE_AI_KEY_SOURCE": "ANTHROPIC_API_KEY"}):
            r = AI.run_cli(FAKE, "sonnet", "REQUEST:\n[question]")
        self.assertFalse(r["ok"])
        self.assertEqual(r["code"], "api-key")
        r = AI.run_cli(FAKE, "sonnet", "REQUEST:\n[login]")
        self.assertEqual(r["code"], "login")

    def test_consent_is_needed_before_any_run(self):
        with self.assertRaises(AI.AIError):
            self.ai.start(doc(), "你好")
        with self.assertRaises(AI.AIError):
            self.ai.set_settings({"provider": "claude-code", "enabled": True})
        st = self.ai.set_settings({"provider": "claude-code", "enabled": True, "consent": True, "model": "haiku"})
        self.assertTrue(st["settings"]["enabled"])
        self.assertEqual(st["settings"]["model"], "haiku")
        self.assertTrue(st["cli"]["found"])

    def test_chat_changes_apply_onto_the_current_draft(self):
        self.ai.set_settings({"provider": "claude-code", "enabled": True, "consent": True})
        d = doc()
        v = self.wait(self.ai.start(d, "改名并加一个仪器申请页", page=d["pages"][1]["id"])["job"])
        self.assertEqual(v["status"], "done", v)
        self.assertTrue(v["changed"], (v, self.ai.log()[-1]))
        cur = copy.deepcopy(d)
        cur["pages"][0]["title"] = "用户在 AI 工作时改的标题"  # edited meanwhile: kept
        r = self.ai.apply(v["job"], cur)
        self.assertEqual(SITE.validate(r["site"]), [])
        self.assertEqual(r["site"]["name"], "仪器管理系统")
        self.assertEqual(r["site"]["pages"][0]["title"], "用户在 AI 工作时改的标题")
        self.assertEqual(r["site"]["pages"][-1]["nav"], "仪器申请")
        self.assertEqual(first(r["site"], "kpi")["props"]["label"], "待审批申请")
        log = self.ai.log()
        self.assertEqual([m["role"] for m in log], ["user", "ai"])
        self.assertTrue(log[1]["applied"])
        runs = list((self.dir / "ai-runs").glob("A-*.json"))
        self.assertEqual(len(runs), 1)

    def test_invalid_answer_is_repaired_once(self):
        self.ai.set_settings({"provider": "claude-code", "enabled": True, "consent": True})
        v = self.wait(self.ai.start(doc(), "[invalid-once] 加一个板块")["job"])
        self.assertEqual(v["status"], "done", v)
        self.assertEqual(v["attempt"], 2)

    def test_question_only_and_cancel(self):
        self.ai.set_settings({"provider": "claude-code", "enabled": True, "consent": True})
        v = self.wait(self.ai.start(doc(), "[question] 这个页面适合做什么？")["job"])
        self.assertEqual(v["status"], "done")
        self.assertFalse(v["changed"])
        with self.assertRaises(AI.AIError):
            self.ai.apply(v["job"], doc())
        jid = self.ai.start(doc(), "[slow] 慢慢改")["job"]
        time.sleep(1.0)
        with self.assertRaises(AI.AIError):
            self.ai.start(doc(), "第二条")  # one run at a time
        self.ai.cancel(jid)
        self.assertEqual(self.wait(jid, 15)["status"], "cancelled")


if __name__ == "__main__":
    unittest.main()
