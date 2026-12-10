"""Phase 08.2 (D-107): any model can be connected — Claude Code, Codex, OpenAI-compatible APIs (incl. local models) and the
Anthropic API. Every service here is a local stand-in (tests/fixtures): no network, no account, no cost."""
from __future__ import annotations

import json
import os
import pathlib
import sys
import tempfile
import time
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests" / "fixtures"))
TMP_ENV = tempfile.mkdtemp(prefix="ade-aip-env-")
os.environ["MAPLESTRUCT_CONFIG_HOME"] = str(pathlib.Path(TMP_ENV) / "cfg")
os.environ["MAPLESTRUCT_DATA_DIR"] = str(pathlib.Path(TMP_ENV) / "data")
from maplestruct import ai_assist as AI, ai_providers as AP, site as SITE  # noqa: E402
import fake_model_server as FMS  # noqa: E402

FAKE_CODEX = str(ROOT / "tests" / "fixtures" / "fake_codex_cli.py")


def doc():
    d = SITE.blank_site("zh")
    SITE.add_page(d, "dashboard", "总览")
    return d


class Isolated(unittest.TestCase):
    def setUp(self):
        self.cfg = tempfile.mkdtemp(prefix="ade-aip-cfg-")
        self.env = mock.patch.dict(os.environ, {"MAPLESTRUCT_CONFIG_HOME": self.cfg, "MAPLESTRUCT_CODEX_CLI": FAKE_CODEX})
        self.env.start()
        self.addCleanup(self.env.stop)
        AP._CACHE.clear()
        self.srv, self.url = FMS.start()
        self.addCleanup(self.srv.server_close)
        self.addCleanup(self.srv.shutdown)


class Addresses(unittest.TestCase):
    def test_only_https_except_this_computer_and_the_lan(self):
        self.assertEqual(AP.check_base_url("https://api.deepseek.com/v1/"), "https://api.deepseek.com/v1")
        AP.check_base_url("http://127.0.0.1:11434/v1")
        AP.check_base_url("http://localhost:1234/v1")
        AP.check_base_url("http://192.168.1.20:11434/v1")
        for bad in ("http://api.openai.com/v1", "https://user:pw@api.openai.com/v1", "https://x.com/v1?k=1", "ftp://x.com", "file:///c:/x",
                    "javascript:alert(1)", ""):
            with self.assertRaises(AP.ProviderError, msg=bad):
                AP.check_base_url(bad)

    def test_presets_cover_major_services_and_local_models(self):
        ids = {p["id"] for p in AP.PRESETS}
        self.assertTrue({"openai", "anthropic", "deepseek", "qwen", "kimi", "glm", "gemini", "openrouter", "ollama", "lmstudio", "custom"} <= ids)
        for p in AP.PRESETS:
            if p["baseUrl"]:
                AP.check_base_url(p["baseUrl"])


class Proxy(unittest.TestCase):
    def test_clis_use_the_system_proxy_when_none_is_set(self):
        with mock.patch.object(AP.urllib.request, "getproxies", return_value={"http": "localhost:15236", "https": "localhost:15236"}):
            env, how = AP.with_system_proxy({"PATH": "p"})
            self.assertEqual((env["HTTPS_PROXY"], how), ("http://localhost:15236", "system"))
            self.assertIn("127.0.0.1", env["NO_PROXY"])
            env2, how2 = AP.with_system_proxy({"PATH": "p", "HTTPS_PROXY": "http://corp:8080"})
            self.assertEqual((env2["HTTPS_PROXY"], how2), ("http://corp:8080", "env"))
        with mock.patch.object(AP.urllib.request, "getproxies", return_value={}):
            self.assertEqual(AP.with_system_proxy({"PATH": "p"}), ({"PATH": "p"}, None))

    def test_region_refusal_is_recognised(self):
        msg = "API Error: Request blocked before it reached Anthropic's API (HTTP 403) · the network this request came from isn't allowed"
        self.assertEqual(AP.classify(msg), "region")
        self.assertEqual(AI.classify(msg), "region")


class Keys(Isolated):
    def test_key_is_encrypted_write_only_and_bound_to_its_address(self):
        p = AP.save({"preset": "custom", "name": "测试服务", "baseUrl": self.url, "model": "local-test-model", "key": FMS.KEY})
        raw = pathlib.Path(self.cfg, "ai-keys.json").read_text(encoding="utf-8")
        self.assertNotIn(FMS.KEY, raw)  # encrypted (DPAPI on Windows)
        self.assertNotIn(FMS.KEY, json.dumps(p))  # never returned to the browser
        self.assertNotIn(FMS.KEY, pathlib.Path(self.cfg, "ai-providers.json").read_text(encoding="utf-8"))
        self.assertEqual(p["key"], {"source": "stored", "hint": "…" + FMS.KEY[-4:], "present": True})
        self.assertEqual(AP.key_for(AP.get(p["id"])), FMS.KEY)
        p2 = AP.save({"id": p["id"], "baseUrl": "http://127.0.0.1:9/v1"})  # another address: the key is dropped
        self.assertFalse(p2["key"]["present"])
        self.assertIsNone(AP.key_for(AP.get(p["id"])))

    def test_key_from_an_environment_variable(self):
        p = AP.save({"preset": "custom", "name": "env", "baseUrl": self.url, "model": "m", "keyEnv": "MAPLESTRUCT_TEST_MODEL_KEY"})
        with mock.patch.dict(os.environ, {"MAPLESTRUCT_TEST_MODEL_KEY": FMS.KEY}):
            self.assertEqual(AP.key_for(AP.get(p["id"])), FMS.KEY)
            self.assertTrue(AP.public(AP.get(p["id"]))["key"]["present"])
        with self.assertRaises(AP.ProviderError):
            AP.save({"preset": "custom", "name": "bad", "baseUrl": self.url, "keyEnv": "A B"})

    def test_keys_never_go_over_plain_http_to_another_machine(self):
        with self.assertRaises(AP.ProviderError):
            AP.save({"preset": "custom", "name": "lan", "baseUrl": "http://192.168.1.20:8000/v1", "model": "m", "key": "secret-key-1"})


class Http(Isolated):
    def prov(self, **kw):
        return AP.get(AP.save({"preset": "custom", "name": "测试服务", "baseUrl": self.url, "model": "local-test-model", "key": FMS.KEY, **kw})["id"])

    def prompt(self, req="改一下"):
        return AI.build_prompt(doc(), req)

    def test_openai_compatible_run_with_json_mode(self):
        r = AP.run_http(self.prov(), "local-test-model", AI.SYSTEM_PROMPT, self.prompt())
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["out"]["site"], {"name": "本地模型改的系统"})
        req = [x for x in self.srv.log if x[0] == "POST"][-1]
        self.assertEqual(req[3]["response_format"], {"type": "json_object"})
        self.assertEqual(req[3]["messages"][0]["role"], "system")
        self.assertNotIn("temperature", req[3])
        self.assertEqual(r["meta"]["tokens"]["output_tokens"], 120)

    def test_servers_without_json_mode_think_blocks_cutoffs_and_bad_keys(self):
        self.srv.reject_json_mode = True
        r = AP.run_http(self.prov(), "local-test-model", "s", self.prompt("[think] 改"))
        self.assertTrue(r["ok"], r)
        self.assertTrue(r["meta"].get("jsonModeFallback"))
        r = AP.run_http(self.prov(), "local-test-model", "s", self.prompt("[long] 改"))
        self.assertEqual(r["code"], "truncated")
        bad = AP.get(AP.save({"preset": "custom", "name": "bad key", "baseUrl": self.url, "model": "m", "key": "wrong-key-0000"})["id"])
        r = AP.run_http(bad, "m", "s", self.prompt())
        self.assertEqual(r["code"], "login")

    def test_anthropic_messages_api(self):
        p = AP.get(AP.save({"preset": "anthropic", "name": "Anthropic 测试", "baseUrl": self.url.rsplit("/v1", 1)[0], "model": "claude-sonnet-5-5",
                            "key": FMS.KEY})["id"])
        r = AP.run_http(p, "claude-sonnet-5-5", "s", self.prompt())
        self.assertTrue(r["ok"], r)
        req = [x for x in self.srv.log if x[0] == "POST"][-1]
        self.assertEqual(req[1], "/v1/messages")
        self.assertEqual(req[3]["system"], "s")
        self.assertEqual(req[3]["max_tokens"], 16000)

    def test_model_list_and_offline_local_server(self):
        r = AP.list_models(self.prov())
        self.assertEqual(r["models"], ["local-test-model", "other-model"])
        off = AP.get(AP.save({"preset": "ollama", "name": "Ollama", "baseUrl": "http://127.0.0.1:9/v1", "model": "m"})["id"])
        self.assertTrue(AP.public(off)["local"])
        self.assertEqual(AP.public(off)["cost"], "free")
        r = AP.run_http(off, "m", "s", self.prompt())
        self.assertEqual(r["code"], "offline", r)


class Codex(Isolated):
    def test_codex_runs_only_with_chatgpt_sign_in_and_no_tools(self):
        cmd = AP.codex_command("codex", "", "w", "s.json")
        for f in ("--ephemeral", "--ignore-user-config", "--ignore-rules", "--skip-git-repo-check", "--json"):
            self.assertIn(f, cmd)
        self.assertEqual(cmd[cmd.index("--sandbox") + 1], "read-only")
        for f in ("shell_tool", "unified_exec", "view_image", "browser_use", "computer_use", "apps", "plugins"):
            self.assertIn(f, cmd)
        self.assertNotIn("--dangerously-bypass-approvals-and-sandbox", cmd)
        r = AP.run_codex("", AI.build_prompt(doc(), "改一下", envelope=True))
        self.assertTrue(r["ok"], r)
        out, bad = AI.normalise(r["out"])
        self.assertIsNone(bad)
        self.assertEqual(out["site"], {"name": "本地模型改的系统"})
        r = AP.run_codex("", AI.build_prompt(doc(), "[tool] 看看磁盘", envelope=True))
        self.assertEqual(r["code"], "tools")
        AP._CACHE.clear()
        with mock.patch.dict(os.environ, {"FAKE_CODEX_LOGIN": "api-key"}):
            r = AP.run_codex("", "x")
        self.assertEqual(r["code"], "api-key")
        AP._CACHE.clear()


class Assistant(Isolated):
    def wait(self, ai, jid):
        for _ in range(300):
            v = ai.view(jid)
            if v["status"] != "running":
                return v
            time.sleep(0.1)
        self.fail("run did not finish")

    def test_any_connection_drives_the_same_assistant(self):
        ai = AI.Assistant(pathlib.Path(tempfile.mkdtemp(prefix="ade-aip-ws-")), lambda: {"themes": [], "icons": []})
        p = AP.save({"preset": "custom", "name": "测试服务", "baseUrl": self.url, "model": "local-test-model", "key": FMS.KEY})
        st = ai.set_settings({"provider": p["id"]})
        self.assertFalse(st["settings"]["enabled"])  # a new destination needs its own consent
        with self.assertRaises(AI.AIError):
            ai.start(doc(), "改一下")
        st = ai.set_settings({"provider": p["id"], "consent": True, "enabled": True, "model": "local-test-model"})
        self.assertTrue(st["settings"]["enabled"])
        self.assertIn(p["id"], [x["id"] for x in st["providers"]])
        self.assertNotIn(FMS.KEY, json.dumps(st))
        d = doc()
        v = self.wait(ai, ai.start(d, "改一下")["job"])
        self.assertEqual(v["status"], "done", v)
        r = ai.apply(v["job"], d)
        self.assertEqual(r["site"]["name"], "本地模型改的系统")
        self.assertEqual(ai.log()[-1]["provider"], "测试服务")
        st = ai.set_settings({"provider": "codex", "consent": True, "enabled": True})
        v = self.wait(ai, ai.start(d, "改一下")["job"])
        self.assertEqual(v["status"], "done", v)
        self.assertEqual(ai.apply(v["job"], d)["site"]["name"], "本地模型改的系统")

    def test_small_context_models_get_an_outline_of_other_pages(self):
        d = doc()
        other = d["pages"][0]["id"]
        big = AI.build_prompt(d, "改", page=d["pages"][1]["id"])
        small = AI.build_prompt(d, "改", page=d["pages"][1]["id"], limit=100)
        self.assertNotIn("OUTLINE_ONLY", big)
        self.assertIn("OUTLINE_ONLY", small)
        self.assertIn("SHORTENED", small)
        self.assertIn(f'"id":"{other}"', small)


if __name__ == "__main__":
    unittest.main()
