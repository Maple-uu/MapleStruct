"""Cross-process handoff, stale edits, and offline synthetic provider coverage."""
import copy
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tests/fixtures")]
from maplestruct import ai_assist as ai, ai_providers as providers, site
import fake_model_server


class Management(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        env = patch.dict(os.environ, {"MAPLESTRUCT_CONFIG_HOME": str(self.folder / "cfg"), "MAPLESTRUCT_DATA_DIR": str(self.folder / "data"),
                                     "MAPLESTRUCT_AI_CLI": str(ROOT / "tests/fixtures/fake_claude_cli.py"),
                                     "MAPLESTRUCT_CODEX_CLI": str(ROOT / "tests/fixtures/fake_codex_cli.py")})
        env.start()
        self.addCleanup(env.stop)
        self.app = ai.Assistant(self.folder)
        self.doc = site.blank_site()
        self.pg = site.add_page(self.doc, "resources")
        self.block = self.pg["sections"][0]["blocks"][0]

    def test_host_restart_and_conflict(self):
        self.app.set_settings({"enabled": True, "consent": True})
        jid = self.app.start(self.doc, "Rename", self.pg["id"], [self.block["id"]])["job"]
        self.app = ai.Assistant(self.folder)
        req = self.app.host_request()
        self.assertIsNone(req["context"])
        self.assertEqual(req["selection"], [self.block])
        result = {"reply": "Renamed", "update": [{"id": self.block["id"], "set": {"props": {"title": "New"}}}]}
        self.app.host_reply(jid, result)
        self.assertRaises(ai.AIError, self.app.host_reply, jid, result)
        self.block["props"]["title"] = "User edit"
        self.assertRaises(ai.AIError, self.app.apply, jid, self.doc)

    def test_local_adapter_and_destination_consent(self):
        server, url = fake_model_server.start(require_key=False)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        cfg = providers.save({"preset": "vllm", "name": "Fixture", "baseUrl": url, "model": "local-test-model"})
        self.assertEqual(cfg["scope"], "loopback")
        p = providers.get(cfg["id"])
        self.assertIn("local-test-model", providers.list_models(p)["models"])
        prompt = ai.build_prompt(self.doc, "Update", page=self.pg["id"])
        run = providers.run_http(p, p["model"], ai.SYSTEM_PROMPT, prompt)
        self.assertTrue(run["ok"], run)
        self.app.set_settings({"enabled": True, "consent": True, "provider": p["id"]})
        providers.save({"id": p["id"], "baseUrl": url + "/changed"})
        self.assertFalse(self.app.settings()["enabled"])
