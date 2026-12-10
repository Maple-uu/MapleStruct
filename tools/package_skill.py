#!/usr/bin/env python3
"""Build the distributable MapleStruct skill from the single source in this repository (Phase 07, D-073).

  python tools/package_skill.py [--out dist] [--build LABEL] [--force]
  → dist/maplestruct-skill-<version>/
        README.md  install.ps1  install.sh           user quick start and installer wrappers
        maplestruct/                                         the skill (directory name = skill name, Agent Skills spec)
          SKILL.md  USER_GUIDE.md  THIRD_PARTY_NOTICES.md  LICENSE  NOTICE  MANIFEST.json
          references/*.md                            loaded on demand (progressive disclosure)
          scripts/maplestruct.py  scripts/skill_manager.py
          src/maplestruct/**                          runtime (standard library only)
          templates/*.json  research/{sources,asset-sources}.json
          assets/starter/{site,studio,references.json}   preview app + Studio + reference cards for new workspaces
          tools/js/{*.mjs, package.json, package-lock.json}   optional browser tools (node_modules NOT included)

Single source: SKILL.md / references / docs live in skill/maplestruct and skill/package; code in src/; templates in templates/;
the starter preview app is examples/admin-demo/{site,studio}. Nothing else is copied — no tests, evaluation results,
screenshots, benchmark data, design sessions, preference stores, third-party vendor folders or node_modules.
After building, run tools/release_check.py on the result.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import shutil
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.dont_write_bytecode = True
from maplestruct import __version__  # noqa: E402

SITE_FILES = ["app.css", "app.js", "content.js", "icons.js", "index.html", "site-config.js", "viewport.html", "viewport.js"]
STUDIO_FILES = ["engine.js", "index.html", "studio.css", "studio.js"]
JS_TOOLS = ["capture.mjs", "guarded_browser.mjs", "visual_eval.mjs", "site_check.mjs", "element_shot.mjs", "package.json", "package-lock.json"]


def plan() -> list[tuple[pathlib.Path, str]]:
    """(source file, destination path relative to the package root)."""
    items = []
    skill = ROOT / "skill" / "maplestruct"
    for p in sorted(skill.rglob("*")):
        if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc":
            items.append((p, "maplestruct/" + p.relative_to(skill).as_posix()))
    for p in sorted((ROOT / "skill" / "package").glob("*")):
        if p.is_file():
            items.append((p, p.name))
    items.append((ROOT / "scripts" / "maplestruct.py", "maplestruct/scripts/maplestruct.py"))
    for p in sorted((ROOT / "src" / "maplestruct").rglob("*")):
        if p.is_file() and "__pycache__" not in p.parts and (p.suffix in (".py", ".json", ".html", ".css", ".js") or p.name=="handoff.md" or p.parent.name == "legal"):  # .html/.css/.js = workspace_ui (Phase 08.1)
            items.append((p, "maplestruct/src/" + p.relative_to(ROOT / "src").as_posix()))
    for p in sorted((ROOT / "templates").glob("*.json")):
        items.append((p, "maplestruct/templates/" + p.name))
    for n in ("sources.json", "asset-sources.json"):
        items.append((ROOT / "research" / n, "maplestruct/research/" + n))
    legal = ROOT / "src" / "maplestruct" / "legal"  # Apache-2.0: the License and NOTICE travel with every copy
    items += [(legal / "LICENSE.txt", "maplestruct/LICENSE"), (legal / "NOTICE.txt", "maplestruct/NOTICE")]
    demo = ROOT / "examples" / "admin-demo"
    items += [(demo / "site" / n, "maplestruct/assets/starter/site/" + n) for n in SITE_FILES]
    items += [(demo / "studio" / n, "maplestruct/assets/starter/studio/" + n) for n in STUDIO_FILES]
    items.append((demo / "design" / "references.json", "maplestruct/assets/starter/references.json"))
    items += [(ROOT / "tools" / "js" / n, "maplestruct/tools/js/" + n) for n in JS_TOOLS]
    return items


def build(out_root: pathlib.Path, label: str, force=False) -> pathlib.Path:
    out = out_root / f"maplestruct-skill-{__version__}"
    if out.exists():
        if not force:
            raise SystemExit(f"{out} exists (use --force to rebuild)")
        if out_root.resolve() not in out.resolve().parents:
            raise SystemExit("refusing to delete outside the output folder")
        shutil.rmtree(out)
    files = {}
    for src, rel in plan():
        if not src.is_file():
            raise SystemExit(f"missing source file {src}")
        dst = out / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
        if rel.startswith("maplestruct/"):
            data = dst.read_bytes()
            files[rel[len("maplestruct/"):]] = {"sha256": hashlib.sha256(data).hexdigest(), "size": len(data)}
    man = {"schema": "ade.skill-manifest/1", "name": "maplestruct", "version": __version__, "build": label,
           "requires": {"python": ">=3.10", "optional": ["Node.js >=18 + tools/js dependencies (npm ci --ignore-scripts)", "Microsoft Edge or Google Chrome"]},
           "files": dict(sorted(files.items()))}
    (out / "maplestruct" / "MANIFEST.json").write_text(json.dumps(man, indent=1) + "\n", encoding="utf-8")
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "dist"))
    ap.add_argument("--build", default="local")
    ap.add_argument("--force", action="store_true")
    x = ap.parse_args(argv)
    out = build(pathlib.Path(x.out), x.build, x.force)
    n = sum(1 for p in out.rglob("*") if p.is_file())
    size = sum(p.stat().st_size for p in out.rglob("*") if p.is_file())
    print(json.dumps({"package": str(out), "version": __version__, "files": n, "bytes": size}, indent=1))


if __name__ == "__main__":
    main()
