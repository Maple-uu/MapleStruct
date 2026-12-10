"""Parameter-registry tooling (Phase 03.2): compatibility check of stored designs and file migration with backup/rollback.

check(paths)    — every approved version (hash + validity + compile), pending change and candidate of a session, every
                  template of a library directory, or a single config file is validated against the LIVE registry
                  (after read-time upgrade). Nothing is written.
migrate(dir)    — template/config JSON files in a directory are rewritten to the live registry version. Dry run by
                  default; --apply makes a timestamped backup (+ manifest with before/after hashes) first, validates the
                  result and restores the backup automatically if validation fails. rollback(dir) restores the latest
                  backup, refusing if a file was changed after the migration (unless forced).
Session files are never migrated: approved versions are immutable and upgraded only when read (params.upgrade).
"""
from __future__ import annotations

import datetime
import hashlib
import json
import pathlib
import shutil

from . import params as P
from . import session as S
from . import templates, theme

BACKUPS = ".ade-migrations"


def _sha(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _config_problems(cfg: dict) -> list[str]:
    cfg = P.upgrade(cfg)
    probs = []
    try:
        P.normalize(cfg.get("global", {}))
    except ValueError as e:
        probs.append(f"global: {e}")
    for kind, key in (("page", "pages"), ("component", "components")):
        for name, over in cfg.get(key, {}).items():
            for prm, val in over.items():
                probs += [f"{kind}:{name}: {m}" for m in P.check_op({"scope": f"{kind}:{name}", "param": prm, "value": val})]
    if not probs:
        try:
            theme.compile(cfg)
        except ValueError as e:
            probs.append(f"compile: {str(e)[:200]}")
    return probs


def check(paths) -> dict:
    items = []
    for p in map(pathlib.Path, paths):
        if (p / "session.json").exists():
            st = S.load(p)
            for msg in S.verify(st):
                items.append({"path": str(p), "item": msg.split(":")[0], "kind": "version-hash", "problems": [msg]})
            for v in st["versions"]:
                items.append({"path": str(p), "item": v["versionId"], "kind": "approved-version", "problems": _config_problems(v["config"])})
            if st.get("pending"):
                items.append({"path": str(p), "item": st["pending"]["changeId"], "kind": "pending", "problems": _config_problems(st["pending"]["config"])})
            for c in st["candidates"]:
                items.append({"path": str(p), "item": c["candidateId"], "kind": "candidate",
                              "problems": _config_problems({"global": c["params"], "pages": {}, "components": {}})})
        elif p.is_dir():
            found = templates.load(p)
            if not found:
                items.append({"path": str(p), "item": p.name, "kind": "unknown",
                              "problems": ["directory holds no session.json or templates; pass the session/template directory itself"]})
            for t in found:
                probs = templates.validate([t]) + _config_problems({"global": t["params"], "pages": {}, "components": {},
                                                                  "registryVersion": t.get("registryVersion", 1)})
                items.append({"path": str(p), "item": t["templateId"], "kind": "template", "problems": probs})
        elif p.suffix == ".json":
            cfg = json.loads(p.read_text(encoding="utf-8-sig"))
            cfg = cfg.get("config", cfg)
            items.append({"path": str(p), "item": p.name, "kind": "config", "problems": _config_problems(cfg)})
        else:
            items.append({"path": str(p), "item": p.name, "kind": "unknown", "problems": ["not a session, template directory or config"]})
    return {"registryVersion": P.META["registryVersion"], "checked": len(items),
            "failed": [i for i in items if i["problems"]], "ok": not any(i["problems"] for i in items),
            "summary": {k: sum(1 for i in items if i["kind"] == k) for k in sorted({i["kind"] for i in items})}}


def _targets(d: pathlib.Path) -> list[pathlib.Path]:
    return [f for f in sorted(d.glob("*.json")) if f.name != "library.json"]


def plan(d) -> list[dict]:
    out = []
    for f in _targets(pathlib.Path(d)):
        doc = json.loads(f.read_text(encoding="utf-8-sig"))
        if "params" in doc:
            cfg = {"global": doc["params"], "registryVersion": doc.get("registryVersion", 1)}
        elif "global" in doc:
            cfg = doc
        else:
            continue
        up = P.upgrade(cfg)
        if up is not cfg and up != cfg:
            out.append({"file": f.name, "from": cfg.get("registryVersion", 1), "to": P.META["registryVersion"],
                        "before": cfg.get("global"), "after": up.get("global")})
    return out


def migrate(d, apply: bool = False) -> dict:
    d = pathlib.Path(d)
    todo = plan(d)
    if not apply or not todo:
        return {"applied": False, "changes": todo}
    stamp = datetime.datetime.now().strftime("%Y%m%dT%H%M%S%f")
    bdir = d / BACKUPS / stamp
    bdir.mkdir(parents=True)
    manifest = {"schema": "ade.registry-migration/0.1", "at": stamp, "toVersion": P.META["registryVersion"], "files": []}
    for ch in todo:
        f = d / ch["file"]
        shutil.copy2(f, bdir / ch["file"])
        doc = json.loads(f.read_text(encoding="utf-8-sig"))
        if "params" in doc:
            doc["params"], doc["registryVersion"] = ch["after"], P.META["registryVersion"]
        else:
            doc = P.upgrade(doc)
        manifest["files"].append({"file": ch["file"], "sha256Before": _sha(bdir / ch["file"])})
        f.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        manifest["files"][-1]["sha256After"] = _sha(f)
    (bdir / "manifest.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    result = check([d])
    if not result["ok"]:
        restored = rollback(d, force=True)
        return {"applied": False, "rolledBack": True, "reason": "validation failed after migration", "check": result, "restored": restored}
    return {"applied": True, "backup": str(bdir), "changes": todo, "check": {"ok": True, "checked": result["checked"]}}


def rollback(d, force: bool = False) -> dict:
    d = pathlib.Path(d)
    root = d / BACKUPS
    stamps = sorted(p for p in root.iterdir() if p.is_dir() and (p / "manifest.json").exists()) if root.exists() else []
    if not stamps:
        return {"restored": [], "error": "no migration backup found"}
    bdir = stamps[-1]
    man = json.loads((bdir / "manifest.json").read_text(encoding="utf-8"))
    changed = [e["file"] for e in man["files"] if (d / e["file"]).exists() and _sha(d / e["file"]) != e["sha256After"]]
    if changed and not force:
        return {"restored": [], "error": f"files changed after the migration, refusing to overwrite: {changed} (use --force)"}
    for e in man["files"]:
        shutil.copy2(bdir / e["file"], d / e["file"])
        if _sha(d / e["file"]) != e["sha256Before"]:
            return {"restored": [], "error": f"backup of {e['file']} is corrupt"}
    shutil.move(str(bdir), str(root / (bdir.name + ".rolled-back")))
    return {"restored": [e["file"] for e in man["files"]], "backup": str(bdir)}
