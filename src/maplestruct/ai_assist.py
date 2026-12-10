"""AI assistant of the system builder (Phase 08.2, D-105, D-107): chat with an AI inside the builder; the answer changes the draft.

The model is whatever the person connects (ai_providers.py): Claude Code or Codex on this computer with their own sign-in, an
OpenAI-compatible or Anthropic API with their own key, or a local model (Ollama, LM Studio). This module holds the Claude
Code connection, the change format, the prompt and the runs; ai_providers.py holds the other connections.

Protections (see SECURITY.md, Phase 08.2):
* The command and its flags are fixed here. The GUI only supplies the message text (sent on stdin, never as a command)
  and a model from MODELS. The CLI path comes from this computer (PATH, ~/.local/bin, or MAPLESTRUCT_AI_CLI for tests), never
  from a request.
* The CLI gets no tools except structured output (`--tools ""`): it cannot read files, run commands or browse. It also
  gets no MCP servers (`--strict-mcp-config`), no CLAUDE.md, hooks, skills or plugins (`--safe-mode`), and no saved
  session (`--no-session-persistence`). It runs in an empty temporary folder.
* Subscription login only. API-key and cloud-provider variables are removed from the child's environment (by name; their
  values are never read). The CLI reports where its key comes from (`apiKeySource`) before its first request; any
  answer but "none" stops the run at that point. The same happens if a code-running tool were offered.
* The answer is data, not code. It is a change to the system document, merged onto it and checked by site.validate (plain
  text, safe links, known blocks, unique ids). The builder applies it to the draft as one undo step. The AI never approves
  anything: a version still needs the user's own approval.
"""
from __future__ import annotations

import copy
import json
import os
import pathlib
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import threading
import time

from . import ai_providers as AP
from . import compose as COMPOSE
from . import site as SITE
from . import site_templates as ST

MODELS = ("sonnet", "opus", "haiku")
DEFAULT_MODEL = "sonnet"
TIMEOUT_S = 480
MAX_MESSAGE = 4000
MAX_LOG = 200
HISTORY = 8
SAFE_KEY_SOURCES = ("none", "oauth")  # subscription login; an API key (ANTHROPIC_API_KEY, apiKeyHelper, console key) stops the run
CODE_TOOLS = {"Bash", "PowerShell", "Edit", "MultiEdit", "Write", "Read", "WebFetch", "WebSearch", "NotebookEdit", "Glob", "Grep",
              "Agent", "Task", "LS"}
_STRIP = {"CLAUDECODE"}
_KEEP = {"CLAUDE_CODE_OAUTH_TOKEN"}  # a subscription token made with `claude setup-token` (no API billing)

SITE_KEYS = ("name", "subtitle", "user", "lang", "home", "groups", "notifications", "search", "theme", "roles")
UPDATE_KEYS = {
    "page": ("title", "nav", "icon", "hidden", "group", "width", "bg", "theme", "roles"),
    "section": ("name", "bg", "pad", "minH", "roles"),
    "block": ("name", "props", "place", "hidden", "locked", "roles"),
    "deco": ("name", "style", "place", "hidden", "locked", "layer", "d"),
}
CHANGE_KEYS = ("system", "modules", "site", "tables", "pages", "addSections", "addBlocks", "update", "remove", "pageOrder")

_OBJ = {"type": "object"}
OUT_SCHEMA = {
    "type": "object",
    "properties": {
        "reply": {"type": "string", "description": "What you changed, or your answer: 1-3 short sentences in the user's language."},
        "update": {"type": "array", "items": {"type": "object", "properties": {"id": {"type": "string"}, "set": _OBJ}, "required": ["id", "set"]}},
        "addBlocks": {"type": "array", "items": {"type": "object", "properties": {"section": {"type": "string"}, "block": _OBJ},
                                                 "required": ["section", "block"]}},
        "addSections": {"type": "array", "items": {"type": "object", "properties": {"page": {"type": "string"}, "after": {"type": "string"},
                                                                                    "section": _OBJ}, "required": ["page", "section"]}},
        "pages": {"type": "array", "items": _OBJ},
        "remove": {"type": "array", "items": {"type": "string"}},
        "pageOrder": {"type": "array", "items": {"type": "string"}},
        "site": _OBJ,
        "tables": _OBJ,
        "system": {"type": "object", "description": "A complete new system built from modules (replaces the current pages)."},
        "modules": {"type": "array", "items": _OBJ, "description": "Module pages added to the current system."},
    },
    "required": ["reply"],
    "additionalProperties": False,
}

SYSTEM_PROMPT = (
    "You are the AI assistant inside MapleStruct, a local tool in which a person designs a "
    "management system (admin pages, forms, tables, dashboards) like a slide deck. You change their system document as they "
    "ask and answer with exactly one JSON object as described in the message (through the StructuredOutput tool when it is "
    "offered), with no other text. You cannot run commands, read files or browse: everything you need is in the message. "
    "Be precise, keep what the person did not ask to change, and write the system's text in its language.")
CONTEXT_CHARS = {"cli": 400000, "remote": 160000, "local": 48000}  # above this the other pages are sent as an outline


class AIError(ValueError):
    pass


# ---------------------------------------------------------------- the CLI
def find_cli() -> str | None:
    """The official Claude Code CLI on this computer (MAPLESTRUCT_AI_CLI points tests at a stand-in)."""
    o = os.environ.get("MAPLESTRUCT_AI_CLI")
    if o:
        return o if pathlib.Path(o).is_file() else None
    w = shutil.which("claude")
    if w:
        return w
    for c in (pathlib.Path.home() / ".local" / "bin" / "claude.exe", pathlib.Path.home() / ".local" / "bin" / "claude"):
        if c.is_file():
            return str(c)
    return None


def _argv(cli: str) -> list[str]:
    return [sys.executable, cli] if cli.lower().endswith(".py") else [cli]


def command(cli: str, model: str) -> list[str]:
    if model not in MODELS and not AP.MODEL_RE.match(model or ""):
        raise AIError("model: an alias (sonnet, opus, haiku) or a model id")
    return _argv(cli) + ["-p", "--output-format", "stream-json", "--verbose",
                         "--json-schema", json.dumps(OUT_SCHEMA, separators=(",", ":")),
                         "--tools", "", "--strict-mcp-config", "--no-session-persistence", "--safe-mode", "--disable-slash-commands",
                         "--model", model, "--system-prompt", SYSTEM_PROMPT]


def child_env() -> dict:
    """The server's environment without API-key / cloud-provider settings and without this host's session markers."""
    out = {}
    for k, v in os.environ.items():
        u = k.upper()
        if u.startswith("ANTHROPIC_") or u in _STRIP or (u.startswith("CLAUDE_CODE_") and u not in _KEEP) or u == "AWS_BEARER_TOKEN_BEDROCK":
            continue
        out[k] = v
    return AP.with_system_proxy(out)[0]  # the computer's proxy, as the person's own terminal would use it


_INFO: dict = {}


def cli_info(refresh=False) -> dict:
    """Is the CLI installed, and which version (`claude --version`: local, no model call). Cached for a minute."""
    now = time.time()
    if _INFO and not refresh and now - _INFO.get("_at", 0) < 60:
        return {k: v for k, v in _INFO.items() if k != "_at"}
    cli = find_cli()
    info = {"found": bool(cli), "path": cli, "version": None}
    if cli:
        try:
            r = subprocess.run(_argv(cli) + ["--version"], capture_output=True, timeout=20, env=child_env(),
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            line = r.stdout.decode("utf-8", "replace").strip().splitlines()[0][:80] if r.stdout else ""
            m = re.match(r"\s*v?(\d+(?:\.\d+)+)", line)
            info["version"] = m.group(1) if m else (line or None)
        except (OSError, subprocess.SubprocessError, IndexError):
            info["version"] = None
    _INFO.clear()
    _INFO.update(info, _at=now)
    return info


def run_cli(cli: str, model: str, prompt: str, timeout: int = TIMEOUT_S, on_start=None) -> dict:
    """One headless run. Returns {ok, out, error, code, meta}. Stops at the init event unless it is a subscription run."""
    work = tempfile.mkdtemp(prefix="ade-ai-")
    t0 = time.time()
    meta: dict = {"model": model, "proxy": AP.with_system_proxy({k: v for k, v in os.environ.items()})[1]}
    try:
        proc = subprocess.Popen(command(cli, model), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=work,
                                env=child_env(), creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except OSError as e:
        shutil.rmtree(work, ignore_errors=True)
        return {"ok": False, "code": "start", "error": str(e), "meta": meta}
    if on_start:
        on_start(proc)
    err_buf: list[bytes] = []

    def feed():
        try:
            proc.stdin.write(prompt.encode("utf-8"))
            proc.stdin.close()
        except OSError:
            pass
    threading.Thread(target=feed, daemon=True).start()
    err_t = threading.Thread(target=lambda: err_buf.append(proc.stderr.read()), daemon=True)
    err_t.start()
    timer = threading.Timer(timeout, proc.kill)
    timer.start()
    result, stop = None, None
    try:
        for line in proc.stdout:
            try:
                ev = json.loads(line)
            except ValueError:
                continue
            if ev.get("type") == "system" and ev.get("subtype") == "init":
                src = ev.get("apiKeySource")
                tools = [str(t) for t in ev.get("tools") or []]
                meta.update(apiKeySource=src, tools=tools, cliModel=ev.get("model"), cliVersion=ev.get("claude_code_version"))
                if src not in SAFE_KEY_SOURCES:
                    stop = ("api-key", f"Claude Code would use an API key ({src}), which is billed separately; stopped before any request.")
                elif CODE_TOOLS & set(tools):
                    stop = ("tools", f"Claude Code offered tools that run code or read files ({', '.join(sorted(CODE_TOOLS & set(tools)))}); stopped.")
                if stop:
                    proc.kill()
                    break
            elif ev.get("type") == "result":
                result = ev
    finally:
        timer.cancel()
        try:
            proc.wait(timeout=20)
        except subprocess.TimeoutExpired:
            proc.kill()
        err_t.join(timeout=5)
        for f in (proc.stdout, proc.stderr):
            try:
                f.close()
            except OSError:
                pass
        shutil.rmtree(work, ignore_errors=True)
    meta["seconds"] = round(time.time() - t0, 1)
    if stop:
        return {"ok": False, "code": stop[0], "error": stop[1], "meta": meta}
    if result is None:
        tail = (b"".join(err_buf).decode("utf-8", "replace").strip()[-400:]) or f"exit code {proc.returncode}"
        killed = meta["seconds"] >= timeout - 1
        return {"ok": False, "code": "timeout" if killed else "no-result", "error": tail, "meta": meta}
    meta.update({k: result.get(k) for k in ("duration_ms", "num_turns", "total_cost_usd", "subtype") if k in result})
    u = result.get("usage") or {}
    meta["tokens"] = {k: u.get(k) for k in ("input_tokens", "output_tokens", "cache_read_input_tokens") if k in u}
    if result.get("is_error") or result.get("subtype") not in (None, "success"):
        msg = str(result.get("result") or "; ".join(map(str, result.get("errors") or [])) or result.get("subtype") or "error")
        return {"ok": False, "code": classify(msg), "error": msg[:600], "meta": meta}
    out = result.get("structured_output")
    if out is None:
        out = parse_json(result.get("result"))
    if not isinstance(out, dict):
        return {"ok": False, "code": "format", "error": "The answer was not in the expected format.", "meta": meta}
    return {"ok": True, "out": out, "meta": meta}


def classify(msg: str) -> str:
    m = msg.lower()
    if AP.classify(msg) == "region":
        return "region"
    if any(w in m for w in ("not logged in", "login", "log in", "authenticat", "401", "oauth")):
        return "login"
    if any(w in m for w in ("usage limit", "rate limit", "limit reached", "quota", "429", "too many")):
        return "limit"
    if "overloaded" in m or "529" in m:
        return "busy"
    return "error"


parse_json = AP.parse_json


def normalise(out):
    """Answers from strict-schema connections (Codex) carry the change as a JSON string in `changes`."""
    if not isinstance(out, dict) or "changes" not in out:
        return out, None
    raw = out.get("changes")
    rest = {k: v for k, v in out.items() if k != "changes"}
    if raw in ("", None, {}):
        return rest, None
    ch = AP.parse_json(raw) if isinstance(raw, str) else raw
    if not isinstance(ch, dict):
        return rest, "changes: must be a JSON object written as a string"
    for k, v in ch.items():
        if k != "reply":
            rest[k] = v
    return rest, None


# ---------------------------------------------------------------- the change format
def has_changes(ch: dict) -> bool:
    return any(ch.get(k) for k in CHANGE_KEYS)


def changed_fields(before, after, path=()):
    if before == after:
        return {}
    if isinstance(before, dict) and isinstance(after, dict):
        changes = {}
        for key in before.keys() | after.keys():
            if key not in before or key not in after:
                changes[path + (key,)] = (key in before, before.get(key), after.get(key))
            else:
                changes.update(changed_fields(before[key], after[key], path + (key,)))
        return changes
    if isinstance(before, list) and isinstance(after, list) and all(
            isinstance(x, dict) and isinstance(x.get("id"), str) for x in before + after):
        a, b = ({x["id"]: x for x in seq} for seq in (before, after))
        changes = changed_fields(a, b, path)
        if list(a) != list(b):
            changes[path] = (list(a), list(b))
        return changes
    return {path: (before, after)}


def _index(d):
    idx = {}
    for p in d.get("pages", []):
        if not isinstance(p, dict):
            continue
        idx[p.get("id")] = ("page", p, d["pages"], p.get("id"))
        for s in p.get("sections", []) if isinstance(p.get("sections"), list) else []:
            if not isinstance(s, dict):
                continue
            idx[s.get("id")] = ("section", s, p["sections"], p.get("id"))
            for key, kind in (("blocks", "block"), ("decos", "deco")):
                for b in s.get(key, []) if isinstance(s.get(key), list) else []:
                    if isinstance(b, dict):
                        idx[b.get("id")] = (kind, b, s[key], p.get("id"))
    return idx


def _scrub_links(v, gone):
    if isinstance(v, dict):
        for k, x in list(v.items()):
            if isinstance(x, dict) and set(x) == {"page"} and x["page"] in gone:
                v[k] = {}
            else:
                _scrub_links(x, gone)
    elif isinstance(v, list):
        for x in v:
            _scrub_links(x, gone)


def merge(base: dict, ch: dict, strict: bool = True) -> tuple[dict, dict]:
    """Apply an AI change to a copy of `base`. strict: an id that does not exist is an error (the AI is asked again);
    otherwise it is skipped and reported (the user edited the draft while the AI worked)."""
    if not isinstance(ch, dict):
        raise AIError("the answer must be an object")
    d = copy.deepcopy(base)
    info = {"pages": [], "ids": [], "skipped": [], "replaced": [], "removedPages": [], "tables": []}
    # Whole systems and module pages are assembled from parts that already work (compose.py); the AI only chooses them.
    if ch.get("system") is not None:
        try:
            d = COMPOSE.compose(ch["system"], base.get("lang", "zh"), base.get("theme"))
        except SITE.SiteError as e:
            raise AIError(f"system: {e}") from e
        info["pages"] = [p["id"] for p in d["pages"]]
        info["system"] = True
    mods = ch.get("modules") or []
    if not isinstance(mods, list):
        raise AIError("modules: a list")
    for item in mods:
        try:
            p = COMPOSE.add_module(d, item)
        except SITE.SiteError as e:
            raise AIError(f"modules: {e}") from e
        info["pages"].append(p["id"])

    def touch(pid, oid=None):
        if pid and pid not in info["pages"]:
            info["pages"].append(pid)
        if oid and oid not in info["ids"]:
            info["ids"].append(oid)

    def miss(what):
        if strict:
            raise AIError(what)
        info["skipped"].append(what)

    def lst(key):
        v = ch.get(key) or []
        if not isinstance(v, list):
            raise AIError(f"{key}: a list")
        return v
    site = ch.get("site") or {}
    if not isinstance(site, dict):
        raise AIError("site: an object")
    for k, v in site.items():
        if k not in SITE_KEYS:
            raise AIError(f"site.{k}: cannot be changed (allowed: {', '.join(SITE_KEYS)})")
        if v is None:
            d.pop(k, None)
        else:
            d[k] = copy.deepcopy(v)
    tabs = ch.get("tables") or {}
    if not isinstance(tabs, dict):
        raise AIError("tables: an object {id: table or null}")
    if tabs:
        tt = d.setdefault("data", {}).setdefault("tables", {})
        for tid, t in tabs.items():
            if t is None:
                tt.pop(tid, None)
            else:
                tt[tid] = copy.deepcopy(t)
            info["tables"].append(tid)
    pos = {p.get("id"): i for i, p in enumerate(d.get("pages", []))}
    for p in lst("pages"):
        if not isinstance(p, dict) or not isinstance(p.get("id"), str):
            raise AIError("pages[]: complete page objects with an id")
        p = copy.deepcopy(p)
        if p["id"] in pos:
            d["pages"][pos[p["id"]]] = p
            info["replaced"].append(p["id"])
        else:
            d["pages"].append(p)
            pos[p["id"]] = len(d["pages"]) - 1
        touch(p["id"])
    idx = _index(d)
    for a in lst("addSections"):
        if not isinstance(a, dict) or not isinstance(a.get("section"), dict):
            raise AIError("addSections[]: {page, section, after?}")
        ent = idx.get(a.get("page"))
        if not ent or ent[0] != "page":
            miss(f"addSections: no page {a.get('page')!r}")
            continue
        secs = ent[1].setdefault("sections", [])
        at = len(secs)
        if a.get("after"):
            j = next((k for k, s in enumerate(secs) if isinstance(s, dict) and s.get("id") == a["after"]), None)
            if j is None:
                miss(f"addSections: no section {a['after']!r} on page {a.get('page')!r}")
            else:
                at = j + 1
        sec = copy.deepcopy(a["section"])
        secs.insert(at, sec)
        touch(ent[3], sec.get("id"))
    idx = _index(d)
    for a in lst("addBlocks"):
        if not isinstance(a, dict) or not isinstance(a.get("block"), dict):
            raise AIError("addBlocks[]: {section, block}")
        ent = idx.get(a.get("section"))
        if not ent or ent[0] != "section":
            miss(f"addBlocks: no section {a.get('section')!r}")
            continue
        blk = copy.deepcopy(a["block"])
        ent[1].setdefault("blocks", []).append(blk)
        touch(ent[3], blk.get("id"))
    idx = _index(d)
    for u in lst("update"):
        if not isinstance(u, dict) or not isinstance(u.get("set"), dict):
            raise AIError("update[]: {id, set}")
        ent = idx.get(u.get("id"))
        if not ent:
            miss(f"update: no element {u.get('id')!r}")
            continue
        kind, obj = ent[0], ent[1]
        for k, v in u["set"].items():
            if k not in UPDATE_KEYS[kind]:
                raise AIError(f"update {u.get('id')}: {k!r} cannot be set on a {kind} (allowed: {', '.join(UPDATE_KEYS[kind])}; "
                              "use pages[] to restructure a page)")
            if k in ("props", "style", "place") and isinstance(v, dict):
                cur = obj.setdefault(k, {})
                for kk, vv in v.items():
                    if vv is None:
                        cur.pop(kk, None)
                    elif k == "place" and isinstance(vv, dict) and isinstance(cur.get(kk), dict):
                        cur[kk] = {**cur[kk], **vv}
                    else:
                        cur[kk] = copy.deepcopy(vv)
            elif v is None:
                obj.pop(k, None)
            else:
                obj[k] = copy.deepcopy(v)
        touch(ent[3], u.get("id"))
    gone = set()
    for oid in lst("remove"):
        ent = idx.get(oid)
        if not ent:
            miss(f"remove: no element {oid!r}")
            continue
        ent[2][:] = [x for x in ent[2] if not (isinstance(x, dict) and x.get("id") == oid)]
        if ent[0] == "page":
            gone.add(oid)
            info["removedPages"].append(oid)
        else:
            touch(ent[3])
    order = ch.get("pageOrder") or []
    if order:
        if not isinstance(order, list):
            raise AIError("pageOrder: a list of page ids")
        by = {p.get("id"): p for p in d["pages"]}
        d["pages"] = [by[i] for i in order if i in by] + [p for p in d["pages"] if p.get("id") not in set(order)]
    ids = [p.get("id") for p in d.get("pages", []) if isinstance(p, dict)]
    if gone:
        _scrub_links(d, gone)
    if d.get("home") not in ids and ids:
        d["home"] = ids[0]
    info["pages"] = [p for p in info["pages"] if p in ids]
    return d, info


# ---------------------------------------------------------------- the prompt
def _spec(s) -> str:
    k = s[0]
    if k == "text":
        return f"text≤{s[1]}"
    if k == "enum":
        return "|".join(map(str, s[1]))
    if k in ("int", "num"):
        return "number" if abs(s[1]) > 1e9 else f"{'integer' if k == 'int' else 'number'} {s[1]:g}…{s[2]:g}"
    if k == "nums":
        return f"up to {s[1]} numbers"
    if k == "list":
        inner = "{" + ", ".join(f"{a}: {_spec(b)}" for a, b in s[1].items()) + "}" if isinstance(s[1], dict) else _spec(s[1])
        return f"list≤{s[2]} of {inner}"
    return {"bool": "true|false", "color": "colour", "link": "link", "icon": "icon name", "image": "existing asset id",
            "ref": "data table id", "key": "column key", "date": "YYYY-MM-DD", "month": "YYYY-MM"}.get(k, k)


def reference(themes: list[dict], icons: list[str]) -> str:
    blocks = "\n".join(f"- {t} ({v['label'][1]}, default size {v['size'][0]}×{v['size'][1]}): "
                       + "; ".join(f"{p}: {_spec(s)}" for p, s in v["props"].items()) for t, v in SITE.BLOCKS.items())
    th = ", ".join(f"{t['id']} ({t.get('name', {}).get('en', t['id'])}{', dark' if t.get('dark') else ''})" for t in themes)
    return f"""SYSTEM DOCUMENT FORMAT ({SITE.SCHEMA})
site: {{schema, name, subtitle, user, lang: zh|en, home: page id, theme?: theme id, groups?: [{{id, label}}],
       notifications?: [{{title, meta}}], search?: {{enabled, placeholder}}, data: {{today: YYYY-MM-DD, tables: {{id: table}}}}, pages: [page]}}
table (sample data): {{name, columns: [{{key, label, type: text|number|date|time|status|bool, format?: {{prefix, suffix, min, max}}}}],
       rows: [{{column key: plain value}}], statuses?: [{{key, label, tone: {'|'.join(SITE.TONES)}}}]}}
page (one navigation tab): {{id, title, nav (tab name), icon?, hidden?: true|false (hidden from the navigation), group?: group id,
       width?: narrow|standard|full, bg?, theme?: theme id (this page only), sections: [section]}}
section (a horizontal band): {{id, name?, bg?: {'|'.join(SITE.BG)}|#rrggbb, pad?: none|s|m|l, minH?: rows, blocks: [block], decos?: [decoration]}}
block: {{id, type, name?, props: {{…}}, place: {{desktop: {{x, y, w, h}}}}, hidden?: [devices], locked?: true|false}}
- Grid: 24 columns, rows of 8 px. x 0…23, w 1…24, x+w ≤ 24, y ≥ 0, h 1…600 (a minimum height: content grows, nothing is cut).
- Blocks of one section must not overlap on desktop: side-by-side blocks share a y; the next row starts below the tallest one.
- Give only "desktop" for new blocks: tablet and mobile are derived automatically. Keep tablet/mobile entries of blocks you do not move.
decoration (free shape, rarely needed): {{id, kind: {'|'.join(SITE.DECO_KINDS)}, style: {{fill, stroke, strokeWidth, opacity, radius, dash}},
       layer: back|front, place: {{desktop: {{x: % of width, y: px, w: %, h: px, r: degrees}}}}}}
ids: a-z, 0-9 and "-", 2…40 characters, starting with a letter, unique in the whole document. New ids: a short prefix plus
     random letters and digits ("p-req7k", "s-form2x", "b-kpi9q"); never reuse an existing id.
text: plain text only (no HTML, no Markdown). Write it in the system's language (site.lang).
links: {{"page": "page id"}} or {{"url": "https://…" or "mailto:…"}}; nothing else.
colours: {', '.join(SITE.COLOR_TOKENS)} or #rrggbb.
images: only asset ids already in the document; never invent one (leave src empty and tell the person they can upload an image).
icons: {', '.join(icons) or 'none'}
design styles (theme ids): {th or 'none'}
what runs in the exported application (a real server with accounts and a database): forms store records in their target
     table; editable tables change and delete records and import Excel / CSV; key figures (kpi with source + aggregate) and
     charts are computed from the stored records; workflows keep items, steps, approvals and history; roles and editRoles are
     enforced by the server. Buttons open a page (link); a button without a link, a hand-typed figure, e-mail or calls to other
     programs need code the person adds later: say so in one sentence when it matters.
forms: fields [{{id, label, type, required, options, w: 1…12 of the form width}}]; target: data table that receives submissions.
data blocks (table, chart, calendar, tasks) read a table: source = table id; columns / x / y / by = column keys of that table.
key figure from data: {{source: table id, aggregate: count|sum|avg, metric: number column, filterKey?, filterValue?}} (no value).
roles (account types): site.roles = [{{id, name, user (a sample person for previews), home (page id)}}], e.g. administrator and employee.
     "roles": [role ids] on a page, section, block, table column, form field or header action means only those roles see it;
     missing or [] = everyone. A table's ownRows = column key shows each person only their own rows (that column = their name).
     Use roles when the person speaks of permissions (管理员 / 员工 / 只有…能看). The UI rules are a design: say that the real system
     must also check them on the server.

BLOCK TYPES (type: properties)
{blocks}

{modules()}"""


def modules() -> str:
    """The module catalog for the prompt: whole systems are built from these (compose.py)."""
    def keeps(m):
        tables = ["%s(%s)" % (t, ", ".join(c)) for t, c in m["tables"].items()]
        state = "" if m["works"] else " — DESIGN ONLY: " + ", ".join(m["designOnly"]) + " need code"
        return (" — keeps " + ", ".join(tables) if tables else "") + state
    rows = "\n".join("- %s [%s] %s%s" % (m["id"], m["group"], m["name"], keeps(m)) for m in COMPOSE.catalog("en"))
    return f"""MODULES (ready-made pages; build or extend a system from them)
Prefer modules that fully work. For something a DESIGN ONLY module would show (figures, requests, sign-ups), use a records
module instead: its figures, records, form and views all work. Forms of ready-made modules store what is sent.
{rows}
- records: any other kind of business record. {{"module": "records", "nav": "tab name", "description": "one sentence",
    "table": {{"id": "instrument-booking", "name": "仪器预约", "columns": [{{"key": "instrument", "label": "仪器", "options": ["共聚焦显微镜"],
    "required": true}}, {{"key": "day", "label": "日期", "type": "date"}}, {{"key": "hours", "label": "时长", "type": "number"}},
    {{"key": "state", "label": "状态", "type": "status", "options": ["待审批", "已批准", "已驳回"]}}]}},
    "editRoles": ["admin"], "roles"?: [...], "ownRows"?: "column key"}}
  It makes a page with figures (counted per status), the records (search, filter, edit, import), a form that adds a record, and a
  calendar / chart when there are dates / statuses. Column types: text (default), number, date, time, status (2-8 options, the
  first is the state of a new record; only editRoles change it), bool; long: true for long text.
- workflow: a process with steps. {{"module": "workflow", "title": "采购审批", "nodes": [{{"name": "提交申请", "kind": "start"}},
    {{"name": "经理审批", "kind": "approval", "roles": ["manager"]}}, {{"name": "完成", "kind": "end"}}, {{"name": "退回", "kind": "end"}}],
    "edges": [{{"from": "提交申请", "to": "经理审批"}}, {{"from": "经理审批", "to": "完成", "label": "通过"}},
    {{"from": "经理审批", "to": "退回", "label": "驳回"}}]}}
  kinds: {', '.join(SITE.NODE_KINDS)}; one start, no loops, every step connected; condition / approval with several exits
  label each exit; parallel splits into branches that a merge step joins; agent steps are recorded by a person.
- Every module accepts "nav" (tab name) and "roles" (who sees the page). Standard roles: {', '.join(r['id'] for r in ST.ROLE_PRESETS)};
  custom roles as {{"id", "name"}}."""


ANSWER = """ANSWER: one JSON object (and nothing else). It is checked automatically; an invalid answer is rejected.
- reply: what you did (or your answer), 1-3 short sentences, in the person's language.
- Only the parts that change (leave the rest out):
  system: {name, subtitle?, roles: [...], modules: [module, ...]} builds a COMPLETE NEW system or website from MODULES and replaces
          the current pages. Use it when the person describes a whole system ("做一个…系统", "build a … website"): choose the
          catalog modules that fit, add records / workflow modules for everything else, set the roles they named (or sensible
          ones), and name each tab in the system's language. Put what you built in reply, in a few words.
  modules: [module, ...] adds module pages to the current system (same module format).
  update: [{id, set}] changes fields of an existing page, section, block or decoration. For a block, set.props and set.place are
          merged into the existing ones: give only what changes; null removes a property.
  addBlocks: [{section, block}] adds a complete new block to an existing section.
  addSections: [{page, section, after?}] adds a complete new section to an existing page (after: a section id; default: at the end).
  pages: [complete page] adds a new page, or rewrites an existing page completely (same id). Use it for new pages and big redesigns.
  remove: [ids] deletes pages, sections, blocks or decorations.
  pageOrder: [page ids] sets the navigation order.
  site: {name, subtitle, user, home, theme, groups, notifications, search, lang, roles}; null removes theme.
  tables: {table id: complete table or null} adds, replaces or deletes sample data tables.
- Make the smallest change that does what was asked; keep everything else exactly as it is.
- A question, or an unclear request: answer in reply and change nothing (ask one short question if you need to).
- "this", "here", "the selected …" mean the CURRENT PAGE and the SELECTED elements below."""


def _short(b) -> str:
    texts = []

    def walk(v):
        if isinstance(v, str) and v.strip():
            texts.append(v.strip())
        elif isinstance(v, list):
            for x in v[:3]:
                walk(x)
        elif isinstance(v, dict):
            for x in list(v.values())[:4]:
                walk(x)
    walk(b.get("props", {}))
    return " / ".join(texts)[:80]


ENVELOPE_NOTE = """FORM OF THE ANSWER FOR THIS CONNECTION: {"reply": "…", "changes": "…"} where changes is the change object above
(system, modules, update, addBlocks, addSections, pages, remove, pageOrder, site, tables) written as ONE JSON STRING, or "" when nothing changes."""


def outline(doc, page) -> dict:
    """A smaller document for models with less context: the current page in full, other pages as an outline (ids, types,
    first words), data tables with their columns and first rows."""
    d = {k: v for k, v in doc.items() if k not in ("pages", "data")}
    data = doc.get("data", {})
    d["data"] = {"today": data.get("today"), "tables": {tid: {"name": t.get("name"), "columns": t.get("columns"), "statuses": t.get("statuses", []),
                                                              "rows": (t.get("rows") or [])[:3], "rowCount": len(t.get("rows") or [])}
                                                        for tid, t in (data.get("tables") or {}).items()}}
    d["pages"] = [p if p.get("id") == page else
                  {"id": p.get("id"), "title": p.get("title"), "nav": p.get("nav"), "icon": p.get("icon"), "hidden": p.get("hidden"),
                   "group": p.get("group"), "theme": p.get("theme"), "OUTLINE_ONLY": True,
                   "sections": [{"id": sct.get("id"), "name": sct.get("name"),
                                 "blocks": [[b.get("id"), b.get("type"), _short(b)] for b in sct.get("blocks", [])]} for sct in p.get("sections", [])]}
                  for p in doc.get("pages", [])]
    return d


OUTLINE_NOTE = """THE DOCUMENT BELOW IS SHORTENED: only the current page is complete. Pages marked OUTLINE_ONLY list their sections and
blocks as [id, type, first words]; change them with update / addBlocks / remove by id, never rewrite them in pages[]. Tables show
their first rows only (rowCount is the full count): never replace a table you have not seen completely."""


def build_prompt(doc, message, history=(), page=None, sel=(), themes=(), icons=(), problems=None, previous=None,
                 envelope=False, limit=None) -> str:
    idx = _index(doc)
    pg = idx.get(page)
    cur = f"{page} ({pg[1].get('nav') or pg[1].get('title') or ''})" if pg and pg[0] == "page" else (doc.get("home") or "")
    chosen = []
    for i in list(sel)[:20]:
        e = idx.get(i)
        if e:
            chosen.append(f"{i} ({e[0]}{': ' + e[1].get('type') if e[0] == 'block' else ''}{' — ' + _short(e[1]) if e[0] == 'block' else ''})")
    hist = "\n".join(f"{'Person' if m.get('role') == 'user' else 'You'}: {str(m.get('text', ''))[:600]}" for m in list(history)[-HISTORY:])
    full = "" if chosen and limit is not None else json.dumps(doc, ensure_ascii=False, separators=(",", ":"))
    short = limit is not None and len(full) > limit
    parts = [reference(list(themes), list(icons)), ANSWER + ("\n" + ENVELOPE_NOTE if envelope else ""),
             f"CURRENT PAGE: {cur}\nSELECTED: {', '.join(chosen) or 'nothing'}",
             f"CONVERSATION SO FAR:\n{hist}" if hist else "CONVERSATION SO FAR: (none)"]
    if chosen and limit is not None:
        parts.append("SELECTED OBJECTS (JSON):\n" + json.dumps([idx[i][1] for i in list(sel)[:20] if i in idx], ensure_ascii=False))
        parts.append("Apply incremental changes to these stable IDs. Ask for a wider selection if needed.")
    elif short:
        parts += [OUTLINE_NOTE, "CURRENT DOCUMENT (JSON, SHORTENED):\n" + json.dumps(outline(doc, page), ensure_ascii=False, separators=(",", ":"))]
    else:
        parts.append("CURRENT DOCUMENT (JSON):\n" + full)
    parts.append(f"REQUEST:\n{message}")
    if problems:
        parts.append("YOUR PREVIOUS ANSWER WAS REJECTED. Problems:\n- " + "\n- ".join(problems[:25])
                     + "\nPrevious answer:\n" + json.dumps(previous, ensure_ascii=False)[:40000]
                     + "\nAnswer the same request again, correctly and completely.")
    return "\n\n".join(parts)


def _concrete(base, built, out):
    """Composed pages get random ids, so a stored answer must not be composed again when it is applied: replace
    system / modules in the answer by the complete pages and tables they produced (in place)."""
    tables_before = (base.get("data") or {}).get("tables") or {}
    tables_after = (built.get("data") or {}).get("tables") or {}
    if out.get("system") is not None:  # a whole new system: the result, expressed as ordinary changes
        after = [p.get("id") for p in built["pages"]]
        keep = {"reply": out.get("reply", "")}
        keep["site"] = {k: copy.deepcopy(built.get(k)) for k in SITE_KEYS}
        keep["tables"] = {tid: copy.deepcopy(t) for tid, t in tables_after.items()} | {tid: None for tid in tables_before if tid not in tables_after}
        keep["pages"] = copy.deepcopy(built["pages"])
        keep["remove"] = [p.get("id") for p in base.get("pages", []) if p.get("id") not in after]
        keep["pageOrder"] = after
        out.clear()
        out.update(keep)
        return
    before = {p.get("id") for p in base.get("pages", [])} | {p.get("id") for p in out.get("pages") or [] if isinstance(p, dict)}
    added = [copy.deepcopy(p) for p in built["pages"] if p.get("id") not in before]
    given = out.get("tables") or {}
    new_tables = {tid: copy.deepcopy(t) for tid, t in tables_after.items() if tid not in tables_before and tid not in given}
    out.pop("modules", None)
    out.pop("system", None)
    out["pages"] = added + list(out.get("pages") or [])
    if new_tables:
        out["tables"] = dict(given) | new_tables


def check(base, out) -> tuple[dict | None, dict, list[str]]:
    """Merge an answer onto the snapshot and validate it: (new document or None, info, problems)."""
    if not isinstance(out.get("reply", ""), str):
        return None, {}, ["reply: text"]
    if not has_changes(out):
        return None, {}, []
    if out.get("system") is not None or out.get("modules"):
        try:
            built, _ = merge(base, out, strict=True)
        except AIError as e:
            return None, {}, [str(e)]
        probs = SITE.validate(built)
        if probs:
            return None, {}, probs
        _concrete(base, built, out)
    try:
        new, info = merge(base, out, strict=True)
    except AIError as e:
        return None, {}, [str(e)]
    probs = SITE.validate(new)
    return (None if probs else new), info, probs


# ---------------------------------------------------------------- the assistant of one workspace
class Assistant:
    """Settings, chat log and runs of one design session (files in its workspace folder; runs in memory)."""

    def __init__(self, wdir, context=None):
        self.wdir = pathlib.Path(wdir)
        self.context = context or (lambda: {"themes": [], "icons": []})
        self.lock = threading.RLock()
        self.jobs: dict = {}
        saved = self._read("host-job.json", {})
        if saved.get("providerKind") == "host" and saved.get("status") in ("running", "done"):
            self.jobs[saved["id"]] = saved

    # files
    def _read(self, name, default):
        try:
            return json.loads((self.wdir / name).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return default

    def _write(self, name, obj):
        p = self.wdir / name
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(f".{os.getpid()}.{threading.get_ident()}.tmp")
        tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        os.replace(tmp, p)

    def settings(self) -> dict:
        """enabled, the chosen connection, its model, and the connections the person agreed to send drafts to."""
        s = self._read("ai.json", {})
        consent = dict(s.get("consent") or {})
        if s.get("consentAt") and "claude-code" not in consent:  # settings written before D-107 (Claude Code only)
            consent["claude-code"] = s["consentAt"]
        prov = s.get("provider") or ("claude-code" if s.get("consentAt") else "host")
        destinations = dict(s.get("destinations") or {})
        for pid in list(consent):
            provider = AP.get(pid)
            if provider and provider.get("baseUrl") and provider["baseUrl"] != destinations.get(pid):
                del consent[pid]
        models = dict(s.get("models") or {})
        if s.get("model") and "claude-code" not in models:
            models["claude-code"] = s["model"]
        model = models.get(prov)
        if model is None:
            p = AP.get(prov)
            model = DEFAULT_MODEL if prov == "claude-code" else (p or {}).get("model", "")
        return {"enabled": bool(s.get("enabled")) and prov in consent, "provider": prov, "model": model, "models": models,
                "destinations": destinations, "consent": consent, "consented": prov in consent}

    def set_settings(self, b) -> dict:
        s = self.settings()
        if "provider" in b:
            if not AP.get(str(b["provider"])):
                raise AIError("unknown AI connection")
            s["provider"] = str(b["provider"])
        if "model" in b:
            m = str(b["model"] or "").strip()
            if m and not (m in MODELS or AP.MODEL_RE.match(m)):
                raise AIError("model: letters, digits and . _ : / @ + - only")
            s["models"][s["provider"]] = m
        if b.get("consent") is True:
            provider = AP.get(s["provider"])
            if provider.get("baseUrl"):
                s["destinations"][s["provider"]] = provider["baseUrl"]
            s["consent"][s["provider"]] = time.strftime("%Y-%m-%dT%H:%M:%S")
        if "enabled" in b:
            if b["enabled"] and s["provider"] not in s["consent"]:
                raise AIError("turning the assistant on needs the person's consent in the dialog")
            s["enabled"] = bool(b["enabled"])
        elif "provider" in b:
            s["enabled"] = s["provider"] in s["consent"]
        with self.lock:
            self._write("ai.json", {"schema": "ade.ai-settings/0.2", "enabled": s["enabled"], "provider": s["provider"],
                                    "models": s["models"], "consent": s["consent"], "destinations": s["destinations"]})
        return self.status()

    def log(self) -> list:
        return self._read("ai-chat.json", {}).get("messages", [])

    def _append(self, msg):
        with self.lock:
            msgs = self.log() + [msg]
            self._write("ai-chat.json", {"schema": "ade.ai-chat/0.1", "messages": msgs[-MAX_LOG:]})

    def _patch_log(self, job, **kv):
        with self.lock:
            msgs = self.log()
            for m in msgs:
                if m.get("job") == job and m.get("role") == "ai":
                    m.update(kv)
            self._write("ai-chat.json", {"schema": "ade.ai-chat/0.1", "messages": msgs[-MAX_LOG:]})

    def clear(self) -> dict:
        with self.lock:
            if self.busy():
                raise AIError("the assistant is working; stop it first")
            self.jobs.clear()
            (self.wdir / "host-job.json").unlink(missing_ok=True)
            self._write("ai-chat.json", {"schema": "ade.ai-chat/0.1", "messages": []})
        return self.status()

    def busy(self):
        return next((j["id"] for j in self.jobs.values() if j["status"] == "running"), None)

    def status(self) -> dict:
        lst = AP.listing(cli_info())
        return {"cli": cli_info(), "settings": self.settings(), "models": list(MODELS), "busy": self.busy(), "messages": self.log()[-80:],
                "readyJob": next((j["id"] for j in reversed(list(self.jobs.values())) if j["status"] == "done" and j.get("changes") and not j["applied"]), None),
                "providers": lst["providers"], "presets": lst["presets"]}

    # runs
    def start(self, doc, message, page=None, sel=()) -> dict:
        s = self.settings()
        if not s["enabled"]:
            raise AIError("the AI assistant is off: turn it on in the AI panel first")
        message = str(message or "").strip()
        if not message:
            raise AIError("write a message first")
        if len(message) > MAX_MESSAGE:
            raise AIError(f"the message is too long (at most {MAX_MESSAGE} characters)")
        probs = SITE.validate(doc)
        if probs:
            raise AIError("the current draft has problems; fix them first: " + "; ".join(probs[:3]))
        prov = AP.get(s["provider"])
        if not prov:
            raise AIError("the chosen AI connection no longer exists: choose another one")
        if prov.get("baseUrl") and prov["baseUrl"] != s["destinations"].get(prov["id"]):
            raise AIError("The endpoint changed. Confirm this destination before sending.")
        if prov["kind"] == "claude-code" and not find_cli():
            raise AIError("Claude Code (the `claude` command) was not found on this computer")
        if prov["kind"] == "codex" and not AP.find_codex():
            raise AIError("Codex (the `codex` command) was not found on this computer")
        if prov["kind"] in ("openai", "anthropic") and not s["model"]:
            raise AIError("choose a model for this connection first")
        with self.lock:
            if self.busy():
                raise AIError("the assistant is still working on the previous message")
            jid = "A-" + time.strftime("%H%M%S") + "-" + secrets.token_hex(2)
            history = [m for m in self.log() if m.get("text")][-HISTORY:]
            job = {"id": jid, "status": "running", "startedAt": time.time(), "message": message, "page": page,
                   "sel": [str(x) for x in list(sel or [])[:20]], "model": s["model"], "provider": prov["id"], "providerName": prov.get("name") if isinstance(prov.get("name"), str) else (prov.get("name") or ["", ""])[0],
                   "providerKind": prov["kind"],
                   "snapshot": copy.deepcopy(doc), "proc": None,
                   "attempt": 1, "cancel": False, "applied": False}
            self.jobs[jid] = job
            for old in [k for k, j in self.jobs.items() if j["status"] != "running"][:-10]:
                self.jobs.pop(old, None)
        self._append({"role": "user", "text": message, "at": time.strftime("%Y-%m-%dT%H:%M:%S"), "job": jid, "page": page})
        if prov["kind"] == "host":
            self._write("host-job.json", job)
            return self.view(jid)
        threading.Thread(target=self._work, args=(job, prov, history), daemon=True).start()
        return self.view(jid)

    def host_request(self):
        with self.lock:
            job = self.jobs.get(self.busy())
            if not job or job["providerKind"] != "host":
                return None
            doc = job["snapshot"]
            idx = _index(doc)
            selected = [idx[k][1] for k in job["sel"] if k in idx]
            page = SITE.page(doc, job["page"] if any(p["id"] == job["page"] for p in doc["pages"]) else doc["home"])
            return {"job": job["id"], "message": job["message"], "page": job["page"],
                    "selection": selected, "context": None if selected else page,
                    "pages": [{"id": p["id"], "title": p["title"]} for p in doc["pages"]],
                    "tables": {k: t["columns"] for k, t in (doc.get("data", {}).get("tables") or {}).items()}}

    def host_reply(self, jid, result):
        with self.lock:
            job = self.jobs.get(jid)
            if not job or job["providerKind"] != "host" or job["status"] != "running":
                raise AIError("This host task is closed or belongs to another session.")
            if not isinstance(result, dict) or not isinstance(result.get("reply"), str):
                raise AIError("A structured result with reply text is required.")
            out, bad = normalise(result)
            if bad:
                raise AIError(bad)
            new, info, problems = check(job["snapshot"], out)
            if problems:
                raise AIError("; ".join(problems[:4]))
            self._finish(job, "done", [], out=out, new=new, info=info)
            return self.view(jid)

    def _work(self, job, prov, history):
        ctx = self.context()
        out, problems, runs = None, None, []
        kind = prov["kind"]
        limit = CONTEXT_CHARS["cli"] if kind in ("claude-code", "codex") else CONTEXT_CHARS["local" if AP.is_local(prov) else "remote"]
        try:
            for attempt in (1, 2):
                job["attempt"] = attempt
                prompt = build_prompt(job["snapshot"], job["message"], history, job["page"], job["sel"], ctx.get("themes", []),
                                      ctx.get("icons", []), problems=problems, previous=out, envelope=kind == "codex", limit=limit)
                hold = lambda p: job.__setitem__("proc", p)  # noqa: E731  (lets “stop” end the run)
                if kind == "claude-code":
                    r = run_cli(find_cli(), job["model"], prompt, on_start=hold)
                elif kind == "codex":
                    r = AP.run_codex(job["model"], prompt, on_start=hold)
                else:
                    r = AP.run_http(prov, job["model"], SYSTEM_PROMPT, prompt, on_start=hold)
                r["meta"]["provider"] = prov["id"]
                runs.append(r["meta"])
                if job["cancel"]:
                    return self._finish(job, "cancelled", runs)
                if not r["ok"]:
                    return self._finish(job, "error", runs, code=r["code"], error=r["error"])
                out, bad = normalise(r["out"])
                if bad:
                    problems = [bad]
                    continue
                new, info, problems = check(job["snapshot"], out)
                if not problems:
                    return self._finish(job, "done", runs, out=out, new=new, info=info)
            self._finish(job, "error", runs, code="invalid", error="; ".join(problems[:4]), out=out)
        except Exception as e:  # noqa: BLE001  (a failed run must end the job, not the server)
            self._finish(job, "error", runs, code="error", error=f"{type(e).__name__}: {e}")

    def _finish(self, job, status, runs, code=None, error=None, out=None, new=None, info=None):
        # everything first, the status last: a poll between the two must never see "done" without the change
        reply = (out or {}).get("reply") if isinstance(out, dict) else None
        job.update(endedAt=time.time(), proc=None, code=code, error=error, runs=runs, info=info or {},
                   reply=str(reply)[:2000] if reply else None,
                   changes={k: out[k] for k in CHANGE_KEYS if out and out.get(k)} if status == "done" and new is not None else None,
                   summary=SITE.summary_diff(job["snapshot"], new)[:40] if new is not None else [])
        secs = round(job["endedAt"] - job["startedAt"], 1)
        tok = {"in": 0, "out": 0}
        for m in runs or []:
            t = m.get("tokens") or {}
            tok["in"] += int(t.get("input_tokens") or 0) + int(t.get("cache_read_input_tokens") or 0)
            tok["out"] += int(t.get("output_tokens") or 0)
        try:
            self._append({"role": "ai", "job": job["id"], "status": status, "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
                          "text": job["reply"] or "", "error": error, "code": code, "summary": job["summary"], "pages": job["info"].get("pages", []),
                          "changed": bool(job["changes"]), "model": job["model"], "provider": job.get("providerName"), "kind": job.get("providerKind"), "seconds": secs,
                          "tokens": tok if tok["in"] or tok["out"] else None})
            self._write(f"ai-runs/{job['id']}.json", {"schema": "ade.ai-run/0.1", "job": job["id"], "status": status, "code": code,
                                                    "error": error, "model": job["model"], "seconds": secs, "runs": runs,
                                                    "messageChars": len(job["message"]), "changes": sorted(job["changes"] or {})})
        except OSError:
            pass
        finally:
            job["status"] = status
            if job["providerKind"] == "host":
                self._write("host-job.json", job)

    def view(self, jid) -> dict:
        j = self.jobs.get(jid)
        if not j:
            raise KeyError(jid)
        end = j.get("endedAt") if j["status"] != "running" else time.time()
        return {"job": j["id"], "status": j["status"], "seconds": round(end - j["startedAt"], 1), "attempt": j["attempt"], "model": j["model"],
                "provider": j.get("providerName"),
                "reply": j.get("reply"), "error": j.get("error"), "code": j.get("code"), "changed": bool(j.get("changes")),
                "summary": j.get("summary", []), "pages": (j.get("info") or {}).get("pages", []), "applied": j["applied"]}

    def cancel(self, jid) -> dict:
        j = self.jobs.get(jid)
        if not j:
            raise KeyError(jid)
        if j["status"] == "running":
            if j["providerKind"] == "host":
                with self.lock:
                    if j["status"] == "running":
                        self._finish(j, "cancelled", [])
                return self.view(jid)
            j["cancel"] = True
            p = j.get("proc")
            if p:
                try:
                    p.kill()
                except OSError:
                    pass
        return self.view(jid)

    def apply(self, jid, doc) -> dict:
        """Merge a finished change onto the builder's current document (the person may have edited meanwhile)."""
        j = self.jobs.get(jid)
        if not j:
            raise KeyError(jid)
        if j["status"] != "done" or not j.get("changes"):
            raise AIError("this answer has no change to apply")
        if doc != j["snapshot"]:
            # Compare the edits the same patch produces on each base. Stable IDs let
            # unrelated edits coexist; overlapping field or ordering edits need review.
            proposed, _ = merge(j["snapshot"], j["changes"])
            rebased, _ = merge(doc, j["changes"])
            if changed_fields(j["snapshot"], proposed) != changed_fields(doc, rebased):
                raise AIError("The target changed during this task. Your edits are saved; resend on the current draft.")
        new, info = merge(doc, j["changes"], strict=False)
        probs = SITE.validate(new)
        if probs:
            raise AIError("the change no longer fits the draft (it was edited meanwhile): " + "; ".join(probs[:3]))
        snap = {p.get("id"): p for p in j["snapshot"].get("pages", [])}
        cur = {p.get("id"): p for p in doc.get("pages", [])}
        over = [pid for pid in info["replaced"] if pid in snap and pid in cur and snap[pid] != cur[pid]]
        j["applied"] = True
        if j["providerKind"] == "host":
            self._write("host-job.json", j)
        self._patch_log(jid, applied=True)
        return {"site": new, "pages": info["pages"], "ids": info["ids"], "skipped": info["skipped"],
                "overwritten": [cur[p].get("nav") or cur[p].get("title") or p for p in over], "summary": SITE.summary_diff(doc, new)[:40]}

    def mark(self, jid, undone) -> dict:
        self._patch_log(jid, undone=bool(undone))
        return {"ok": True}
