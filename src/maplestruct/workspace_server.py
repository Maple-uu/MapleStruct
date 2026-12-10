"""MapleStruct workspace server (Phase 08.1): the local HTTP back end of the interactive workspace GUI.

Scope and protections (see SECURITY.md, Phase 08.1):
- listens on 127.0.0.1 only; requests whose Host is not 127.0.0.1:<port> / localhost:<port> are refused (DNS rebinding);
- local session protection, not user authentication: a random token (in the launch URL and the runtime file, which
  only local processes able to read the project can see) is exchanged for an HttpOnly SameSite=Strict cookie;
- every write needs that cookie + a CSRF header derived from the token + a same-origin Origin + application/json;
- static files are served only from the session's own folders (site, design-system, previews, gallery, studio,
  screenshots) and the GUI folder; paths are resolved and must stay inside the root (no traversal, no dotfiles);
- the API is a fixed list of design operations on the existing session (no command execution, no arbitrary paths);
- the AI assistant (Phase 08.2, ai_assist.py / ai_providers.py) starts only fixed programs (the official Claude Code or Codex
  CLI found on this computer) with fixed flags and no tools, or calls the https API the person configured; a request only
  supplies the message text, a model name and connection settings (API keys are write-only and stored encrypted);
- writes to session.json are compare-and-swap on its hash (ETag): a stale GUI never overwrites CLI/Agent changes.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import http.server
import json
import os
import pathlib
import re
import secrets
import socketserver
import threading
import time
import urllib.parse

from . import __version__
from . import ai_assist as AI
from . import layout as LY
from . import session
from . import site as SITE
from . import site_themes as ST
from . import tasks as TQ

UI = pathlib.Path(__file__).with_name("workspace_ui")
MAX_BODY = 6 * 1024 * 1024
TYPES = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8", ".js": "text/javascript; charset=utf-8",
         ".json": "application/json; charset=utf-8", ".png": "image/png", ".svg": "image/svg+xml", ".woff2": "font/woff2",
         ".txt": "text/plain; charset=utf-8", ".jpg": "image/jpeg", ".webp": "image/webp", ".ico": "image/x-icon"}
UI_CSP = ("default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; "
          "frame-src 'self'; connect-src 'self'; font-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
# the canvas page is framed by the builder (same origin), unlike the other workspace pages
CANVAS_CSP = UI_CSP.replace("frame-ancestors 'none'", "frame-ancestors 'self'")
AREAS = {"site": "site", "design-system": "designSystem", "gallery": "gallery", "studio": "studio"}
IMAGE_MAGIC = ((b"\x89PNG\r\n\x1a\n", "png"), (b"\xff\xd8\xff", "jpg"))
MAX_IMAGE = 3 * 1024 * 1024


def etag_of(sdir) -> str:
    try:
        return hashlib.sha256((pathlib.Path(sdir) / "session.json").read_bytes()).hexdigest()[:20]
    except OSError:
        return "missing"


def session_id(sdir) -> str:
    return hashlib.sha256(str(pathlib.Path(sdir).resolve()).lower().encode()).hexdigest()[:16]


class Conflict(Exception):
    pass


class Workspace:
    """All state lives in the design session folder; this object only holds the server's secrets and a write lock."""

    def __init__(self, sdir, token=None):
        self.sdir = pathlib.Path(sdir).resolve()
        self.wdir = self.sdir / "workspace"
        self.token = token or secrets.token_urlsafe(32)
        self.csrf = hmac.new(self.token.encode(), b"ade-workspace-csrf", "sha256").hexdigest()
        self.lock = threading.RLock()
        self.last_seen = time.time()
        self.port = None
        if not (self.sdir / "session.json").is_file():
            raise FileNotFoundError(f"{self.sdir} has no session.json (create one with `ade start` or `session init`)")
        self.ai = AI.Assistant(self.wdir, self._ai_context)  # Phase 08.2 (D-105): chat with Claude through the local Claude Code CLI

    def _ai_context(self):
        icons = []
        try:
            from . import cli
            text = (cli._p(self.sdir, session.load(self.sdir), "site") / "icons.js").read_text(encoding="utf-8")
            icons = re.findall(r"^\s*([a-z][a-z0-9-]*):", text, re.M)
        except (OSError, TypeError, AttributeError):
            pass
        return {"themes": ST.builder_list(), "icons": icons}

    # ---------------- paths ----------------
    def _paths(self, st=None):
        from . import cli
        st = st or session.load(self.sdir)
        roots = {a: cli._p(self.sdir, st, k) for a, k in AREAS.items()}
        roots["design-session/preview"] = self.sdir / "preview"
        roots["design-session/assets"] = self.sdir / "assets"  # Phase 08.2: images placed in the site (checked bytes, hashed names)
        shots = cli._p(self.sdir, st, "shots")
        roots["screenshots"] = shots.parent if shots else None
        return {k: v for k, v in roots.items() if v}

    def static(self, area, rel) -> pathlib.Path | None:
        root = UI if area == "ui" else self._paths().get(area)
        if not root or not rel or "\\" in rel or "\x00" in rel or rel.startswith("/"):
            return None
        parts = rel.split("/")
        if any(p in ("", ".", "..") or p.startswith(".") or ":" in p for p in parts):
            return None
        p = (root / rel).resolve()
        try:
            p.relative_to(root.resolve())
        except ValueError:
            return None
        return p if p.is_file() and p.suffix.lower() in TYPES else None

    # ---------------- state ----------------
    def _json(self, p, default=None):
        try:
            return json.loads(pathlib.Path(p).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return default

    def state(self) -> dict:
        st = session.load(self.sdir)
        from . import cli
        d = cli._p(self.sdir, st, "design")
        brief = self._json(d / "brief.json", {}) if d else {}
        head = session.head_config(st)
        pend = st["pending"]
        props = sorted((self.wdir / "proposals").glob("P-*.json")) if (self.wdir / "proposals").is_dir() else []
        sk = sorted((self.wdir / "sketches").glob("S-*.json")) if (self.wdir / "sketches").is_dir() else []
        return {
            "app": "ade-workspace", "version": __version__, "etag": etag_of(self.sdir), "csrf": self.csrf,
            "project": {"name": (brief.get("project") or {}).get("name") or self.sdir.parent.name,
                        "id": st.get("context", {}).get("project"), "sessionDir": str(self.sdir)},
            "head": st["head"], "redo": st.get("redo", []),
            "headConfig": head, "headLayout": (head or {}).get("layout"),
            "pending": None if not pend else {k: pend.get(k) for k in ("changeId", "kind", "base", "note", "source", "createdAt", "contrastMin")}
            | {"diff": pend.get("diff", [])[:80], "config": pend["config"]},
            "versions": [{k: v.get(k) for k in ("versionId", "parent", "kind", "note", "approvedAt", "approvedBy", "userConfirmed", "changeId")}
                         | {"hasLayout": bool(v["config"].get("layout")), "template": v["config"].get("template")} for v in st["versions"]],
            "candidates": [{k: c.get(k) for k in ("candidateId", "templateId", "name", "rank", "score")} | {"params": c.get("params")}
                           for c in st["candidates"]],
            "locks": st["locks"], "brandLocks": st.get("brandLocks", []),
            "draft": self._json(self.wdir / "draft.json"),
            "manifest": LY.MANIFEST, "defaultLayout": LY.default_layout(), "devices": {"desktop": 1280, "tablet": 820, "mobile": 390}, "breakpoints": LY.BREAKPOINTS,
            "columns": LY.COLUMNS, "tokens": list(LY.TOKENS),
            "tasks": TQ.listing(self.sdir),
            "proposals": [self._json(p) for p in props][-30:],
            "sketches": [p.stem for p in sk][-50:],
            "log": st["log"][-25:],
            "layoutCss": {"head": LY.css((head or {}).get("layout")), "pending": LY.css(pend["config"].get("layout")) if pend else None},
            # Phase 08.2: the site document — approved, pending and the autosaved draft — plus the format the builder edits
            "site": {"head": (head or {}).get("site"), "pending": pend["config"].get("site") if pend else None,
                     "draft": self._json(self.wdir / "site-draft.json"), "registry": SITE.registry(),
                     "scenarios": self._scenarios(), "themes": ST.builder_list()},
        }

    def _scenarios(self):
        """Demo scenarios the site folder offers for “start from the demo pages” (read from content.js, no code run)."""
        try:
            from . import cli
            f = cli._p(self.sdir, session.load(self.sdir), "site") / "content.js"
            text = f.read_text(encoding="utf-8")
        except (OSError, TypeError, AttributeError):
            return []
        out = []
        for m in re.finditer(r'^\s*S\.(\w+) = \{\s*\n?\s*better:[^\n]*?label: \["([^"]*)", "([^"]*)"\]', text, re.M):
            out.append({"id": m.group(1), "en": m.group(2), "zh": m.group(3)})
        return out

    # ---------------- writes ----------------
    def _cas(self, expected, fn):
        """Load → check ETag → change → save + re-render previews (the same path as the CLI)."""
        from . import cli
        with self.lock:
            if expected != etag_of(self.sdir):
                raise Conflict(etag_of(self.sdir))
            st = session.load(self.sdir)
            before = st["head"]
            res = fn(st)
            out = cli._refresh(st, self.sdir, before)
            return {"result": res, "refreshed": sorted(k for k in out if out[k]), "etag": etag_of(self.sdir)}

    def _by(self):
        from . import config
        try:
            prof = config.resolve(self.sdir.parent)["values"]["profile"]
        except Exception:  # noqa: BLE001  (a broken user config must not block the GUI)
            prof = "local-user"
        return f"{prof} (MapleStruct workspace)"

    def _next(self, sub, prefix):
        d = self.wdir / sub
        d.mkdir(parents=True, exist_ok=True)
        nums = [int(p.stem[2:]) for p in d.glob(f"{prefix}-*.json") if p.stem[2:].isdigit()]
        return d, f"{prefix}-{(max(nums) + 1 if nums else 1):03d}"

    def _save(self, path, obj):
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(f".{os.getpid()}.{threading.get_ident()}.tmp")
        tmp.write_text(json.dumps(obj, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        os.replace(tmp, path)

    def action(self, name, b) -> dict:
        e = b.get("etag")
        if name == "seed-site":
            with self.lock:
                st = session.load(self.sdir)
                if st.get("pending") or (session.head_config(st) or {}).get("site") or (self.wdir / "site-draft.json").exists():
                    raise ValueError("A design already exists. Use the GUI host handoff to edit it.")
                return self.action("site-draft", {"site": b.get("site"), "origin": "host", "baseHead": st["head"]})
        if name == "site-draft":  # autosave of the builder: validated, kept next to the session, never approved by itself
            doc = b.get("site")
            probs = SITE.validate(doc)
            if probs:
                raise ValueError("; ".join(probs[:6]))
            with self.lock:
                current = self._json(self.wdir / "site-draft.json", {})
                if "baseRevision" in b and b["baseRevision"] != current.get("revision"):
                    raise Conflict(etag_of(self.sdir))
                if "baseRevision" in b and "baseHead" in b:
                    st = session.load(self.sdir)
                    if b["baseHead"] != st["head"] or b.get("basePending") != (st.get("pending") or {}).get("changeId"):
                        raise Conflict(etag_of(self.sdir))
                revision = secrets.token_hex(12)
                d = {"revision": revision, "schema": "ade.site-draft/0.1", "site": doc, "baseHead": b.get("baseHead"), "basePending": b.get("basePending"),
                     "savedAt": time.strftime("%Y-%m-%dT%H:%M:%S"), "origin": str(b.get("origin", ""))[:40]}
                self._save(self.wdir / "site-draft.json", d)
            return {"saved": True, "revision": revision, "savedAt": d["savedAt"], "warnings": SITE.lint(doc)[:20]}
        if name == "site-draft-discard":
            with self.lock:
                current = self._json(self.wdir / "site-draft.json", {})
                if "baseRevision" in b and b["baseRevision"] != current.get("revision"):
                    raise Conflict(etag_of(self.sdir))
                (self.wdir / "site-draft.json").unlink(missing_ok=True)
            return {"discarded": True}
        if name == "propose-site":
            with self.lock:
                current = self._json(self.wdir / "site-draft.json", {})
                if "baseRevision" in b and b["baseRevision"] != current.get("revision"):
                    raise Conflict(etag_of(self.sdir))
                r = self._cas(e, lambda st: session.propose_site(st, b.get("site"), source="user (workspace)", note=str(b.get("note", ""))[:500])["changeId"])
                (self.wdir / "site-draft.json").unlink(missing_ok=True)
            return r
        if name == "asset-upload":
            return self._asset(b)
        if name == "site-validate":
            SITE.check(b.get("site"))
            return {"valid": True}
        if name == "data-parse":  # CSV / Excel upload → preview for field mapping (nothing is stored until the user applies it)
            from .deployment import tabular
            data = b.get("data")
            if not isinstance(data, str) or len(data) > tabular.MAX_BYTES * 4 // 3 + 64:
                raise ValueError("file: base64 data, at most 8 MB")
            try:
                raw = base64.b64decode(data.split(",", 1)[-1] if data.startswith("data:") else data, validate=True)
            except (ValueError, TypeError):
                raise ValueError("file: not valid base64")
            try:
                out = tabular.read(raw, str(b.get("name", ""))[:200], b.get("sheet") or None)
            except (tabular.TableFileError, ValueError, KeyError, IndexError) as exc:  # a damaged file is the user's problem to see, not a 500
                raise ValueError(str(exc) or "The file could not be read.")
            out["total"] = len(out["rows"])
            if isinstance(b.get("mapping"), dict) and isinstance(b.get("columns"), list):  # second step: typed records + per-cell problems
                cols = [c for c in b["columns"] if isinstance(c, dict) and isinstance(c.get("key"), str)][:60]
                try:
                    records, problems = tabular.map_rows(out, {str(k): str(v) for k, v in b["mapping"].items() if v}, cols)
                except tabular.TableFileError as exc:
                    raise ValueError(str(exc))
                for rec in records:  # line breaks and tabs inside a cell would not pass the design check
                    for k, v in rec.items():
                        if isinstance(v, str):
                            rec[k] = SITE.CTRL.sub(" ", v)
                for c in cols:  # a status cell may hold the label people see (“进行中”) or the stored key
                    if c.get("type") != "status":
                        continue
                    known = {str(s.get("key")): s.get("key") for s in c.get("statuses") or []} | {str(s.get("label")): s.get("key") for s in c.get("statuses") or []}
                    for n, rec in enumerate(records, start=2):
                        v = rec.get(c["key"])
                        if v in ("", None):
                            continue
                        if str(v) in known:
                            rec[c["key"]] = known[str(v)]
                        else:
                            problems.append({"row": n, "column": c.get("label") or c["key"], "value": str(v)[:60], "error": "unknown status"})
                out |= {"records": records, "problems": problems[:200], "problemCount": len(problems)}
            return out
        if name == "app-report":  # functional status of every component of the given (draft) design
            from .deployment import contract
            doc = b.get("site")
            SITE.check(doc)
            return contract.report(doc) | {"lint": SITE.lint(doc)[:40]}
        if name == "modules":  # the module catalog of the "new system" dialog
            from . import compose
            return {"modules": compose.catalog(b.get("lang") or "zh")}
        if name == "compose":  # a complete new system from modules (the same composer the AI uses)
            from . import compose
            return {"site": compose.compose(b.get("plan") or {}, b.get("lang") or "zh", b.get("theme") or None)}
        if name == "app-spec":  # the machine-readable specification a host AI implements from
            from . import app_spec
            return app_spec.build(b.get("site"))
        if name == "ai-status":
            return self.ai.status()
        if name == "ai-settings":
            return self.ai.set_settings(b)
        if name == "ai-chat":
            return self.ai.start(b.get("site"), b.get("message"), page=b.get("page"), sel=b.get("sel") or [])
        if name == "host-next":
            return {"request": self.ai.host_request()}
        if name == "host-reply":
            return self.ai.host_reply(str(b.get("job")), b.get("result"))
        if name == "ai-job":
            return self.ai.view(str(b.get("job", "")))
        if name == "ai-cancel":
            return self.ai.cancel(str(b.get("job", "")))
        if name == "ai-apply":
            return self.ai.apply(str(b.get("job", "")), b.get("site"))
        if name == "ai-undone":
            return self.ai.mark(str(b.get("job", "")), b.get("undone", True))
        if name == "ai-clear":
            return self.ai.clear()
        if name == "ai-provider-save":  # D-107: connect any model (the API key is write-only)
            saved = AI.AP.save(b)
            return self.ai.status() | {"saved": saved["id"]}
        if name == "ai-provider-delete":
            AI.AP.delete(str(b.get("id", "")))
            return self.ai.status()
        if name == "ai-models":
            prov = AI.AP.get(str(b.get("id", "")))
            if not prov:
                raise KeyError(b.get("id"))
            return AI.AP.list_models(prov)
        if name == "draft":
            lay = b.get("layout")
            probs = LY.validate(lay)
            if probs:
                raise ValueError("; ".join(probs[:6]))
            ops = b.get("ops") or []
            if not isinstance(ops, list) or len(ops) > 100 or not all(isinstance(o, dict) and set(o) <= {"scope", "param", "value"} for o in ops):
                raise ValueError("ops: up to 100 {scope, param, value} operations")
            with self.lock:
                d = {"schema": "ade.workspace-draft/0.1", "layout": lay, "ops": ops, "baseHead": b.get("baseHead"), "baseEtag": e,
                     "savedAt": time.strftime("%Y-%m-%dT%H:%M:%S"), "note": str(b.get("note", ""))[:500]}
                self._save(self.wdir / "draft.json", d)
            return {"saved": True, "savedAt": d["savedAt"]}
        if name == "draft-discard":
            with self.lock:
                (self.wdir / "draft.json").unlink(missing_ok=True)
            return {"discarded": True}
        if name == "propose-layout":
            ops = b.get("ops") or None
            if ops is not None and (not isinstance(ops, list) or len(ops) > 100):
                raise ValueError("ops: up to 100 parameter operations")
            r = self._cas(e, lambda st: session.propose_layout(st, b.get("layout"), source="user (workspace)", note=str(b.get("note", ""))[:500], ops=ops)["changeId"])
            (self.wdir / "draft.json").unlink(missing_ok=True)
            return r
        if name == "propose-params":
            ops = b.get("ops")
            if not isinstance(ops, list) or not 1 <= len(ops) <= 100:
                raise ValueError("ops: 1…100 parameter operations")
            return self._cas(e, lambda st: session.propose(st, ops, source="user (workspace)", note=str(b.get("note", ""))[:500])["changeId"])
        if name == "select":
            takes = [(t[0], list(t[1])) for t in b.get("take", [])]
            return self._cas(e, lambda st: session.select(st, str(b.get("candidate")), takes, source="user (workspace)")["changeId"])
        if name == "accept":
            if b.get("confirm") is not True:
                raise ValueError("approval needs the user's explicit confirmation")
            return self._cas(e, lambda st: session.accept(st, self._by(), note=str(b.get("note", ""))[:500], user_confirmed=True)["versionId"])
        if name == "reject":
            return self._cas(e, lambda st: session.reject(st, self._by(), reason=str(b.get("reason", ""))[:500])["changeId"])
        if name in ("undo", "redo"):
            return self._cas(e, lambda st: getattr(session, name)(st, self._by()))
        if name == "rollback":
            return self._cas(e, lambda st: session.rollback(st, str(b.get("version")), source="user (workspace)")["changeId"])
        if name == "lock":
            return self._cas(e, lambda st: session.lock(st, str(b.get("scope")), str(b.get("param")), str(b.get("reason", "set in workspace"))[:300], self._by())["lockId"])
        if name == "unlock":
            return self._cas(e, lambda st: session.unlock(st, str(b.get("lockId")), self._by(), confirm=b.get("confirm") is True)["lockId"])
        if name == "export":
            from . import cli
            with self.lock:
                st = session.load(self.sdir)
                if not st["head"]:
                    raise ValueError("nothing approved yet: approve a design before exporting")
                cli._export(st, self.sdir)
            return {"exported": st["head"], "to": str(cli._p(self.sdir, st, "designSystem"))}
        if name == "sketch-save":
            sk = b.get("sketch")
            probs = LY.validate_sketch(sk)
            if probs:
                raise ValueError("; ".join(probs[:6]))
            with self.lock:
                d, sid = self._next("sketches", "S")
                sk = dict(sk, id=sid, savedAt=time.strftime("%Y-%m-%dT%H:%M:%S"))
                self._save(d / f"{sid}.json", sk)
            return {"sketchId": sid}
        if name == "sketch-convert":
            return self._convert(b)
        if name == "proposal-status":
            pid = str(b.get("id", ""))
            if not re.match(r"^P-\d{3,6}$", pid) or b.get("status") not in ("accepted", "rejected", "open"):
                raise ValueError("id P-### and status accepted|rejected|open")
            with self.lock:
                p = self.wdir / "proposals" / f"{pid}.json"
                pr = self._json(p)
                if not pr:
                    raise ValueError(f"unknown proposal {pid}")
                pr["status"], pr["chosen"] = b["status"], b.get("candidate")
                pr.setdefault("history", []).append({"at": time.strftime("%Y-%m-%dT%H:%M:%S"), "status": b["status"], "candidate": b.get("candidate")})
                self._save(p, pr)
            return {"proposal": pr}
        if name == "task-create":
            shot = b.get("screenshot")
            ref = None
            if shot:
                if not (isinstance(shot, str) and shot.startswith("data:image/png;base64,") and len(shot) < 4_500_000):
                    raise ValueError("screenshot must be a PNG data URL under 3 MB")
                raw = base64.b64decode(shot.split(",", 1)[1], validate=True)
                if raw[:8] != b"\x89PNG\r\n\x1a\n":
                    raise ValueError("screenshot is not a PNG")
                d = self.wdir / "screens"
                d.mkdir(parents=True, exist_ok=True)
                ref = f"workspace/screens/{hashlib.sha256(raw).hexdigest()[:16]}.png"
                (self.sdir / ref).write_bytes(raw)
            st = session.load(self.sdir)
            with self.lock:
                t = TQ.create(self.sdir, kind=str(b.get("kind")), project=st.get("context", {}).get("project"), page=str(b.get("page", "")),
                              selection=b.get("selection") or [], version=st["head"], instruction=str(b.get("instruction", "")),
                              sketch=b.get("sketchId"), screenshot=ref)
            return {"task": t}
        if name == "interpret":  # deterministic natural-language → design parameters (no AI model)
            from . import intent
            return {"intent": intent.parse(str(b.get("text", ""))[:1000])}
        if name == "svg-import":
            return {"decoration": LY.sanitize_svg(b.get("svg"), dec_id=str(b.get("id", "imported")), anchor=b.get("anchor"))}
        raise KeyError(name)

    def _asset(self, b):
        """Store an image for the site: PNG / JPEG / WebP only (checked by their bytes, not the file name), at most 3 MB,
        saved under a content hash so nothing the user named reaches the file system."""
        data = b.get("data")
        if not isinstance(data, str) or len(data) > MAX_IMAGE * 4 // 3 + 64:
            raise ValueError("image: base64 data, at most 3 MB")
        if data.startswith("data:"):
            data = data.split(",", 1)[-1]
        try:
            raw = base64.b64decode(data, validate=True)
        except (ValueError, TypeError):
            raise ValueError("image: not valid base64")
        if not raw or len(raw) > MAX_IMAGE:
            raise ValueError("image: empty or larger than 3 MB")
        ext = next((x for m, x in IMAGE_MAGIC if raw.startswith(m)), None)
        if not ext and raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
            ext = "webp"
        if not ext:
            raise ValueError("image: only PNG, JPEG and WebP pictures can be placed (SVG goes through the drawing import)")
        name = hashlib.sha256(raw).hexdigest()[:24] + "." + ext
        with self.lock:
            d = self.sdir / "assets"
            d.mkdir(exist_ok=True)
            if not (d / name).exists():
                tmp = d / f".{name}.{os.getpid()}.tmp"
                tmp.write_bytes(raw)
                os.replace(tmp, d / name)
        return {"src": "asset:" + name, "bytes": len(raw)}

    def _convert(self, b):
        sid = str(b.get("sketchId", ""))
        if not re.match(r"^S-\d{3,6}$", sid):
            raise ValueError("sketchId S-###")
        sk = self._json(self.wdir / "sketches" / f"{sid}.json")
        if not sk:
            raise ValueError(f"unknown sketch {sid}")
        mode = b.get("mode")
        if mode == "decoration":
            rect = b.get("anchorRect")
            if not (isinstance(rect, list) and len(rect) == 4 and all(isinstance(x, (int, float)) for x in rect)):
                raise ValueError("anchorRect [x, y, w, h] in page px")
            anchor = str(b.get("anchor"))
            LY.page_nodes(sk["page"])["nodes"][anchor]  # KeyError → refused below
            cands = [{"label": d["name"], "decoration": d} for d in LY.sketch_to_decorations(sk, anchor, rect, prefix=f"{sid.lower()}")]
        elif mode == "layout":
            cur = b.get("currentLayout")
            cands = LY.sketch_to_layout(sk, cur, sk["page"])
        else:
            raise ValueError("mode decoration|layout")
        with self.lock:
            d, pid = self._next("proposals", "P")
            pr = {"schema": "ade.workspace-proposal/0.1", "id": pid, "kind": mode, "page": sk["page"], "sketchId": sid,
                  "method": "local (deterministic, no AI)", "note": sk.get("note", ""), "candidates": cands, "status": "open",
                  "createdAt": time.strftime("%Y-%m-%dT%H:%M:%S")}
            self._save(d / f"{pid}.json", pr)
        return {"proposal": pr}


# ------------------------------------------------------------------------------------------------------------------
class Handler(http.server.BaseHTTPRequestHandler):
    server_version = "ADE-Workspace"
    sys_version = ""
    ws: Workspace = None  # set per server

    def log_message(self, fmt, *args):  # quiet: the log file only records errors
        pass

    # ---- helpers ----
    def _send(self, code, body=b"", ctype="application/json; charset=utf-8", headers=None):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cache-Control", "no-store")
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _j(self, code, obj):
        self._send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"))

    def _host_ok(self):
        port = self.server.server_address[1]
        return self.headers.get("Host", "") in (f"127.0.0.1:{port}", f"localhost:{port}")

    def _origin_ok(self):
        port = self.server.server_address[1]
        o = self.headers.get("Origin")
        return o is None or o in (f"http://127.0.0.1:{port}", f"http://localhost:{port}")

    def _cookie_name(self):
        return f"ade_ws_{self.server.server_address[1]}"

    def _authed(self):
        for part in self.headers.get("Cookie", "").split(";"):
            k, _, v = part.strip().partition("=")
            if k == self._cookie_name() and hmac.compare_digest(v, self.ws.token):
                return True
        tok = self.headers.get("X-ADE-Token")  # local tools (status/stop) that read the runtime file
        return bool(tok) and hmac.compare_digest(tok, self.ws.token)

    # ---- GET ----
    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        self.ws.last_seen = time.time()
        if not self._host_ok():
            return self._j(421, {"error": "host not allowed"})
        u = urllib.parse.urlsplit(self.path)
        path = urllib.parse.unquote(u.path)
        if path == "/api/ping":
            return self._j(200, {"app": "ade-workspace", "version": __version__, "session": session_id(self.ws.sdir)})
        if path == "/favicon.ico":  # the product icon (public: it is the same for everyone)
            return self._send(200, (UI / "favicon.ico").read_bytes(), TYPES[".ico"], {"Cache-Control": "max-age=86400"})
        q = urllib.parse.parse_qs(u.query)
        if path == "/" and "t" in q:
            if hmac.compare_digest(q["t"][0], self.ws.token):
                return self._send(303, b"", headers={"Location": "/", "Set-Cookie": f"{self._cookie_name()}={self.ws.token}; HttpOnly; SameSite=Strict; Path=/"})
            return self._send(403, b"Invalid workspace link. Run `maplestruct design workspace open` again.", "text/plain; charset=utf-8")
        if not self._authed():
            return self._send(401, b"This MapleStruct workspace is protected. Open it with the link printed by `maplestruct design workspace open`.",
                              "text/plain; charset=utf-8")
        if path == "/api/export-app":
            from .site_export import application
            approved = (session.head_config(session.load(self.ws.sdir)) or {}).get("site")
            if not approved:
                return self._j(409, {"error": "Approve a site version before exporting."})
            try:
                return self._send(200, application(approved, self.ws.static), "application/zip",
                                  {"Content-Disposition": 'attachment; filename="management-app.zip"'})
            except (ValueError, OSError) as exc:
                return self._j(400, {"error": str(exc)})
        if path == "/api/state":
            try:
                return self._j(200, self.ws.state())
            except Exception as e:  # noqa: BLE001
                return self._j(500, {"error": f"{type(e).__name__}: {e}"})
        if path == "/api/etag":
            return self._j(200, {"etag": etag_of(self.ws.sdir), "draftRevision": _mtime(self.ws.wdir / "site-draft.json"), "tasks": _mtime(self.ws.wdir / "tasks"), "proposals": _mtime(self.ws.wdir / "proposals")})
        if path.startswith("/api/sketch/"):
            sid = path.rsplit("/", 1)[-1]
            p = self.ws.wdir / "sketches" / f"{sid}.json"
            if re.match(r"^S-\d{3,6}$", sid) and p.is_file():
                return self._send(200, p.read_bytes())
            return self._j(404, {"error": "unknown sketch"})
        if path in ("/", "/index.html", "/builder"):  # Phase 08.2: the site builder is the workspace
            f = UI / "builder.html"
            return self._send(200, f.read_bytes(), TYPES[".html"], {"Content-Security-Policy": UI_CSP})
        if path == "/classic":  # the Phase 08.1 layout workspace (kept for its decorations, sketches and Agent tasks)
            f = UI / "index.html"
            return self._send(200, f.read_bytes(), TYPES[".html"], {"Content-Security-Policy": UI_CSP})
        if path.startswith("/ui/"):
            f = self.ws.static("ui", path[4:])
        elif path.startswith("/p/"):
            rest = path[3:]
            area = next((a for a in sorted(self.ws._paths(), key=len, reverse=True) if rest.startswith(a + "/")), None)
            f = self.ws.static(area, rest[len(area) + 1:]) if area else None
        else:
            f = None
        if not f:
            # Design systems exported before 0.11 (or not yet exported) have no layout files: serve the neutral ones.
            if path == "/p/design-system/layout.css":
                return self._send(200, LY.css(None).encode(), TYPES[".css"], {"Content-Security-Policy": "frame-ancestors 'self'"})
            if path == "/p/design-system/layout.js":
                return self._send(200, b"window.ADE_LAYOUT = null;\n", TYPES[".js"], {"Content-Security-Policy": "frame-ancestors 'self'"})
            return self._send(404, b"not found\n", "text/plain; charset=utf-8", {})
        hdr = {"Content-Security-Policy": CANVAS_CSP if path == "/ui/canvas.html" else UI_CSP} if path.startswith("/ui/") and f.suffix == ".html" else {"Content-Security-Policy": "frame-ancestors 'self'"}
        return self._send(200, f.read_bytes(), TYPES[f.suffix.lower()], hdr)

    # ---- POST ----
    def do_POST(self):
        self.ws.last_seen = time.time()
        if not self._host_ok():
            return self._j(421, {"error": "host not allowed"})
        if not self._authed():
            return self._j(401, {"error": "not signed in to this workspace"})
        if not self._origin_ok():
            return self._j(403, {"error": "cross-origin request refused"})
        path = urllib.parse.urlsplit(self.path).path
        if path == "/api/shutdown" and self.headers.get("X-ADE-Token"):
            self._j(200, {"stopping": True})
            threading.Thread(target=self.server.shutdown, daemon=True).start()
            return
        if not hmac.compare_digest(self.headers.get("X-ADE-CSRF", ""), self.ws.csrf):
            return self._j(403, {"error": "missing or wrong CSRF token"})
        if not self.headers.get("Content-Type", "").startswith("application/json"):
            return self._j(415, {"error": "JSON only"})
        n = int(self.headers.get("Content-Length") or 0)
        if n > MAX_BODY:
            return self._j(413, {"error": "request too large"})
        try:
            body = json.loads(self.rfile.read(n) or b"{}")
            if not isinstance(body, dict):
                raise ValueError("body must be a JSON object")
        except (ValueError, json.JSONDecodeError) as e:
            return self._j(400, {"error": f"bad JSON: {e}"})
        if not path.startswith("/api/"):
            return self._j(404, {"error": "not found"})
        try:
            return self._j(200, self.ws.action(path[5:], body))
        except Conflict as c:
            return self._j(409, {"error": "The design changed outside this window (CLI, Agent or another window). Nothing was overwritten.",
                                 "etag": str(c)})
        except session.LockConflict as e:
            return self._j(409, {"error": str(e), "lockConflicts": e.conflicts})
        except KeyError as e:
            return self._j(404, {"error": f"unknown action or id {e}"})
        except (ValueError, session.SessionError, LY.LayoutError, TQ.TaskError, SITE.SiteError, AI.AIError, AI.AP.ProviderError) as e:
            return self._j(400, {"error": str(e)})
        except Exception as e:  # noqa: BLE001
            return self._j(500, {"error": f"{type(e).__name__}: {e}"})


def _mtime(p):
    try:
        return max([p.stat().st_mtime] + [q.stat().st_mtime for q in p.iterdir()]) if p.is_dir() else p.stat().st_mtime_ns
    except OSError:
        return 0


class _Server(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = False


def make_server(sdir, port=0, token=None):
    ws = Workspace(sdir, token)
    handler = type("BoundHandler", (Handler,), {"ws": ws})
    srv = _Server(("127.0.0.1", port), handler)
    ws.port = srv.server_address[1]
    return srv, ws


def runtime_path(sdir) -> pathlib.Path:
    return pathlib.Path(sdir).resolve() / "workspace" / "server.json"


def serve(sdir, port=0, idle=3600):
    """Run until stopped or idle (no request for `idle` seconds). Writes and removes the runtime file."""
    srv, ws = make_server(sdir, port)
    rt = runtime_path(sdir)
    info = {"schema": "ade.workspace-runtime/0.1", "pid": os.getpid(), "port": ws.port, "token": ws.token,
            "url": f"http://127.0.0.1:{ws.port}/", "session": session_id(sdir), "version": __version__,
            "startedAt": time.strftime("%Y-%m-%dT%H:%M:%S")}
    ws._save(rt, info)

    def watchdog():
        while True:
            time.sleep(min(30, max(1, idle / 4)))
            if time.time() - ws.last_seen > idle:
                srv.shutdown()
                return
    threading.Thread(target=watchdog, daemon=True).start()
    try:
        srv.serve_forever(poll_interval=0.25)
    finally:
        srv.server_close()
        try:
            cur = json.loads(rt.read_text(encoding="utf-8"))
            if cur.get("pid") == os.getpid():
                rt.unlink()
        except (OSError, json.JSONDecodeError):
            pass
