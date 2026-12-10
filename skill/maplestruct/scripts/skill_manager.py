#!/usr/bin/env python3
"""MapleStruct skill lifecycle: install, verify, update, uninstall, status (standard library only, no network, no downloads).

  python <package>/maplestruct/scripts/skill_manager.py install   --host claude|codex|both --scope project --project DIR
  python <package>/maplestruct/scripts/skill_manager.py install   --host claude|codex|both --scope user --yes
  python <skill>/scripts/skill_manager.py       verify    --host … --scope … [--project DIR]
  python <new package>/maplestruct/scripts/skill_manager.py update --host … --scope … [--project DIR] [--force]
  python <skill>/scripts/skill_manager.py       uninstall --host … --scope … [--project DIR] [--purge-data --confirm]
  python <skill>/scripts/skill_manager.py       status    [--project DIR]
  python <skill>/scripts/skill_manager.py       check     (runs `maplestruct design doctor`)

Install locations (current host documentation, checked 2026-12-07):
  Claude Code   project <project>/.claude/skills/maplestruct      user ~/.claude/skills/maplestruct
  Codex         project <project>/.agents/skills/maplestruct      user ~/.agents/skills/maplestruct

Safety rules
  * Never overwrites a directory that is not a MapleStruct installation (another skill called "maplestruct"); never follows a
    symlink/junction on the way to the target; copies through a staging folder, verifies every hash, then renames.
  * The package's MANIFEST.json is verified before anything is copied (a modified package is refused).
  * update/uninstall refuse when installed files were modified or files were added, unless --force (update) — the
    modified files are listed; uninstall always keeps them.
  * User data (preference profiles, configuration, design workspaces) lives outside the skill folder and is kept.
    `uninstall --purge-data --confirm` deletes only the profiles folder of the configured data directory.
  * Touches nothing else: no host settings, no PATH, no other skills.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import pathlib
import secrets
import shutil
import subprocess
import sys

sys.dont_write_bytecode = True
NAME = "maplestruct"
RECORD = ".maplestruct-install.json"
SKILL_DIR = pathlib.Path(__file__).resolve().parents[1]
IGNORED_DIRS = {"__pycache__"}
LOCATIONS = {("claude", "project"): (".claude", "skills"), ("claude", "user"): (".claude", "skills"),
             ("codex", "project"): (".agents", "skills"), ("codex", "user"): (".agents", "skills")}


class Refused(Exception):
    pass


def sha256(p: pathlib.Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def _walk(root: pathlib.Path):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in IGNORED_DIRS)
        for fn in sorted(filenames):
            if fn.endswith(".pyc"):
                continue
            p = pathlib.Path(dirpath) / fn
            yield p.relative_to(root).as_posix(), p


def manifest(skill_dir=SKILL_DIR) -> dict:
    m = json.loads((skill_dir / "MANIFEST.json").read_text(encoding="utf-8"))
    if m.get("schema") != "ade.skill-manifest/1" or m.get("name") != NAME:
        raise Refused("MANIFEST.json is not a MapleStruct skill manifest")
    for rel in m["files"]:
        if rel.startswith(("/", "\\")) or ".." in pathlib.PurePosixPath(rel).parts or ":" in rel:
            raise Refused(f"unsafe path in manifest: {rel}")
    return m


def verify_tree(root: pathlib.Path, files: dict, allow_extra=(RECORD, "MANIFEST.json")) -> dict:
    present = dict(_walk(root))
    missing = sorted(r for r in files if r not in present)
    modified = sorted(r for r in files if r in present and sha256(present[r]) != files[r]["sha256"])
    extra = sorted(r for r in present if r not in files and r not in allow_extra)
    return {"ok": not (missing or modified or extra), "missing": missing, "modified": modified, "extra": extra}


def _is_link(p: pathlib.Path) -> bool:
    return p.is_symlink() or bool(getattr(p, "is_junction", lambda: False)())


def target_dir(host: str, scope: str, project=None, home=None) -> tuple[pathlib.Path, pathlib.Path]:
    if scope == "project":
        if not project:
            raise Refused("--project DIR is required for a project-level installation")
        base = pathlib.Path(project).resolve()
        if not base.is_dir():
            raise Refused(f"project folder {base} does not exist")
    else:
        base = pathlib.Path(home).resolve() if home else pathlib.Path.home()
    a, b = LOCATIONS[(host, scope)]
    target = base / a / b / NAME
    for p in (base / a, base / a / b, target):          # no symlink/junction between the base folder and the target
        if os.path.lexists(p) and _is_link(p):
            raise Refused(f"{p} is a symbolic link or junction; refusing to install through it")
    return base, target


def _record(target: pathlib.Path):
    f = target / RECORD
    if not f.exists():
        return None
    return json.loads(f.read_text(encoding="utf-8"))


def _work_dir(target: pathlib.Path) -> pathlib.Path:
    """Staging/backup copies live next to the skills folder (e.g. .claude/), never inside it, so a host never sees a
    second skill called "maplestruct"; same volume as the target, so the final rename is atomic."""
    return target.parent.parent


def _copy_to_staging(m: dict, parent: pathlib.Path, host: str, scope: str) -> pathlib.Path:
    parent.mkdir(parents=True, exist_ok=True)
    stage = parent / f".maplestruct-staging-{secrets.token_hex(4)}"
    stage.mkdir()
    try:
        for rel in m["files"]:
            dst = stage / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(SKILL_DIR / rel, dst)
        shutil.copyfile(SKILL_DIR / "MANIFEST.json", stage / "MANIFEST.json")
        check = verify_tree(stage, m["files"])
        if not check["ok"]:
            raise Refused(f"copy verification failed: {check}")
        rec = {"schema": "ade.skill-install/1", "name": NAME, "version": m["version"], "host": host, "scope": scope,
               "installedAt": datetime.datetime.now().isoformat(timespec="seconds"), "packageBuild": m.get("build"),
               "files": m["files"]}
        (stage / RECORD).write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8")
        return stage
    except BaseException:
        shutil.rmtree(stage, ignore_errors=True)
        raise


def _source_ok():
    m = manifest()
    chk = verify_tree(SKILL_DIR, m["files"])
    if not chk["ok"]:
        raise Refused(f"this package differs from its MANIFEST.json (modified or incomplete): {chk}")
    return m


def install(host, scope, project=None, home=None, dry_run=False):
    m = _source_ok()
    _, target = target_dir(host, scope, project, home)
    if os.path.lexists(target):
        rec = _record(target) if target.is_dir() else None
        if rec:
            raise Refused(f"MapleStruct {rec['version']} is already installed at {target}; use `update`")
        raise Refused(f"{target} exists and is not a MapleStruct installation (another skill?) — not overwriting")
    if dry_run:
        return {"action": "install", "dryRun": True, "target": str(target), "version": m["version"], "files": len(m["files"])}
    target.parent.mkdir(parents=True, exist_ok=True)
    stage = _copy_to_staging(m, _work_dir(target), host, scope)
    os.replace(stage, target)
    return {"action": "install", "target": str(target), "version": m["version"], "files": len(m["files"]), "verified": True,
            "next": NEXT[host]}


def verify(host, scope, project=None, home=None):
    _, target = target_dir(host, scope, project, home)
    rec = _record(target)
    if not rec:
        raise Refused(f"no MapleStruct installation at {target}")
    return {"target": str(target), "version": rec["version"]} | verify_tree(target, rec["files"])


def update(host, scope, project=None, home=None, force=False, dry_run=False, keep_backup=False):
    m = _source_ok()
    _, target = target_dir(host, scope, project, home)
    rec = _record(target)
    if not rec:
        raise Refused(f"no MapleStruct installation at {target}; use `install`")
    state = verify_tree(target, rec["files"])
    if (state["modified"] or state["extra"]) and not force:
        raise Refused(f"installed files were changed or added (modified {state['modified']}, added {state['extra']}); "
                      "move your changes out of the skill folder or rerun with --force (they will be replaced/removed)")
    old, new = rec["version"], m["version"]
    if _vkey(new) < _vkey(old) and not force:
        raise Refused(f"package {new} is older than installed {old}; use --force to downgrade")
    if old == new and state["ok"] and rec["files"] == m["files"]:
        return {"action": "update", "target": str(target), "version": new, "changed": False, "note": "already up to date"}
    if dry_run:
        return {"action": "update", "dryRun": True, "target": str(target), "from": old, "to": new}
    stage = _copy_to_staging(m, _work_dir(target), host, scope)
    backup = _work_dir(target) / f".maplestruct-backup-{old}-{secrets.token_hex(4)}"
    os.replace(target, backup)
    try:
        os.replace(stage, target)
    except BaseException:
        os.replace(backup, target)
        shutil.rmtree(stage, ignore_errors=True)
        raise
    if not keep_backup:
        shutil.rmtree(backup, ignore_errors=True)
    return {"action": "update", "target": str(target), "from": old, "to": new, "changed": True,
            "backup": str(backup) if keep_backup else None, "userData": "untouched (outside the skill folder)"}


def uninstall(host, scope, project=None, home=None, purge_data=False, confirm=False):
    _, target = target_dir(host, scope, project, home)
    rec = _record(target)
    if not rec:
        raise Refused(f"no MapleStruct installation at {target} (nothing removed)")
    if purge_data and not confirm:
        raise Refused("--purge-data deletes your saved design preferences; add --confirm if that is what you want")
    data_dir = _data_dir(target) if purge_data else None
    kept, removed = [], 0
    for rel, info in rec["files"].items():
        p = target / rel
        if not p.exists():
            continue
        if sha256(p) == info["sha256"]:
            p.unlink()
            removed += 1
        else:
            kept.append(rel)
    for rel, _p in list(_walk(target)):
        if rel not in rec["files"] and rel not in (RECORD, "MANIFEST.json"):
            kept.append(rel)
    if (target / "MANIFEST.json").exists():
        (target / "MANIFEST.json").unlink()
    for dirpath, dirnames, _files in sorted(os.walk(target), key=lambda w: -len(w[0])):
        pyc = pathlib.Path(dirpath) / "__pycache__"
        if pyc.is_dir() and not _is_link(pyc):
            shutil.rmtree(pyc, ignore_errors=True)
    if kept:
        (target / RECORD).write_text(json.dumps(rec | {"partiallyRemoved": True, "kept": kept}, indent=1) + "\n", encoding="utf-8")
    else:
        (target / RECORD).unlink()
    for dirpath, _d, _f in sorted(os.walk(target), key=lambda w: -len(w[0])):
        try:
            os.rmdir(dirpath)
        except OSError:
            pass
    purged = None
    if purge_data and data_dir:
        prof = pathlib.Path(data_dir) / "profiles"
        if prof.is_dir() and not _is_link(prof):
            shutil.rmtree(prof)
            purged = str(prof)
    return {"action": "uninstall", "target": str(target), "removedFiles": removed, "keptModifiedOrAdded": kept,
            "userData": f"deleted {purged}" if purged else "kept (preference profiles, configuration and design workspaces are untouched)"}


def _data_dir(target: pathlib.Path):
    """Configured data directory, computed by the installed runtime itself (same precedence as at run time)."""
    code = "import sys; sys.path.insert(0, sys.argv[1]); from maplestruct import config; print(config.resolve()['values']['dataDir'])"
    r = subprocess.run([sys.executable, "-B", "-c", code, str(target / "src")], capture_output=True, text=True, timeout=60)
    if r.returncode:
        raise Refused(f"cannot determine the data directory: {r.stderr.strip()[-300:]}")
    return r.stdout.strip()


def status(project=None, home=None):
    out = []
    for (host, scope) in LOCATIONS:
        if scope == "project" and not project:
            continue
        try:
            _, t = target_dir(host, scope, project, home)
        except Refused as e:
            out.append({"host": host, "scope": scope, "error": str(e)})
            continue
        rec = _record(t) if t.is_dir() else None
        out.append({"host": host, "scope": scope, "path": str(t), "installed": bool(rec), "version": rec and rec["version"],
                    "otherSkillAtPath": bool(os.path.lexists(t) and not rec)})
    return {"packageVersion": manifest()["version"], "installations": out}


def _vkey(v):
    return tuple(int(x) if x.isdigit() else 0 for x in str(v).split("."))


NEXT = {"claude": "Claude Code picks up new skills automatically (run /reload-skills if it does not show in /skills). "
                  "Ask for a design task in plain words, or type /ade.",
        "codex": "Codex detects new skills automatically (restart Codex if it does not appear in /skills). "
                 "Ask for a design task in plain words, or mention $maplestruct."}


def main(argv=None):
    ap = argparse.ArgumentParser(prog="skill_manager.py", description="Install / verify / update / uninstall the MapleStruct skill.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("install", "verify", "update", "uninstall"):
        p = sub.add_parser(name)
        p.add_argument("--host", required=True, choices=["claude", "codex", "both"])
        p.add_argument("--scope", required=True, choices=["project", "user"])
        p.add_argument("--project", help="project folder (project scope)")
        p.add_argument("--home", help=argparse.SUPPRESS)          # tests: a temporary home folder
        if name in ("install", "update"):
            p.add_argument("--dry-run", action="store_true")
        if name in ("install", "update", "uninstall"):
            p.add_argument("--yes", action="store_true", help="confirm a user-level (personal skill folder) change")
        if name == "update":
            p.add_argument("--force", action="store_true"); p.add_argument("--keep-backup", action="store_true")
        if name == "uninstall":
            p.add_argument("--purge-data", action="store_true"); p.add_argument("--confirm", action="store_true")
    st = sub.add_parser("status"); st.add_argument("--project"); st.add_argument("--home", help=argparse.SUPPRESS)
    sub.add_parser("check"); sub.add_parser("version")
    x = ap.parse_args(argv)
    try:
        if x.cmd == "version":
            res = {"name": NAME, "version": manifest()["version"]}
        elif x.cmd == "status":
            res = status(x.project, x.home)
        elif x.cmd == "check":
            r = subprocess.run([sys.executable, "-B", str(SKILL_DIR / "scripts" / "maplestruct.py"), "design", "doctor"])
            return r.returncode
        else:
            if x.scope == "user" and x.cmd in ("install", "update", "uninstall") and not x.yes and not x.home:
                raise Refused("a user-level change edits your personal skill folder (~/.claude/skills or ~/.agents/skills); "
                              "rerun with --yes to confirm")
            hosts = ["claude", "codex"] if x.host == "both" else [x.host]
            res = []
            for h in hosts:
                if x.cmd == "install":
                    res.append(install(h, x.scope, x.project, x.home, x.dry_run))
                elif x.cmd == "verify":
                    res.append(verify(h, x.scope, x.project, x.home))
                elif x.cmd == "update":
                    res.append(update(h, x.scope, x.project, x.home, x.force, x.dry_run, x.keep_backup))
                else:
                    res.append(uninstall(h, x.scope, x.project, x.home, x.purge_data, x.confirm))
            res = res[0] if len(res) == 1 else res
        print(json.dumps(res, indent=2, ensure_ascii=False))
        bad = x.cmd == "verify" and not all(r["ok"] for r in (res if isinstance(res, list) else [res]))
        return 1 if bad else 0
    except Refused as e:
        print(json.dumps({"refused": str(e)}, indent=2, ensure_ascii=False))
        return 2


if __name__ == "__main__":
    sys.exit(main())
