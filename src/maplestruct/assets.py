"""Asset manifest governance: provenance, licence, usage class, integrity, SVG safety.

usage: "reference"   — observed only; never shipped (no file in the package)
       "distribute"  — shipped in the package; needs a licence on the allow-list (or project-owned)
       "system"      — provided by the user's OS (e.g. system fonts); not shipped
"""
from __future__ import annotations

import hashlib
import pathlib
import re

DISTRIBUTABLE_LICENSES = {"MIT", "Apache-2.0", "ISC", "BSD-2-Clause", "BSD-3-Clause", "OFL-1.1", "CC0-1.0", "CC-BY-4.0",
                          "project-owned"}
REQUIRED = ("assetId", "kind", "title", "source", "creator", "license", "usage", "checkedAt")
KINDS = {"image", "svg", "icon", "typography", "illustration", "component", "background"}
SVG_DANGER = [r"<\s*script", r"\son\w+\s*=", r"javascript:", r"<\s*foreignObject", r"<\s*iframe",
              r"(?:xlink:)?href\s*=\s*[\"'](?!#)", r"<!ENTITY", r"<\s*use[^>]+href\s*=\s*[\"']https?:"]


def svg_problems(text: str) -> list[str]:
    return [p for p in SVG_DANGER if re.search(p, text, re.I)]


def validate(manifest: dict, base: pathlib.Path) -> list[str]:
    p = []
    ids = set()
    for a in manifest.get("assets", []):
        aid = a.get("assetId")
        for k in REQUIRED:
            if not a.get(k):
                p.append(f"{aid}: missing {k}")
        if aid in ids:
            p.append(f"duplicate assetId {aid}")
        ids.add(aid)
        if a.get("kind") not in KINDS:
            p.append(f"{aid}: unknown kind {a.get('kind')!r}")
        usage = a.get("usage")
        if usage not in ("reference", "distribute", "system"):
            p.append(f"{aid}: bad usage {usage!r}")
        if usage == "reference" and a.get("path"):
            p.append(f"{aid}: reference-only asset must not have a packaged path")
        if usage == "distribute":
            if a.get("license") not in DISTRIBUTABLE_LICENSES:
                p.append(f"{aid}: licence {a.get('license')!r} not on distribution allow-list")
            if a.get("attributionRequired") and not a.get("attribution"):
                p.append(f"{aid}: attribution required but missing")
            path = a.get("path")
            if not path:
                p.append(f"{aid}: distributable asset needs path")
                continue
            f = (base / path).resolve()
            if base.resolve() not in f.parents:
                p.append(f"{aid}: path escapes package")
                continue
            if not f.exists():
                p.append(f"{aid}: file missing {path}")
                continue
            data = f.read_bytes()
            if a.get("sha256") != hashlib.sha256(data).hexdigest():
                p.append(f"{aid}: sha256 mismatch")
            if f.suffix.lower() in (".svg", ".html") or a.get("kind") in ("svg", "icon"):
                bad = svg_problems(data.decode("utf-8", "replace"))
                if bad:
                    p.append(f"{aid}: unsafe SVG content {bad}")
    return p
