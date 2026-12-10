"""Licensed design-asset search and retrieval (Phase 03.1).

search  — query local, licence-annotated indexes (`research/asset-sources.json`; the icon and font indexes come from the
          vendored UI UX Pro Max dataset, which records upstream package/version and per-family font licences).
fetch   — icons only in this version: resolve the npm registry metadata for the pinned package version (URL policy
          enforced, registry host only), download the tarball once into `third_party/cache/` (git-ignored), verify the
          registry's sha512 integrity, read just the requested SVG and the package LICENSE from the archive (no extraction,
          no package code executed), scan the SVG for active content, then write the file, a copy of the licence and a
          manifest entry (licence, creator, source, version, sha256, usage "distribute") that `maplestruct design assets` validates.
Fonts: search returns family, licence and designers; files are not fetched (ADE defaults to system font stacks).
"""
from __future__ import annotations

import base64
import datetime
import hashlib
import io
import json
import pathlib
import re
import tarfile
from urllib.parse import urlsplit

from . import assets, netguard
from .url_policy import check_url

ROOT = pathlib.Path(__file__).resolve().parents[2]
SOURCES = ROOT / "research" / "asset-sources.json"
CACHE = ROOT / "third_party" / "cache" / "npm"
REGISTRY_HOSTS = {"registry.npmjs.org"}
UA = "ADE-asset-fetch"


def sources(path=SOURCES) -> list[dict]:
    return json.loads(pathlib.Path(path).read_text(encoding="utf-8-sig"))["sources"]


def _index(src: dict):
    from . import uupm
    script = uupm.find()
    if not script:
        return None
    f = script.parents[1] / src["index"]["file"]
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else None


def _terms(q: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9]+", q.lower()) if len(t) > 1]


def search(query: str, kind: str | None = None, n: int = 10, path=SOURCES) -> dict:
    q = _terms(query)
    out, unavailable = [], []
    for src in sources(path):
        if kind and src["kind"] != kind:
            continue
        idx = _index(src)
        if idx is None:
            unavailable.append({"source": src["id"], "reason": "index not available (optional UI UX Pro Max dataset not installed)"})
            continue
        if src["kind"] == "icon":
            for ic in idx["icons"]:
                hay = {ic["name"], *ic["name"].split("-"), *ic.get("tags", []), *ic.get("categories", [])}
                hay = {h.lower().strip("*") for h in hay}
                s = sum(2 if t == ic["name"] else 1 if t in hay else 0.5 if any(t in h for h in hay) else 0 for t in q)
                if s:
                    out.append({"source": src["id"], "kind": "icon", "name": ic["name"], "score": s, "license": src["license"],
                                "version": idx["source"]["version"], "weights": src["weights"], "categories": ic.get("categories", [])})
        elif src["kind"] == "typography":
            for fam in idx["families"]:
                name = fam["name"].lower()
                s = sum(2 if t == name else 1 if t in name.split() else 0 for t in q)
                if s and fam.get("status", "active") == "active":
                    out.append({"source": src["id"], "kind": "typography", "name": fam["name"], "score": s,
                                "license": {"OFL": "OFL-1.1", "APACHE2": "Apache-2.0", "UFL": "UFL-1.0"}.get(fam["license"], fam["license"]),
                                "designers": fam.get("designer", []), "fetch": "not supported (search only)"})
    out.sort(key=lambda r: (-r["score"], r["name"]))
    return {"query": query, "results": out[:n], "unavailable": unavailable}


def _get(url: str, limit: int) -> bytes:
    """Registry download through the network guard (Phase 03.2): the guard only connects to the registry hosts'
    public addresses; redirects elsewhere are refused at connect time."""
    ok, why = check_url(url)
    if not ok or urlsplit(url).hostname not in REGISTRY_HOSTS:
        raise ValueError(f"refused URL {url}: {why if not ok else 'host not an allowed registry'}")
    try:
        with netguard.Guard(netguard.Policy(allow_domains=set(REGISTRY_HOSTS))) as g:
            status, data, final = netguard.get(url, g, limit=limit, timeout=60,
                                               headers={"User-Agent": UA, "Accept": "application/json, application/octet-stream"})
    except netguard.GuardDenied as e:
        raise ValueError(f"refused by network guard: {e}") from None
    if urlsplit(final).hostname not in REGISTRY_HOSTS:
        raise ValueError("redirected off the registry")
    if status != 200:
        raise ValueError(f"registry answered {status}")
    return data


def package_tarball(src: dict, getter=_get) -> tuple[bytes, dict]:
    """Return (tarball bytes, registry metadata) for the pinned version; verified against the registry's sha512."""
    meta = json.loads(getter(src["registryMeta"], 2_000_000))
    if meta.get("version") != src["version"]:
        raise ValueError(f"registry returned version {meta.get('version')}, expected {src['version']}")
    integrity = meta["dist"]["integrity"]
    CACHE.mkdir(parents=True, exist_ok=True)
    cached = CACHE / f"{src['package'].replace('/', '__').lstrip('@')}-{src['version']}.tgz"
    data = cached.read_bytes() if cached.exists() else getter(meta["dist"]["tarball"], 50_000_000)
    algo, _, want = integrity.partition("-")
    if algo != "sha512" or base64.b64encode(hashlib.sha512(data).digest()).decode() != want:
        raise ValueError("tarball integrity mismatch")
    if not cached.exists():
        cached.write_bytes(data)
    return data, meta


def fetch_icon(name: str, weight: str, dest_dir, manifest_path, base_dir, source_id="phosphor-core", getter=_get, path=SOURCES) -> dict:
    src = next(s for s in sources(path) if s["id"] == source_id)
    if src["kind"] != "icon":
        raise ValueError("only icon sources can be fetched")
    if weight not in src["weights"] or not re.fullmatch(r"[a-z0-9-]+", name):
        raise ValueError("bad icon name or weight")
    data, meta = package_tarball(src, getter)
    member = src["svgPath"].format(weight=weight, name=name, suffix="" if weight == "regular" else f"-{weight}")
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tf:
        try:
            svg = tf.extractfile(member).read()
        except KeyError:
            raise ValueError(f"{member} not in package") from None
        lic = tf.extractfile(src["licensePath"]).read()
    text = svg.decode("utf-8")
    bad = assets.svg_problems(text)
    if bad:
        raise ValueError(f"unsafe SVG refused: {bad}")
    dest, base = pathlib.Path(dest_dir), pathlib.Path(base_dir)
    (dest / "LICENSES").mkdir(parents=True, exist_ok=True)
    out = dest / f"{name}{'' if weight == 'regular' else '-' + weight}.svg"
    out.write_bytes(svg)
    lic_file = dest / "LICENSES" / f"{src['id']}-{src['version']}-LICENSE.txt"
    lic_file.write_bytes(lic)
    mp = pathlib.Path(manifest_path)
    man = json.loads(mp.read_text(encoding="utf-8-sig")) if mp.exists() else {
        "schemaVersion": "ade.asset-manifest/0.1", "generatedAt": datetime.date.today().isoformat(),
        "policy": {"distributeRequires": "licence on allow-list (or project-owned) + sha256 + SVG safety scan"}, "assets": []}
    aid = f"ICON-{src['id'].upper()}-{name.upper()}-{weight.upper()}"
    man["assets"] = [a for a in man["assets"] if a["assetId"] != aid]
    entry = {"assetId": aid, "kind": "icon", "title": f"{src['title']}: {name} ({weight})",
             "source": f"npm {src['package']}@{src['version']} — {member} (registry tarball, sha512 verified)",
             "creator": src["creator"], "license": src["license"], "usage": "distribute",
             "path": out.relative_to(base).as_posix(), "sha256": hashlib.sha256(svg).hexdigest(), "version": src["version"],
             "checkedAt": datetime.date.today().isoformat(), "attributionRequired": True,
             "attribution": f"{src['title']} © {src['creator']}, {src['license']} — see {lic_file.relative_to(base).as_posix()}",
             "licenseFile": lic_file.relative_to(base).as_posix(), "integrity": meta["dist"]["integrity"]}
    man["assets"].append(entry)
    mp.parent.mkdir(parents=True, exist_ok=True)
    mp.write_text(json.dumps(man, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return {"asset": entry, "problems": assets.validate(man, base)}
