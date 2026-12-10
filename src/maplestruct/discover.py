"""Reference discovery: rank public design references for a brief (Phase 03.1).

Sources come from extensible catalogs (`research/sources.json` and any other `ade.source-catalog/0.1` file) — the CLI
never calls a search engine itself (no API keys, no cost). An agent with web search adds new URLs with
`maplestruct design discover --add`, which records who found them and with which query; `capture` then decides whether each
URL may be fetched (URL policy + robots.txt).

Ranking (deterministic, published weights, missing evidence → 0):
  relevance = .45·module overlap + .35·style-term overlap + .20·licence clarity
  selection = greedy MMR, .7·relevance + .3·(1 − max tag-Jaccard to already chosen), at least one live demo when available
"""
from __future__ import annotations

import datetime
import json
import pathlib
import re

from . import research
from .url_policy import check_url

WEIGHTS = {"modules": .45, "style": .35, "license": .20}
LAMBDA = 0.7
STOP = set("a an and the of for with to in on by is are be as or not no but very fully only one all".split())
SYNONYMS = {"minimal": {"minimal", "clean", "neutral", "calm", "plain", "monochrome"}, "premium": {"premium", "modern", "minimal"},
            "professional": {"professional", "enterprise", "dense"}, "dense": {"dense", "compact", "enterprise"},
            "quiet": {"calm", "neutral", "minimal"}, "accessible": {"accessible", "high-contrast", "public-sector"},
            "dashboard": {"dashboard", "admin", "saas"}, "console": {"admin", "dashboard"}, "readable": {"accessible", "plain"}}


def load(paths) -> list[dict]:
    out, seen = [], set()
    for p in paths:
        cat = json.loads(pathlib.Path(p).read_text(encoding="utf-8-sig"))
        for s in cat.get("sources", []):
            if s["id"] not in seen:
                seen.add(s["id"])
                out.append({**s, "catalog": str(p)})
    return out


def terms(brief: dict) -> set[str]:
    text = " ".join([brief.get("requirement", ""), brief.get("productType", ""), brief.get("audience", ""),
                     " ".join(brief.get("style", {}).get("keywords", [])), " ".join(brief.get("styleTags", []))]).lower()
    words = {w for w in re.findall(r"[a-z][a-z-]+", text) if w not in STOP}
    expanded = set(words)
    for w in words:
        expanded |= SYNONYMS.get(w, set())
    return expanded


def _license_clarity(s: dict) -> float:
    lic = str(s.get("codeLicense") or "")
    return 0.0 if not lic else 0.5 if "NOASSERTION" in lic or "not" in lic.lower() else 1.0


def score(s: dict, brief: dict, wanted_terms: set[str]) -> dict:
    mods = set(brief.get("modules", []))
    tags = set(s.get("tags", []))
    f = {"modules": len(mods & set(s.get("modules", []))) / len(mods) if mods else 0.0,
         "style": min(1.0, len(tags & wanted_terms) / 3),
         "license": _license_clarity(s)}
    ok, why = check_url(s["url"])
    cls = research.classify(s)
    return {"id": s["id"], "url": s["url"], "title": s.get("title"), "kind": s.get("kind"), "sourceType": cls["sourceType"],
            "classificationBasis": cls["basis"], "styleEvidence": bool(cls["styleParams"]), "supports": cls["supports"], "score": round(sum(WEIGHTS[k] * v for k, v in f.items()), 3),
            "features": {k: round(v, 3) for k, v in f.items()}, "matchedTags": sorted(tags & wanted_terms),
            "matchedModules": sorted(mods & set(s.get("modules", []))), "urlPolicy": "ok" if ok else why,
            "codeLicense": s.get("codeLicense"), "existingRef": s.get("existingRef")}


def _jaccard(a, b) -> float:
    a, b = set(a), set(b)
    return len(a & b) / len(a | b) if a | b else 0.0


def rank(sources: list[dict], brief: dict, top: int = 5) -> list[dict]:
    want = terms(brief)
    by_id = {s["id"]: s for s in sources}
    scored = [x for x in (score(s, brief, want) for s in sources) if x["urlPolicy"] == "ok"]
    chosen = []
    pool = sorted(scored, key=lambda x: (-x["score"], x["id"]))
    while pool and len(chosen) < top:
        def mmr(x):
            sim = max((_jaccard(by_id[x["id"]].get("tags", []), by_id[c["id"]].get("tags", [])) for c in chosen), default=0.0)
            return LAMBDA * x["score"] + (1 - LAMBDA) * (1 - sim)
        # keep at least one source that can evidence visual style/layout (not only documentation) — D-052
        need_demo = not any(c["styleEvidence"] for c in chosen) and len(chosen) == top - 1
        cands = [x for x in pool if x["styleEvidence"]] if need_demo and any(x["styleEvidence"] for x in pool) else pool
        best = max(cands, key=lambda x: round(mmr(x), 6))  # ties → first in (score, id) order
        best = {**best, "mmr": round(mmr(best), 3)}
        chosen.append(best)
        pool = [x for x in pool if x["id"] != best["id"]]
    return chosen


def add(catalog_path, url: str, title: str, kind: str, modules: list[str], tags: list[str], by: str, query: str,
        code_license: str | None = None, source_type: str | None = None) -> dict:
    ok, why = check_url(url)
    if not ok:
        raise ValueError(f"url rejected by policy: {why}")
    source_type = source_type or research.LEGACY_KIND.get(kind)
    if source_type not in research.SOURCE_TYPES:
        raise ValueError(f"sourceType required ({', '.join(research.SOURCE_TYPES)}); kind {kind!r} does not imply one")
    p = pathlib.Path(catalog_path)
    cat = json.loads(p.read_text(encoding="utf-8-sig")) if p.exists() else {"schema": "ade.source-catalog/0.1", "discovery": [], "sources": []}
    sid = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:40]
    if any(s["id"] == sid or s["url"] == url for s in cat["sources"]):
        raise ValueError(f"source already in catalog: {sid}")
    today = datetime.date.today().isoformat()
    entry = {"id": sid, "url": url, "title": title, "kind": kind, "sourceType": source_type, "modules": modules, "tags": tags,
             "codeLicense": code_license or "not stated", "discoveredBy": by, "discoveryQuery": query, "addedAt": today}
    cat["sources"].append(entry)
    cat.setdefault("discovery", []).append({"at": today, "by": by, "query": query})
    p.write_text(json.dumps(cat, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return entry
