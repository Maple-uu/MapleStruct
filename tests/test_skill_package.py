"""Phase 07: skill format, package contents, install / verify / update / uninstall, standalone run from an installed
copy, path portability, runtime configuration precedence, preference isolation, privacy of shared output, release
scan (positive and negative), network default, agent-friendly feedback commands.

Everything runs in temporary folders with MAPLESTRUCT_CONFIG_HOME / MAPLESTRUCT_DATA_DIR pointed there and test-class data; nothing
touches the real user configuration, data folder, home folder or any host (Claude Code / Codex) settings. Real host
invocation is not tested here (see evals/results/phase07/HOST_SMOKE.md).
"""
import contextlib
import hashlib
import io
import json
import re
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tools")]
import package_skill  # noqa: E402
import release_check  # noqa: E402
from maplestruct import config, previews, templates as T  # noqa: E402

PKG_TMP = None
PKG = None


def setUpModule():
    global PKG_TMP, PKG
    PKG_TMP = tempfile.mkdtemp(prefix="ade pkg ")
    PKG = package_skill.build(pathlib.Path(PKG_TMP), "unit-test")


def tearDownModule():
    shutil.rmtree(PKG_TMP, ignore_errors=True)


def run(cmd, env_extra=None, cwd=None, inp=None):
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONDONTWRITEBYTECODE="1")
    env.update(env_extra or {})
    r = subprocess.run([sys.executable, *map(str, cmd)], capture_output=True, text=True, encoding="utf-8", env=env,
                       cwd=cwd, input=inp, timeout=600)
    try:
        out = json.loads(r.stdout) if r.stdout.strip().startswith(("{", "[")) else r.stdout
    except ValueError:
        out = r.stdout
    return r.returncode, out, r.stderr


class Sandbox:
    """A temporary 'machine': home, config, data, project folder (with a space in the path)."""

    def __init__(self):
        self.root = pathlib.Path(tempfile.mkdtemp(prefix="ade sb "))
        self.home, self.project = self.root / "home", self.root / "my project"
        self.home.mkdir(); self.project.mkdir()
        self.env = {"MAPLESTRUCT_CONFIG_HOME": str(self.root / "cfg"), "MAPLESTRUCT_DATA_DIR": str(self.root / "data"),
                    "MAPLESTRUCT_PROFILE_DATA_CLASS": "test", "MAPLESTRUCT_PROJECT_DIR": str(self.project)}

    def manager(self, *args, pkg=None):
        return run([(pkg or PKG) / "maplestruct/scripts/skill_manager.py", *args], self.env)

    def close(self):
        shutil.rmtree(self.root, ignore_errors=True)


def files_of(root):
    return sorted(p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file())


def rebuild_manifest(pkg, version):
    man = json.loads((pkg / "maplestruct/MANIFEST.json").read_text(encoding="utf-8"))
    man["version"] = version
    man["files"] = {rel: {"sha256": hashlib.sha256((pkg / "maplestruct" / rel).read_bytes()).hexdigest(),
                          "size": (pkg / "maplestruct" / rel).stat().st_size}
                    for rel in files_of(pkg / "maplestruct") if rel != "MANIFEST.json"}
    (pkg / "maplestruct/MANIFEST.json").write_text(json.dumps(man, indent=1), encoding="utf-8")


class SkillFormat(unittest.TestCase):
    def test_front_matter_follows_agent_skills_spec(self):
        text = (PKG / "maplestruct/SKILL.md").read_text(encoding="utf-8")
        fm, body = release_check.front_matter(text)
        self.assertEqual(fm["name"], "maplestruct")
        self.assertLessEqual(len(fm["description"]), 1024)
        self.assertGreater(len(fm["description"]), 200)            # says what it does and when to use it
        self.assertLessEqual(len(fm["compatibility"]), 500)
        self.assertEqual(fm["metadata"]["version"], package_skill.__version__)
        self.assertEqual(fm["license"], "Apache-2.0")                 # SPDX identifier
        self.assertLess(len(body.splitlines()), 500)
        for field in fm:                                            # portable fields only (both hosts)
            self.assertIn(field, {"name", "description", "license", "compatibility", "metadata", "allowed-tools"})

    def test_skill_covers_required_topics_and_links_resolve(self):
        body = (ROOT / "skill/maplestruct/SKILL.md").read_text(encoding="utf-8")
        for topic in ("MapleStruct start", "Gallery", "Studio", "session propose", "feedback note", "--yes", "existing-app.md",
                      "evaluate run", "network", "doctor", "share", "exit 3", "exit 4", "exit 5", "declines"):
            self.assertIn(topic, body)
        self.assertEqual(release_check.check(PKG)["checks"]["skill-format"]["status"], "Passed")
        dev_only = ("PROGRESS.md", "DECISIONS.md", "evals/", "Phase 0", "freeze.py", "AGENTS.md")
        for f in [PKG / "maplestruct/SKILL.md", *sorted((PKG / "maplestruct/references").glob("*.md"))]:
            t = f.read_text(encoding="utf-8")
            for marker in dev_only:                                 # developer instructions stay in the repository
                self.assertNotIn(marker, t, f"{f.name} mentions {marker}")

    def test_documented_commands_exist(self):
        """Every `MapleStruct <command> <sub>` mentioned in SKILL.md and references parses with the real CLI."""
        import re
        from maplestruct import cli
        texts = [(ROOT / "skill/maplestruct/SKILL.md").read_text(encoding="utf-8")] + \
                [p.read_text(encoding="utf-8") for p in (ROOT / "skill/maplestruct/references").glob("*.md")]
        seen = set()
        for t in texts:
            for m in re.finditer(r"`MapleStruct ([a-z-]+)(?: ([a-z-]+))?", t):
                seen.add((m.group(1), m.group(2)))
        self.assertGreater(len(seen), 25)
        for cmd, sub in sorted(seen, key=str):
            argv = [cmd] + ([sub] if sub else []) + ["-h"]
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as cm:
                    cli.main(argv)
            if sub and cm.exception.code != 0:                      # `sub` may be a positional argument, not a subcommand
                with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                    with self.assertRaises(SystemExit) as cm:
                        cli.main([cmd, "-h"])
            self.assertEqual(cm.exception.code, 0, f"MapleStruct {cmd} {sub or ''}")


class PackageContents(unittest.TestCase):
    def test_release_check_passes(self):
        r = release_check.check(PKG)
        self.assertEqual(r["status"], "Passed", json.dumps({k: v for k, v in r["checks"].items() if v["count"]}, indent=1))

    def test_only_runtime_files_are_shipped(self):
        rels = files_of(PKG)
        for bad in ("tests/", "evals/", "examples/", "screenshots", "benchmark", "node_modules", "__pycache__",
                    ".ade-data", "third_party", "src/ade/", "design-session", "state.js", ".png", "PROGRESS", "DECISIONS"):
            self.assertFalse([r for r in rels if bad in r], bad)
        for need in ("maplestruct/SKILL.md", "maplestruct/scripts/maplestruct.py", "maplestruct/scripts/skill_manager.py", "maplestruct/src/maplestruct/cli.py",
                     "maplestruct/src/maplestruct/registry/design-params.json", "maplestruct/assets/starter/site/index.html",
                     "maplestruct/assets/starter/studio/engine.js", "maplestruct/tools/js/package-lock.json", "maplestruct/THIRD_PARTY_NOTICES.md",
                     "maplestruct/LICENSE", "maplestruct/NOTICE", "maplestruct/USER_GUIDE.md", "install.ps1", "install.sh", "README.md"):
            self.assertIn(need, rels)
        self.assertEqual(len(list((PKG / "maplestruct/templates").glob("*.json"))), len(list((ROOT / "templates").glob("*.json"))))
        # 0.13: the CSV/XLSX reader, component contract, app spec and workflow engine are runtime code (≈2.07 MB in all)
        self.assertLess(sum((PKG / r).stat().st_size for r in rels), 2_500_000)

    def test_release_check_detects_problems(self):
        with tempfile.TemporaryDirectory() as td:
            bad = pathlib.Path(td) / "maplestruct-skill-x"
            shutil.copytree(PKG, bad)
            (bad / "maplestruct/notes.md").write_text("see D:\\Work\\private\\x and /home/someone/x; mail a.person@corp.io\n"
                                              "-----BEGIN RSA PRIVATE KEY-----\n", encoding="utf-8")
            (bad / "maplestruct/test.key").write_text("k", encoding="utf-8")
            (bad / "maplestruct/store.json").write_text(json.dumps({"schema": "ade.feedback-store/1", "dataClass": "real", "events": []}),
                                                encoding="utf-8")
            (bad / "maplestruct/g.html").write_text('<meta name="ade-personal" content="profile">', encoding="utf-8")
            (bad / "maplestruct/src/maplestruct/cli.py").write_text("tampered", encoding="utf-8")
            r = release_check.check(bad)
            self.assertEqual(r["status"], "Failed")
            for k in ("manifest", "local-paths", "emails", "secrets", "forbidden-files", "personal-data"):
                self.assertEqual(r["checks"][k]["status"], "Failed", k)
            self.assertEqual(r["checks"]["local-paths"]["count"], 2)

    def test_repository_examples_contain_no_real_preferences(self):
        """Examples, evidence and the skill source hold synthetic/test data only; no personal Gallery is committed."""
        hits = []
        for base in ("examples", "skill", "templates", "evals/results", "research"):
            for p in (ROOT / base).rglob("*"):
                if p.suffix == ".json" and p.is_file():
                    t = p.read_text(encoding="utf-8", errors="replace")
                    if '"ade.feedback-store/1"' in t and '"dataClass": "real"' in t:
                        hits.append(str(p))
                elif p.suffix == ".html" and p.is_file() and 'name="ade-personal"' in p.read_text(encoding="utf-8", errors="replace"):
                    hits.append(str(p))
        self.assertEqual(hits, [])


class Lifecycle(unittest.TestCase):
    def setUp(self):
        self.sb = Sandbox()

    def tearDown(self):
        self.sb.close()

    def test_project_install_both_hosts_and_verify(self):
        code, out, _ = self.sb.manager("install", "--host", "both", "--scope", "project", "--project", self.sb.project)
        self.assertEqual(code, 0, out)
        for d in (".claude/skills/maplestruct", ".agents/skills/maplestruct"):
            self.assertTrue((self.sb.project / d / "SKILL.md").is_file())
            self.assertFalse(list((self.sb.project / d.split("/")[0]).glob(".maplestruct-staging-*")))
        code, out, _ = self.sb.manager("verify", "--host", "codex", "--scope", "project", "--project", self.sb.project)
        self.assertEqual((code, out["ok"]), (0, True))
        code, out, _ = self.sb.manager("status", "--project", self.sb.project, "--home", self.sb.home)
        self.assertEqual({(i["host"], i["scope"]): i["installed"] for i in out["installations"]},
                         {("claude", "project"): True, ("codex", "project"): True, ("claude", "user"): False, ("codex", "user"): False})
        code, out, _ = self.sb.manager("install", "--host", "claude", "--scope", "project", "--project", self.sb.project)
        self.assertEqual(code, 2); self.assertIn("use `update`", out["refused"])

    def test_never_overwrites_another_skill(self):
        other = self.sb.project / ".claude/skills/maplestruct"
        other.mkdir(parents=True)
        (other / "SKILL.md").write_text("---\nname: maplestruct\ndescription: someone else's skill\n---\n", encoding="utf-8")
        before = (other / "SKILL.md").read_bytes()
        code, out, _ = self.sb.manager("install", "--host", "claude", "--scope", "project", "--project", self.sb.project)
        self.assertEqual(code, 2); self.assertIn("not a MapleStruct installation", out["refused"])
        self.assertEqual((other / "SKILL.md").read_bytes(), before)
        code, out, _ = self.sb.manager("uninstall", "--host", "claude", "--scope", "project", "--project", self.sb.project)
        self.assertEqual(code, 2); self.assertTrue((other / "SKILL.md").exists())
        neighbour = self.sb.project / ".claude/skills/other-skill/SKILL.md"
        neighbour.parent.mkdir(parents=True); neighbour.write_text("x", encoding="utf-8")
        shutil.rmtree(other)
        self.assertEqual(self.sb.manager("install", "--host", "claude", "--scope", "project", "--project", self.sb.project)[0], 0)
        self.assertEqual(self.sb.manager("uninstall", "--host", "claude", "--scope", "project", "--project", self.sb.project)[0], 0)
        self.assertEqual(neighbour.read_text(encoding="utf-8"), "x")

    def test_user_scope_needs_explicit_yes(self):
        # Without --home this would target the real home; the refusal happens before any file access.
        code, out, _ = self.sb.manager("install", "--host", "claude", "--scope", "user")
        self.assertEqual(code, 2); self.assertIn("--yes", out["refused"])
        code, out, _ = self.sb.manager("install", "--host", "codex", "--scope", "user", "--home", self.sb.home)
        self.assertEqual(code, 0, out)
        self.assertTrue((self.sb.home / ".agents/skills/maplestruct/SKILL.md").is_file())

    def test_tampered_package_is_refused(self):
        with tempfile.TemporaryDirectory() as td:
            pkg = pathlib.Path(td) / "pkg"
            shutil.copytree(PKG, pkg)
            (pkg / "maplestruct/src/maplestruct/config.py").write_text("print('x')", encoding="utf-8")
            code, out, _ = self.sb.manager("install", "--host", "claude", "--scope", "project", "--project", self.sb.project, pkg=pkg)
            self.assertEqual(code, 2); self.assertIn("differs from its MANIFEST", out["refused"])
            self.assertFalse((self.sb.project / ".claude/skills/maplestruct").exists())

    def test_update_and_uninstall_keep_user_work_and_data(self):
        args = ("--host", "claude", "--scope", "project", "--project", self.sb.project)
        self.assertEqual(self.sb.manager("install", *args)[0], 0)
        inst = self.sb.project / ".claude/skills/maplestruct"
        code, out, _ = self.sb.manager("update", *args)
        self.assertEqual(out["changed"], False)
        with tempfile.TemporaryDirectory() as td:                    # a newer package
            new = pathlib.Path(td) / "new"
            shutil.copytree(PKG, new)
            with open(new / "maplestruct/references/workflow.md", "a", encoding="utf-8") as f:
                f.write("\nUpdated.\n")
            newer = package_skill.__version__.rsplit(".", 1)[0] + "." + str(int(package_skill.__version__.rsplit(".", 1)[1]) + 1)
            rebuild_manifest(new, newer)
            (inst / "references/workflow.md").write_text("my edit", encoding="utf-8")
            code, out, _ = self.sb.manager("update", *args, pkg=new)
            self.assertEqual(code, 2); self.assertIn("references/workflow.md", out["refused"])
            self.assertEqual((inst / "references/workflow.md").read_text(encoding="utf-8"), "my edit")
            code, out, _ = self.sb.manager("update", *args, "--force", pkg=new)
            self.assertEqual((code, out["to"]), (0, newer), out)
            self.assertTrue((inst / "references/workflow.md").read_text(encoding="utf-8").endswith("Updated.\n"))
            self.assertFalse(list((self.sb.project / ".claude").glob(".maplestruct-backup-*")))
            code, out, _ = self.sb.manager("update", *args)            # older package → refused
            self.assertEqual(code, 2); self.assertIn("older", out["refused"])
        # user data + a design workspace + an added file
        data = pathlib.Path(self.sb.env["MAPLESTRUCT_DATA_DIR"]) / "profiles"
        data.mkdir(parents=True); (data / "local.json").write_text("{}", encoding="utf-8")
        ws = self.sb.project / "maplestruct-design"; ws.mkdir(); (ws / "keep.txt").write_text("design", encoding="utf-8")
        (inst / "my-notes.md").write_text("mine", encoding="utf-8")
        code, out, _ = self.sb.manager("uninstall", *args, "--purge-data")
        self.assertEqual(code, 2); self.assertIn("--confirm", out["refused"])
        code, out, _ = self.sb.manager("uninstall", *args)
        self.assertEqual(code, 0, out)
        self.assertEqual(out["keptModifiedOrAdded"], ["my-notes.md"])
        self.assertEqual(files_of(inst), [".maplestruct-install.json", "my-notes.md"])
        self.assertTrue((data / "local.json").exists()); self.assertTrue((ws / "keep.txt").exists())
        (inst / "my-notes.md").unlink(); (inst / ".maplestruct-install.json").unlink(); inst.rmdir()
        self.assertEqual(self.sb.manager("install", *args)[0], 0)
        code, out, _ = self.sb.manager("uninstall", *args, "--purge-data", "--confirm")
        self.assertEqual(code, 0, out)
        self.assertFalse(inst.exists()); self.assertFalse(data.exists()); self.assertTrue((ws / "keep.txt").exists())

    def test_symlinked_skills_folder_is_refused(self):
        real = self.sb.root / "elsewhere"; real.mkdir()
        (self.sb.project / ".claude").mkdir()
        try:
            os.symlink(real, self.sb.project / ".claude/skills", target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("creating symlinks needs a privilege this account does not have")
        code, out, _ = self.sb.manager("install", "--host", "claude", "--scope", "project", "--project", self.sb.project)
        self.assertEqual(code, 2); self.assertIn("symbolic link", out["refused"])
        self.assertEqual(list(real.iterdir()), [])


class StandaloneRun(unittest.TestCase):
    """The installed copy works outside the repository, from a path with spaces, and stays verifiable."""

    @classmethod
    def setUpClass(cls):
        cls.sb = Sandbox()
        code, out, _ = cls.sb.manager("install", "--host", "codex", "--scope", "project", "--project", cls.sb.project)
        assert code == 0, out
        cls.ade = cls.sb.project / ".agents/skills/maplestruct/scripts/maplestruct.py"

    @classmethod
    def tearDownClass(cls):
        cls.sb.close()

    def ade_run(self, *args, inp=None, env=None):
        return run([self.ade, "design", *args], dict(self.sb.env, **(env or {})), cwd=self.sb.project, inp=inp)

    def test_full_flow_from_installed_copy(self):
        code, out, err = self.ade_run("start", "maplestruct-design", "--name", "Grant Desk", "--org", "lab", "--modules",
                                      "dashboard,data-table,form", "--purpose", "finance,reporting", "--audience", "staff",
                                      "--count", "3", "--no-shots")
        self.assertEqual(code, 0, err)
        ws = self.sb.project / "maplestruct-design"
        self.assertEqual(out["candidates"][0]["rank"], 1)
        self.assertEqual(len(out["candidates"]), 3)
        session = ws / "design-session"
        for f in ("design/brief.json", "templates", "site/index.html", "studio/index.html", "studio/state.js", "gallery/index.html"):
            self.assertTrue((ws / f).exists(), f)
        sj = (session / "session.json").read_text(encoding="utf-8")
        self.assertNotIn(str(self.sb.root), sj); self.assertNotIn(str(ROOT), sj)      # portable: relative paths only
        first = out["candidates"][0]["candidateId"]
        self.assertEqual(self.ade_run("session", "select", session, first)[0], 0)
        code, out, err = self.ade_run("session", "accept", session, "--by", "unit-test", "--unconfirmed")
        self.assertEqual(code, 0, err)
        self.assertTrue((ws / "design-system/tokens.css").is_file())
        # the whole workspace can move
        moved = self.sb.root / "moved ws"
        shutil.move(str(ws), moved)
        code, out, err = self.ade_run("session", "propose", moved / "design-session", "--set", "page:orders.table=zebra")
        self.assertEqual(code, 0, err)
        # preference noted for this project, then a share copy without personal data
        code, out, err = self.ade_run("feedback", "note", "--param", "density", "--value", "compact", "--scope", "project",
                                      "--session", moved / "design-session", "--yes")
        self.assertEqual(code, 0, err)
        code, out, err = self.ade_run("session", "recommend", moved / "design-session", "--profile", "default")
        self.assertEqual(code, 0, err)
        share = self.sb.root / "share"
        code, out, err = self.ade_run("session", "share", moved / "design-session", share)
        self.assertEqual(code, 0, err)
        gal = (moved / "gallery/index.html").read_text(encoding="utf-8")
        self.assertIn('name="ade-personal"', gal)                       # the private Gallery is marked …
        rc = release_check.check(share, "share")
        self.assertEqual(rc["status"], "Passed", json.dumps({k: v for k, v in rc["checks"].items() if v["count"]}))
        shared = (share / "gallery/index.html").read_text(encoding="utf-8")
        self.assertNotIn('name="ade-personal"', shared)                 # … the shared copy has no personal data
        self.assertNotIn("Why recommended for you", shared)
        # nothing was written into the installed skill
        code, out, _ = self.sb.manager("verify", "--host", "codex", "--scope", "project", "--project", self.sb.project)
        self.assertEqual((out["ok"], out["extra"], out["modified"]), (True, [], []))

    def test_non_ascii_product_name(self):
        """Found by the Claude Code smoke test: a Chinese name must not make `start` fail."""
        from maplestruct import runtime_cli as R
        self.assertEqual(R._slug("实验室采购管理后台", "maplestruct-design"), "maplestruct-design")
        self.assertTrue(R._slug("实验室采购管理后台").startswith("project-"))
        self.assertEqual(R._slug("Lab 采购 Desk"), "lab-desk")
        code, out, err = self.ade_run("start", "中文工作区", "--name", "实验室采购管理后台", "--modules", "dashboard",
                                      "--count", "3", "--no-shots")
        self.assertEqual(code, 0, (out, err))
        brief = json.loads((self.sb.project / "中文工作区/design/brief.json").read_text(encoding="utf-8"))
        self.assertEqual(brief["project"]["name"], "实验室采购管理后台")
        ctx = json.loads((self.sb.project / "中文工作区/design-session/session.json").read_text(encoding="utf-8"))["context"]
        self.assertEqual(ctx["project"], "project-" + __import__("hashlib").sha1("实验室采购管理后台".encode()).hexdigest()[:8])

    def test_previews_are_not_contaminated_by_approved_page_overrides(self):
        """Found in the Codex smoke test: approved [data-page] overrides in tokens.css used to leak into every
        candidate/version preview (more specific than the preview's :root). Real browser check."""
        from maplestruct import capture
        mods = ROOT / "tools/js/node_modules"
        if not (capture.find_node() and capture.find_browser() and (mods / "playwright-core").is_dir()):
            self.skipTest("needs Node.js, a browser and tools/js/node_modules")
        ws = self.sb.root / "layering"
        code, out, err = self.ade_run("start", ws, "--name", "Layering", "--modules", "dashboard,data-table", "--count", "3", "--no-shots")
        self.assertEqual(code, 0, err)
        sess = ws / "design-session"
        plain = next(c["candidateId"] for c in out["candidates"]
                     if "--ade-table-stripe: transparent" in (sess / f"preview/candidate-{c['candidateId']}.css").read_text(encoding="utf-8"))
        for args in (("session", "select", sess, plain), ("session", "accept", sess, "--by", "t", "--unconfirmed"),
                     ("session", "propose", sess, "--set", "page:orders.table=zebra"), ("session", "accept", sess, "--by", "t", "--unconfirmed")):
            self.assertEqual(self.ade_run(*args)[0], 0, args)
        script = self.sb.root / "layering.mjs"
        script.write_text("""import { createRequire } from "node:module";
const require = createRequire(process.argv[2] + "/"); const { chromium } = require("playwright-core");
const b = await chromium.launch({ executablePath: process.argv[4], headless: true }); const out = {};
for (const q of process.argv.slice(5)) { const p = await b.newPage(); await p.goto(process.argv[3] + q + "#/orders");
  await p.waitForTimeout(800); out[q] = await p.evaluate(() => getComputedStyle(document.querySelector("[data-page]")).getPropertyValue("--ade-table-stripe").trim()); await p.close(); }
console.log(JSON.stringify(out)); await b.close();""", encoding="utf-8")
        url = (ws / "site/index.html").resolve().as_uri()
        r = subprocess.run([capture.find_node(), str(script), str(mods), url, capture.find_browser(), "?x=1", "?version=v1", f"?candidate={plain}"],
                           capture_output=True, text=True, encoding="utf-8", timeout=180)
        got = json.loads(r.stdout)
        self.assertNotEqual(got["?x=1"], "transparent")              # approved v2: zebra on orders
        self.assertEqual(got["?version=v1"], "transparent")           # v1 preview: no leak
        self.assertEqual(got[f"?candidate={plain}"], "transparent")   # candidate preview: no leak

    def test_network_is_off_by_default(self):
        code, out, err = self.ade_run("capture", self.sb.root / "cap", "https://example.org/")
        self.assertEqual(code, 5, out)
        self.assertFalse((self.sb.root / "cap").exists())

    def test_missing_optional_tools_are_reported_not_fatal(self):
        code, out, err = self.ade_run("doctor", env={"MAPLESTRUCT_BROWSER": str(self.sb.root / "no-browser.exe")})
        self.assertEqual(code, 0, err)
        tools = {c["check"]: c["status"] for c in out["checks"]}
        self.assertEqual(tools["python>=3.10"], "Passed")
        self.assertIn(tools["tools/js dependencies"], ("Skipped", "Passed"))

    def test_business_module_absent_is_graceful(self):
        code, out, err = run([self.ade, "business", "-h"], self.sb.env)
        self.assertNotEqual(code, 0)
        self.assertIn("not part of this installation", err)
        self.assertNotIn("Traceback", err)


class Configuration(unittest.TestCase):
    def setUp(self):
        self.td = pathlib.Path(tempfile.mkdtemp(prefix="ade cfg "))
        self.proj = self.td / "proj"; (self.proj / ".maplestruct").mkdir(parents=True)
        self.env = {"MAPLESTRUCT_CONFIG_HOME": str(self.td / "cfg")}

    def tearDown(self):
        shutil.rmtree(self.td, ignore_errors=True)

    def test_precedence_and_sources(self):
        config.set_user("preferenceWeight", "0.3", self.env)
        config.set_user("profile", "alex", self.env)
        r = config.resolve(self.proj, env=self.env)
        self.assertEqual((r["values"]["preferenceWeight"], r["sources"]["preferenceWeight"]), (0.3, "user-config"))
        (self.proj / ".maplestruct/config.json").write_text(json.dumps({"preferenceWeight": 0.1, "org": "lab"}), encoding="utf-8")
        r = config.resolve(self.proj, env=self.env)
        self.assertEqual((r["values"]["preferenceWeight"], r["sources"]["preferenceWeight"]), (0.1, "project-config"))
        r = config.resolve(self.proj, env=dict(self.env, MAPLESTRUCT_PREFERENCE_WEIGHT="0.05"))
        self.assertEqual((r["values"]["preferenceWeight"], r["sources"]["preferenceWeight"]), (0.05, "env:MAPLESTRUCT_PREFERENCE_WEIGHT"))
        r = config.resolve(self.proj, cli={"preferenceWeight": "0"}, env=dict(self.env, MAPLESTRUCT_PREFERENCE_WEIGHT="0.05"))
        self.assertEqual((r["values"]["preferenceWeight"], r["sources"]["preferenceWeight"]), (0.0, "cli"))
        self.assertEqual((r["values"]["profile"], r["values"]["org"]), ("alex", "lab"))

    def test_untrusted_project_config_cannot_redirect_user_data(self):
        evil = {"dataDir": "C:/somewhere", "network": "guarded", "node": "evil.exe", "profile": "victim",
                "workspace": "../../outside"}
        (self.proj / ".maplestruct/config.json").write_text(json.dumps({k: v for k, v in evil.items() if k != "workspace"}), encoding="utf-8")
        r = config.resolve(self.proj, env=self.env)
        self.assertEqual(r["values"]["network"], "off")
        self.assertNotEqual(r["values"]["dataDir"], "C:/somewhere")
        self.assertEqual(r["values"]["profile"], "local")
        self.assertEqual(sorted(i["key"] for i in r["ignored"]), ["dataDir", "network", "node", "profile"])
        (self.proj / ".maplestruct/config.json").write_text(json.dumps({"workspace": "../../outside"}), encoding="utf-8")
        with self.assertRaises(config.ConfigError):
            config.resolve(self.proj, env=self.env)

    def test_invalid_values_are_rejected(self):
        for key, bad in (("preferenceWeight", "0.9"), ("preferenceWeight", "high"), ("profile", "../x"),
                         ("network", "open"), ("profileDataClass", "mine")):
            with self.assertRaises(config.ConfigError, msg=f"{key}={bad}"):
                config.resolve(self.proj, cli={key: bad}, env=self.env)
        code, out, err = run([ROOT / "scripts/maplestruct.py", "design", "--config-set", "preferenceWeight=2", "version"], self.env)
        self.assertEqual(code, 2)

    def test_defaults_are_portable(self):
        d = config.defaults(env={"LOCALAPPDATA": "X:/la", "APPDATA": "X:/ad"}) if os.name == "nt" else config.defaults(env={"HOME": "/h"})
        text = json.dumps(d)
        self.assertNotIn(str(ROOT), text); self.assertNotIn(ROOT.name, text)
        self.assertEqual(d["network"], "off")
        self.assertEqual(d["preferenceWeight"], 0.2)
        src = "\n".join(p.read_text(encoding="utf-8") for p in (ROOT / "src/maplestruct").glob("*.py"))
        # no absolute path of a particular machine (a drive letter folder such as C:\\Users\\… or a WSL mount /mnt/x/)
        self.assertIsNone(re.search(r"[A-Za-z]:\\{1,2}(Users|AI|VS Code)\\|/mnt/[a-z]/", src))

    def test_preference_weight_default_is_unchanged_and_validated(self):
        self.assertEqual(T.weights(), T.WEIGHTS)
        self.assertEqual(T.weights(0.2), T.WEIGHTS)
        w = T.weights(0.4)
        self.assertAlmostEqual(sum(w.values()), 1.0)
        self.assertAlmostEqual(w["purpose"] / w["modules"], T.WEIGHTS["purpose"] / T.WEIGHTS["modules"])
        for bad in (-0.1, 0.51, True, "x", float("nan")):
            with self.assertRaises(ValueError):
                T.check_pref_weight(bad)
        self.assertEqual(T.weights(0)["prefs"], 0)


class FeedbackForAgents(unittest.TestCase):
    def setUp(self):
        self.td = pathlib.Path(tempfile.mkdtemp(prefix="ade fb "))
        self.env = {"MAPLESTRUCT_CONFIG_HOME": str(self.td / "cfg"), "MAPLESTRUCT_DATA_DIR": str(self.td / "data"),
                    "MAPLESTRUCT_PROFILE_DATA_CLASS": "synthetic", "MAPLESTRUCT_PROJECT_DIR": str(self.td)}
        self.store = self.td / "data/profiles/local.json"

    def tearDown(self):
        shutil.rmtree(self.td, ignore_errors=True)

    def ade(self, *args, inp=None, env=None):
        return run([ROOT / "scripts/maplestruct.py", "design", *args], dict(self.env, **(env or {})), inp=inp)

    def test_note_previews_then_saves_only_with_yes(self):
        base = ("feedback", "note", "--param", "density", "--value", "compact", "--scope", "project", "--org", "lab",
                "--project", "p1", "--reason", "我更喜欢紧凑的表格")
        code, out, err = self.ade(*base)
        self.assertEqual(code, 0, err)
        self.assertFalse(out["saved"]); self.assertFalse(self.store.exists())
        self.assertIn("compact", out["preview"])
        code, out, err = self.ade(*base, "--yes")
        self.assertTrue(out["saved"]); self.assertTrue(self.store.exists())
        st = json.loads(self.store.read_text(encoding="utf-8"))
        self.assertEqual(st["dataClass"], "synthetic")
        self.assertEqual(st["events"][0]["source"], "user")
        code, out, err = self.ade("profile", "show", "--org", "lab", "--project", "p1")
        self.assertEqual(out["effective"]["values"]["density"]["value"], "compact")
        for org, proj in (("lab", "p2"), ("other", "p1")):           # isolation by project and organisation
            code, out, err = self.ade("profile", "show", "--org", org, "--project", proj)
            self.assertEqual(out["effective"]["values"], {}, (org, proj))
        code, out, err = self.ade("profile", "show", "--org", "lab", "--project", "p1", env={"MAPLESTRUCT_PROFILE": "someone-else"})
        self.assertEqual(out.get("exists"), False)                   # isolation by profile
        code, out, err = self.ade("profile", "revoke", "default", "--event", "F-00001")
        self.assertEqual(code, 0, err)
        code, out, err = self.ade("profile", "show", "--org", "lab", "--project", "p1")
        self.assertEqual(out["effective"]["values"], {})

    def test_note_rejects_bad_input(self):
        for args in (("--param", "density", "--value", "huge", "--scope", "user"),
                     ("--param", "nope", "--value", "x", "--scope", "user"),
                     ("--param", "density", "--value", "compact", "--scope", "project"),
                     ("--param", "density", "--value", "compact", "--scope", "galaxy")):
            code, out, err = self.ade("feedback", "note", *args, "--yes")
            self.assertEqual(code, 2, args)
        self.assertFalse(self.store.exists())

    def test_pasted_draft_dry_run_then_add_from_stdin(self):
        draft = json.dumps([{"type": "preference-stated", "subject": {"user": "local"}, "appliesTo": "user",
                             "param": "radius", "value": "small", "polarity": "like", "source": "user",
                             "explicit": True, "persistence": "long-term"}])
        code, out, err = self.ade("feedback", "add", "default", "-", "--dry-run", inp=draft)
        self.assertEqual(code, 0, err)
        self.assertFalse(out["saved"]); self.assertEqual(len(out["wouldRecord"]), 1); self.assertFalse(self.store.exists())
        code, out, err = self.ade("feedback", "add", "default", "-", inp=draft)
        self.assertEqual(code, 0, err)
        self.assertEqual(len(json.loads(self.store.read_text(encoding="utf-8"))["events"]), 1)

    def test_params_catalog(self):
        code, out, err = self.ade("feedback", "params")
        names = {p["param"]: p for p in out["params"]}
        self.assertIn("compact", names["density"]["values"])
        self.assertFalse(names["layout"]["pageOrComponentScope"])
        self.assertIn("orders", out["pages"])

    def test_pages_do_not_write_or_execute(self):
        g = previews.GALLERY_JS if hasattr(previews, "GALLERY_JS") else ""
        studio = (ROOT / "examples/admin-demo/studio/studio.js").read_text(encoding="utf-8")
        for src in (g, studio):
            for forbidden in ("fetch(", "XMLHttpRequest", "WebSocket", "eval(", "new Function", "showSaveFilePicker"):
                self.assertNotIn(forbidden, src)
        self.assertIn("Copy for your agent", studio)
        self.assertIn("fb-copy", g)


if __name__ == "__main__":
    unittest.main()
