"""Runtime commands for the installed skill (Phase 07): configuration, dependency check, version, new design workspace.

  maplestruct design version
  maplestruct design config show [--project-dir DIR]        effective values and where each came from
  maplestruct design config set KEY VALUE | unset KEY       writes MapleStruct's own user config (never a host agent's settings)
  maplestruct design doctor [--project-dir DIR]             Python / Node / browser / optional tools / data directory
  maplestruct design start WORKSPACE --name NAME [--org ORG] [--project-id ID] [--modules a,b] [--purpose a,b] [--audience a,b]
                   [--brand-color #hex] [--requirement TEXT] [--count N] [--context C] [--no-profile] [--no-shots]
      → design/brief.json (+ empty preferences, bundled reference cards), preview site, Studio, design session with
        recommended candidates, screenshots (if a browser is available) and the Gallery.
"""
from __future__ import annotations

import json
import pathlib
import shutil
import sys

from . import __version__, capture, config

ROOT = pathlib.Path(__file__).resolve().parents[2]
MODULES = ("dashboard", "data-table", "form", "calendar", "data-visualization")
# Phase 08: synthetic preview content packs in site/content.js. Every candidate is previewed with the same pack, so
# no design looks better because it was shown with less data. The user's real data is never read for previews.
SCENARIOS = ("procurement", "lab", "company", "project", "analytics", "cms")
LANGS = ("en", "zh")
SCENARIO_HINTS = {"lab": ("lab", "research", "science", "experiment", "实验", "科研"),
                  "company": ("company", "invoice", "client", "consult", "agency", "small-org", "公司", "发票"),
                  "project": ("project", "task", "collaboration", "issue", "team", "项目", "协作"),
                  "analytics": ("analytics", "monitoring", "data-heavy", "pipeline", "dashboard-heavy", "分析", "数据"),
                  "cms": ("cms", "content", "editorial", "publishing", "article", "blog", "内容", "文章"),
                  "procurement": ("procurement", "purchase", "finance", "order", "采购", "财务")}


def infer_scenario(*texts) -> str:
    """Pick the preview content pack from the purpose/context words (first match in SCENARIO_HINTS order wins);
    procurement when nothing matches. Only the words the user typed are used — never project files."""
    s = " ".join(t or "" for t in texts).lower()
    for sid, words in SCENARIO_HINTS.items():
        if any(w in s for w in words):
            return sid
    return "procurement"


def write_site_config(site_dir, scenario: str, lang: str) -> pathlib.Path:
    """site/site-config.js: which content pack and language the preview site shows by default."""
    if scenario not in SCENARIOS or lang not in LANGS:
        raise ValueError(f"scenario must be one of {list(SCENARIOS)} and lang one of {list(LANGS)}")
    f = pathlib.Path(site_dir) / "site-config.js"
    f.write_text("/* Preview content selection (MapleStruct). Change with `maplestruct design preview-context`; ?scenario= and ?lang= override it. */\n"
                 f"window.ADE_SITE = {{scenario: {json.dumps(scenario)}, lang: {json.dumps(lang)}}};\n", encoding="utf-8", newline="\n")
    return f


def starter() -> dict:
    """Bundled starter assets: package layout (assets/starter) or, in the development repository, the admin demo."""
    pkg = ROOT / "assets" / "starter"
    if (pkg / "site").is_dir():
        return {"site": pkg / "site", "studio": pkg / "studio", "references": pkg / "references.json", "layout": "package"}
    demo = ROOT / "examples" / "admin-demo"
    return {"site": demo / "site", "studio": demo / "studio", "references": demo / "design" / "references.json", "layout": "repository"}


def register(sub):
    sub.add_parser("version", help="MapleStruct version")
    c = sub.add_parser("config", help="runtime configuration: show | set | unset")
    cs = c.add_subparsers(dest="action", required=True)
    sh = cs.add_parser("show"); sh.add_argument("--project-dir")
    st = cs.add_parser("set"); st.add_argument("key", choices=sorted(config.KEYS)); st.add_argument("value")
    un = cs.add_parser("unset"); un.add_argument("key", choices=sorted(config.KEYS))
    d = sub.add_parser("doctor", help="check Python, optional Node/browser tools and data directories")
    d.add_argument("--project-dir")
    s = sub.add_parser("start", help="create a new design workspace and recommend candidates")
    s.add_argument("workspace"); s.add_argument("--name", required=True)
    s.add_argument("--org"); s.add_argument("--project-id"); s.add_argument("--summary", default="")
    s.add_argument("--requirement", default=""); s.add_argument("--modules", default="dashboard,data-table,form")
    s.add_argument("--purpose", default=""); s.add_argument("--audience", default="")
    s.add_argument("--brand-color", default="#3b5bdb"); s.add_argument("--count", type=int, default=4)
    s.add_argument("--context"); s.add_argument("--no-profile", action="store_true"); s.add_argument("--no-shots", action="store_true")
    s.add_argument("--scenario", choices=SCENARIOS, help="preview content pack (default: inferred from --purpose/--context/--summary)")
    s.add_argument("--lang", choices=LANGS, default="en", help="preview language")
    pc = sub.add_parser("preview-context", help="choose the synthetic content pack and language of a preview site")
    pc.add_argument("site_dir"); pc.add_argument("--scenario", choices=SCENARIOS, required=True); pc.add_argument("--lang", choices=LANGS, default="en")


def _out(obj, code=0):
    print(json.dumps(obj, indent=2, ensure_ascii=False))
    return code


def _slug(text, fallback=""):
    """ASCII id from a display name. Non-ASCII names (e.g. Chinese) keep their display name in the brief; the id
    falls back to the workspace folder name, then to a short stable hash of the name."""
    s = "".join(ch.lower() if ch.isascii() and ch.isalnum() else "-" for ch in text).strip("-")
    while "--" in s:
        s = s.replace("--", "-")
    if not s and fallback:
        s = _slug(fallback)
        s = "" if s.startswith("project-") else s
    if not s:
        import hashlib
        s = "project-" + hashlib.sha1(text.encode("utf-8")).hexdigest()[:8]
    return s[:48].strip("-")


def doctor(project_dir=None) -> dict:
    cfg = config.resolve(project_dir)
    node, browser = capture.find_node(), capture.find_browser()
    tools = ROOT / "tools" / "js"
    deps = {m: (tools / "node_modules" / m).is_dir() for m in ("playwright-core", "axe-core")}
    data = pathlib.Path(cfg["values"]["dataDir"])
    checks = [
        {"check": "python>=3.10", "status": "Passed" if sys.version_info >= (3, 10) else "Failed", "detail": sys.version.split()[0],
         "needed": "required"},
        {"check": "starter assets", "status": "Passed" if starter()["site"].is_dir() else "Failed", "detail": starter()["layout"],
         "needed": "required"},
        {"check": "browser (Edge/Chrome)", "status": "Passed" if browser else "Skipped", "detail": browser or "not found",
         "needed": "optional: candidate screenshots, Gallery/Studio self-tests"},
        {"check": "node", "status": "Passed" if node else "Skipped", "detail": node or "not found",
         "needed": "optional: visual evaluation, accessibility checks, online research"},
        {"check": "tools/js dependencies", "status": "Passed" if all(deps.values()) else "Skipped", "detail": deps,
         "needed": "optional: install only with the user's consent — `npm ci --ignore-scripts` in tools/js (pinned lockfile)"},
        {"check": "network", "status": "Passed", "detail": cfg["values"]["network"],
         "needed": "off by default; `config set network guarded` enables online research through the local filtering proxy"},
        {"check": "data directory", "status": "Passed", "detail": str(data), "needed": "created on first saved preference"},
    ]
    return {"version": __version__, "checks": checks, "config": cfg}


def start(x) -> int:
    from . import cli
    ws = pathlib.Path(x.workspace)
    if ws.exists() and any(ws.iterdir()):
        return _out({"error": f"{ws} exists and is not empty — choose a new folder (nothing was changed)"}, 2)
    mods = [m for m in x.modules.split(",") if m]
    bad = [m for m in mods if m not in MODULES]
    if bad:
        return _out({"error": f"unknown modules {bad}; choose from {list(MODULES)}"}, 2)
    cfg = config.resolve(pathlib.Path.cwd())
    org = x.org or cfg["values"]["org"] or "my-org"
    pid = x.project_id or cfg["values"]["project"] or _slug(x.name, ws.resolve().name)
    for flag, v in (("--org", org), ("--project-id", pid)):
        if not config.ID_RE.match(v):
            return _out({"error": f"{flag} {v!r} must use letters, digits, '.', '_' or '-' (max 64), starting with a letter or digit"}, 2)
    s = starter()
    refs = json.loads(s["references"].read_text(encoding="utf-8"))
    brief = {"schemaVersion": "ade.design-brief/0.1",
             "project": {"name": x.name, "orgId": org, "version": "0.1.0", "summary": x.summary},
             "requirement": x.requirement or f"Design the interface of {x.name}.", "productType": x.context or "web-app",
             "modules": mods, "style": {"keywords": []}, "brand": {"primary_hex": x.brand_color}, "density": "comfortable",
             "viewports": ["390x844", "768x1024", "1440x900"],
             "constraints": ["WCAG 2.2 AA contrast for text and UI", "no network requests at runtime"],
             "appliedRules": [], "inputs": ["design/brief.json", "design/preferences.json", "design/references.json"],
             "recommendation": {"purposeTags": [p for p in x.purpose.split(",") if p],
                                "audienceTags": [a for a in x.audience.split(",") if a], "count": x.count}}
    d = ws / "design"
    d.mkdir(parents=True)
    (d / "brief.json").write_text(json.dumps(brief, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (d / "preferences.json").write_text(json.dumps({"schemaVersion": "ade.preferences/0.1", "events": []}, indent=2) + "\n", encoding="utf-8")
    (d / "references.json").write_text(json.dumps(refs, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    shutil.copytree(s["site"], ws / "site", ignore=shutil.ignore_patterns("*.png"))
    scenario = x.scenario or infer_scenario(x.purpose, x.context, x.summary, x.requirement)
    write_site_config(ws / "site", scenario, x.lang)
    shutil.copytree(ROOT / "templates", ws / "templates")      # the workspace is self-contained: it survives skill updates/removal
    shutil.copytree(s["studio"], ws / "studio", ignore=shutil.ignore_patterns("state.js"))
    profile = None
    store = config.profile_store(cfg)
    if not x.no_profile and store.exists():
        profile = store
    args = ["session", "init", str(ws / "design-session"), "--design", str(d), "--templates", str(ws / "templates"),
            "--design-system", str(ws / "design-system"), "--site", str(ws / "site"), "--studio", str(ws / "studio"),
            "--gallery", str(ws / "gallery"), "--shots", str(ws / "screenshots" / "candidates"),
            "--user", cfg["values"]["profile"], "--project", pid, "--count", str(x.count)]
    if profile:
        args += ["--profile", str(profile)] + (["--context", x.context] if x.context else [])
    import contextlib
    import io
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = cli.main(args)
    res = json.loads(buf.getvalue())
    if code:
        return _out({"error": "session init failed", "detail": res}, code)
    shots = {"status": "Skipped", "reason": "--no-shots"}
    if not x.no_shots:
        with contextlib.redirect_stdout(io.StringIO()):
            cli.main(["session", "shots", str(ws / "design-session")])
        shots = cli.LAST_SHOTS or shots
    return _out({"workspace": str(ws.resolve()), "candidates": res.get("candidates"), "personalized": bool(profile),
                 "preview": {"scenario": scenario, "lang": x.lang, "inferred": not x.scenario, "data": "synthetic"},
                 "gallery": str((ws / "gallery" / "index.html").resolve()), "studio": str((ws / "studio" / "index.html").resolve()),
                 "screenshots": {k: v for k, v in shots.items() if k != "files"} | {"count": len(shots.get("files", []))},
                 "next": "Open the Gallery, let the user choose; then `session select` + `session accept --by <user>`."})


def run(x) -> int:
    try:
        if x.cmd == "version":
            return _out({"maplestruct": __version__, "python": sys.version.split()[0], "root": "skill" if starter()["layout"] == "package" else "repository"})
        if x.cmd == "config":
            if x.action == "show":
                return _out(config.resolve(pathlib.Path(x.project_dir) if x.project_dir else pathlib.Path.cwd()))
            path = config.set_user(x.key, None if x.action == "unset" else x.value)
            note = {"network": "Online research stays limited to the local filtering proxy; it is not OS-level isolation "
                               "(see the skill's references/security.md)."}.get(x.key, "")
            return _out({"written": str(path), "key": x.key, "note": note})
        if x.cmd == "doctor":
            r = doctor(pathlib.Path(x.project_dir) if x.project_dir else pathlib.Path.cwd())
            return _out(r, 0 if all(c["status"] != "Failed" for c in r["checks"]) else 2)
        if x.cmd == "start":
            return start(x)
        if x.cmd == "preview-context":
            site = pathlib.Path(x.site_dir)
            if not (site / "content.js").is_file():
                return _out({"error": f"{site} has no content.js (a Phase 08 preview site is needed)"}, 2)
            return _out({"written": str(write_site_config(site, x.scenario, x.lang)), "scenario": x.scenario, "lang": x.lang})
    except (config.ConfigError, OSError, ValueError) as e:
        return _out({"error": str(e)}, 2)
    return 2
