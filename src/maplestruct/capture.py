"""Real-page capture for design research (Phase 03.1).

Flow for each URL (Phase 03.2): URL policy (`url_policy.check_url`) → all network traffic through the network guard
(`netguard.Guard`: resolve once, every address public, connect to the checked address) → robots.txt for user agent ``ADE-research`` (disallowed ⇒ refused; robots unreachable because of
a 5xx/429/network error ⇒ refused; other 4xx ⇒ allowed, per RFC 9309) → the optional Node helper ``tools/js/capture.mjs``
(playwright-core driving the already-installed Edge/Chrome) writes screenshots, measured DOM/CSS/layout metrics and an
axe-core scan to ``<out>/<id>/capture.json``.

Everything a page returns is untrusted data: we only keep numbers, colours, font names and short heading samples, and
we turn them into MapleStruct's own observations. Screenshots stay local (git-ignored) as evidence; they are never shipped.
Node, playwright-core and the browser are optional: without them `capture` reports "unavailable" and nothing else
in MapleStruct changes.
"""
from __future__ import annotations

import datetime
import json
import os
import pathlib
import re
import shutil
import subprocess
import urllib.robotparser
from urllib.parse import urlsplit

from . import netguard
from .url_policy import check_url

ROOT = pathlib.Path(__file__).resolve().parents[2]
TOOLS = ROOT / "tools" / "js"
USER_AGENT = "ADE-research"
BROWSERS = [r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe", r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Google\Chrome\Application\chrome.exe", "/usr/bin/chromium", "/usr/bin/google-chrome"]
NODES = [r"C:\Program Files\nodejs\node.exe", "/usr/bin/node", "/usr/local/bin/node"]  # standard locations only (Phase 07)
VIEWPORTS = [(1440, 900), (390, 844)]


def _configured(key):
    """(is it configured?, existing path or None) from the MapleStruct configuration (MAPLESTRUCT_NODE / MAPLESTRUCT_BROWSER or the user config;
    project configs cannot set it). A configured path is used strictly: if it does not exist the tool counts as
    unavailable instead of silently falling back to another installation."""
    from . import config
    try:
        v = config.resolve().get("values", {}).get(key)
    except config.ConfigError:
        return False, None
    return (True, v if os.path.exists(v) else None) if v else (False, None)


def find_node() -> str | None:
    is_set, v = _configured("node")
    return v if is_set else shutil.which("node") or next((n for n in NODES if os.path.exists(n)), None)


def find_browser() -> str | None:
    is_set, v = _configured("browser")
    return v if is_set else next((b for b in BROWSERS if os.path.exists(b)), None) or shutil.which("msedge") \
        or shutil.which("chromium") or shutil.which("google-chrome")


def available() -> tuple[bool, str]:
    if not (TOOLS / "node_modules" / "playwright-core").is_dir() or not (TOOLS / "node_modules" / "axe-core").is_dir():
        return False, ("optional browser tools are not installed (tools/js/node_modules missing); with the user's consent run "
                       "`npm ci --ignore-scripts` in the skill's tools/js folder (pinned versions)")
    if not find_node():
        return False, "node not found"
    if not find_browser():
        return False, "no installed Edge/Chrome found"
    return True, "ok"


def preflight(url: str, fetch_robots=None, guard=None) -> dict:
    """Policy + robots.txt decision for one URL. `fetch_robots(robots_url) -> (status, text)` is injectable for tests;
    otherwise robots.txt is fetched through the network guard (which resolves the host once and refuses non-public
    addresses — that is the DNS check, done at connect time)."""
    ok, why = check_url(url)
    if not ok:
        return {"url": url, "allowed": False, "stage": "policy", "reason": why}
    host = urlsplit(url).hostname
    if fetch_robots is None:
        if guard is None:
            return {"url": url, "allowed": False, "stage": "guard", "reason": "no network guard: online fetching is disabled"}
        fetch_robots = lambda u: _fetch_robots(u, guard)  # noqa: E731
    robots_url = f"https://{host}/robots.txt"
    try:
        status, text = fetch_robots(robots_url)
    except netguard.GuardDenied as e:
        return {"url": url, "allowed": False, "stage": "guard", "reason": f"refused by network guard: {e}"}
    if status is None or status >= 500 or status == 429:
        return {"url": url, "allowed": False, "stage": "robots", "reason": f"robots.txt unreachable ({status}); refusing conservatively"}
    if 400 <= status < 500:
        return {"url": url, "allowed": True, "stage": "robots", "reason": f"robots.txt {status}: no restrictions"}
    rp = urllib.robotparser.RobotFileParser()
    rp.parse(text.splitlines())
    allowed = rp.can_fetch(USER_AGENT, url)
    delay = rp.crawl_delay(USER_AGENT)
    return {"url": url, "allowed": allowed, "stage": "robots", "crawlDelay": delay,
            "reason": "allowed by robots.txt" if allowed else "disallowed by robots.txt"}


def _fetch_robots(robots_url: str, guard):
    """robots.txt through the guard; every redirect hop re-checked (url_policy + guard). Guard refusal propagates."""
    try:
        status, body, _ = netguard.get(robots_url, guard, limit=512 * 1024, timeout=15)
        return status, body.decode("utf-8", "replace")
    except netguard.GuardDenied:
        raise
    except (OSError, ValueError):
        return None, ""


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:48] or "page"


def run(items: list[dict], out_dir, viewports=VIEWPORTS, timeout_ms=45000, fetch_robots=None, policy=None) -> dict:
    """items: [{id?, url}] → preflight each, capture the allowed ones through the network guard.
    Fail-closed: if the guard cannot start, nothing is fetched; if the browser's loopback canary self-check fails, the
    Node helper aborts before opening any page; a page whose host never appears as an allowed guard connection is
    marked unverified and not used. Returns a run record (also written to out_dir/run.json)."""
    out = pathlib.Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    rec = {"schema": "ade.capture-run/0.2", "at": datetime.datetime.now().isoformat(timespec="seconds"), "preflight": [],
           "captured": [], "tool": None, "guard": None}
    try:
        guard = netguard.Guard(policy or netguard.Policy()).start()
    except RuntimeError as e:
        rec["guard"] = {"started": False, "reason": str(e)}
        rec["tool"] = {"available": False, "reason": "network guard unavailable: online capture disabled (fail-closed)"}
        (out / "run.json").write_text(json.dumps(rec, indent=1, ensure_ascii=False), encoding="utf-8")
        return rec
    try:
        for it in items:
            d = preflight(it["url"], fetch_robots, guard)
            d["id"] = it.get("id") or slug(urlsplit(it["url"]).hostname + urlsplit(it["url"]).path)
            rec["preflight"].append(d)
        allowed = [{"id": d["id"], "url": d["url"]} for d in rec["preflight"] if d["allowed"]]
        ok, why = available()
        if not ok:
            rec["tool"] = {"available": False, "reason": why}
        elif allowed:
            job = {"edge": find_browser(), "proxy": guard.url, "outDir": str(out.resolve()), "items": allowed,
                   "viewports": [list(v) for v in viewports], "timeoutMs": timeout_ms}
            jf = out / "job.json"
            jf.write_text(json.dumps(job, indent=1), encoding="utf-8")
            p = subprocess.run([find_node(), str(TOOLS / "capture.mjs"), str(jf.resolve())], cwd=str(TOOLS), capture_output=True,
                               text=True, encoding="utf-8", timeout=120 + 60 * len(allowed) * len(viewports))
            rec["tool"] = {"available": True, "exit": p.returncode, "stderr": p.stderr[-800:]}
            try:
                res = json.loads(p.stdout.strip().splitlines()[-1])
            except (ValueError, IndexError):
                res = {}
            rec["canary"] = res.get("canary")
            if res.get("error"):
                rec["tool"]["error"] = res["error"]
            hosts_ok = {e["host"] for e in guard.events if e["decision"] == "allow"}
            for r in res.get("results", []):
                host = urlsplit(next(a["url"] for a in allowed if a["id"] == r["id"])).hostname
                r["viaGuard"] = host in hosts_ok
                if not r["viaGuard"]:
                    r["ok"] = False
                    r.setdefault("errors", []).append("isolation not verified: no guarded connection to the page host")
                rec["captured"].append(r)
            jf.unlink(missing_ok=True)
    finally:
        guard.stop()
        rec["guard"] = {"started": True, "policy": {"schemes": {k: sorted(v) for k, v in guard.policy.schemes.items()}},
                        **guard.summary()}
    (out / "run.json").write_text(json.dumps(rec, indent=1, ensure_ascii=False), encoding="utf-8")
    return rec


def load(capture_dir) -> list[dict]:
    return [json.loads(f.read_text(encoding="utf-8")) for f in sorted(pathlib.Path(capture_dir).glob("*/capture.json"))]


# ---- evidence → MapleStruct observations / parameters ---------------------------------------------------------------------

def _rgb(s: str):
    m = re.match(r"rgba?\((\d+), (\d+), (\d+)(?:, ([\d.]+))?\)", s or "")
    if not m:
        return None
    a = float(m.group(4)) if m.group(4) is not None else 1.0
    return (int(m.group(1)), int(m.group(2)), int(m.group(3)), a)


def _hex(c) -> str:
    return "#%02x%02x%02x" % c[:3]


def _lum(c) -> float:
    def ch(v):
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    return 0.2126 * ch(c[0]) + 0.7152 * ch(c[1]) + 0.0722 * ch(c[2])


def _sat(c) -> float:
    mx, mn = max(c[:3]) / 255, min(c[:3]) / 255
    return 0.0 if mx == 0 else (mx - mn) / mx


FONT_CLASSES = [("mono", r"mono|consol|courier|menlo|code"), ("serif", r"serif(?!.*sans)|garamond|georgia|times|merriweather|tiempos|playfair|lora|crimson|charter"),
                ("condensed", r"condensed|narrow|din|bahnschrift|oswald|barlow"), ("geometric", r"futura|avenir|montserrat|poppins|geist|circular|gilroy|manrope|sf pro display|product sans|google sans"),
                ("humanist", r"segoe|open sans|source sans|noto sans|fira sans|ibm plex sans|lato|frutiger|gill|myriad|calibri|transport|gds"),
                ("system-sans", r".")]


def font_class(name: str) -> str:
    n = (name or "").lower()
    return next(cls for cls, pat in FONT_CLASSES if re.search(pat, n))


def desktop(capture: dict) -> dict | None:
    vs = [v for v in capture.get("viewports", []) if v.get("metrics") and v["viewport"][0] >= 1024]
    return vs[0] if vs else None


def summarize(capture: dict) -> dict:
    """Reduce a capture to the design facts MapleStruct uses (all derived numbers; no page content)."""
    v = desktop(capture)
    if not v:
        return {"id": capture["id"], "ok": False}
    m = v["metrics"]
    body = _rgb(m["color"]["body"]) or (255, 255, 255, 1)
    if body[3] == 0:
        body = _rgb(m["color"]["html"]) or (255, 255, 255, 1)
    if body[3] == 0:
        body = (255, 255, 255, 1)
    bgs = [(_rgb(c), w) for c, w in m["color"]["backgrounds"]]
    bgs = [(c, w) for c, w in bgs if c and c[3] > 0.5]
    canvas = _rgb(m.get("canvas") or "")
    page_bg = canvas if canvas and canvas[3] > 0.5 else (max(bgs, key=lambda x: x[1])[0] if bgs else body)
    dark = _lum(page_bg) < 0.2
    # accent: most-used clearly saturated colour on interactive elements (filled buttons ×3, link text), then text
    def pick(pairs):
        sat = [(c, w) for c, w in ((_rgb(k), w) for k, w in pairs) if c and c[3] > 0.5 and _sat(c) > 0.45 and 0.02 < _lum(c) < 0.8]
        return _hex(max(sat, key=lambda x: x[1])[0]) if sat else None
    accent = pick(m.get("interactive", [])) or pick(m["color"]["text"])
    fam = m["typography"]["families"]
    sizes = [(int(float(s)), w) for s, w in m["typography"]["sizes"]]
    body_size = sizes[0][0] if sizes else None
    big = max((s for s, _ in sizes), default=None)
    lay = m["layout"]
    nav = "sidebar" if lay.get("sidebar") else ("topbar" if lay.get("topbar") else "topbar")
    if lay.get("sidebar") and lay["sidebar"]["w"] <= 96:
        nav = "rail"
    nav_el = lay.get("sidebar") or lay.get("topbar")
    nav_bg = _rgb(nav_el.get("bg", "")) if nav_el else None
    nav_style = None
    if nav_bg and nav_bg[3] > 0.5:
        if abs(_lum(nav_bg) - _lum(page_bg)) > 0.35:
            nav_style = "contrast" if _sat(nav_bg) < 0.45 else "accent"
        else:
            nav_style = "line" if nav == "topbar" else "soft"
    radii = [r for r, _ in m["shape"]["radii"]]
    rmed = m["shape"].get("cardRadiusMedian")
    rad = rmed if rmed is not None else (radii[0] if radii else 0)
    radius = "none" if rad <= 1 else "small" if rad <= 6 else "medium" if rad <= 12 else "large"
    sh = m["shape"]
    cards = sh["cards"]
    shadow_share = (sh["cardShadow"] / cards) if cards else sh["shadowShare"]
    border_share = (sh["cardBorder"] / cards) if cards else sh["borderShare"]
    card = ("raised" if shadow_share >= 0.4 and border_share >= 0.3 else "floating" if shadow_share >= 0.4 else
            "outline" if border_share >= 0.4 else "tinted" if cards else "flat")
    cmax = lay.get("contentMaxWidth") or v["viewport"][0]
    sp_pairs = sorted((int(float(s)), w) for s, w in m["spacing"] if int(float(s)) >= 4)
    half, acc, sp = sum(w for _, w in sp_pairs) / 2, 0, 16
    for val, w in sp_pairs:  # weighted median of spacing values ≥ 4 px
        acc += w
        if acc >= half:
            sp = val
            break
    row = lay.get("tableRowHeightMedian")
    ctrl = lay.get("controlHeightMedian")
    return {"id": capture["id"], "url": capture["url"], "ok": True, "capturedAt": capture["capturedAt"], "browser": capture["browser"],
            "viewport": v["viewport"], "status": v.get("status"), "dark": dark, "pageBg": _hex(page_bg), "accent": accent,
            "fontFamilies": [f for f, _ in fam[:3]], "fontClass": font_class(fam[0][0]) if fam else "system-sans",
            "headingFontClass": font_class(m["headingFamily"]) if m.get("headingFamily") else None,
            "headingWeight": m.get("headingWeight"), "headingTransform": m.get("headingTransform"),
            "bodySize": body_size, "largestSize": big, "nav": nav, "navStyle": nav_style, "navBg": _hex(nav_bg) if nav_bg else None,
            "contentMaxWidth": cmax, "cards": cards,
            "cardShadowShare": round(shadow_share, 2), "cardBorderShare": round(border_share, 2), "radiusPx": rad, "radius": radius,
            "card": card, "spacingMedian": sp, "tableRowHeight": row, "controlHeight": ctrl, "gridContainers": lay.get("gridContainers"),
            "landmarks": {k: m["counts"][k] for k in ("header", "nav", "main", "aside", "footer")},
            "elements": {k: m["counts"][k] for k in ("table", "form", "input", "button", "img", "svg")},
            "horizontalOverflow": lay.get("horizontalOverflow"),
            "axe": v.get("axe"), "screenshots": [x["screenshot"]["file"] for x in capture["viewports"] if x.get("screenshot")]}


def to_params(s: dict) -> dict:
    """Map measured facts onto the MapleStruct parameter registry (only what the evidence supports; the rest stays default)."""
    p = {"theme": "dark" if s["dark"] else "light", "nav": s["nav"], "card": s["card"], "radius": s["radius"]}
    if s.get("navStyle"):
        p["nav_style"] = s["navStyle"]
    if s.get("accent"):
        p["accent"] = s["accent"]
    p["font"] = s["fontClass"]
    if s.get("headingFontClass") and s["headingFontClass"] != s["fontClass"]:
        p["heading_font"] = s["headingFontClass"]
    if s.get("bodySize"):
        p["font_size"] = min((13, 14, 15, 16), key=lambda x: abs(x - s["bodySize"]))
    p["spacing"] = "tight" if s["spacingMedian"] <= 8 else "airy" if s["spacingMedian"] >= 20 else "normal"
    row = s.get("tableRowHeight") or s.get("controlHeight")
    if row:
        p["density"] = "compact" if row <= 34 else "spacious" if row >= 48 else "comfortable"
    p["shadow"] = "none" if s["cardShadowShare"] < 0.1 else "elevated" if s["cardShadowShare"] > 0.7 else "subtle"
    cmax = s["contentMaxWidth"]
    if cmax and cmax <= 960:
        p["layout"] = "stack"
    elif s["cards"] >= 6 and s["cardShadowShare"] < 0.2 and s["cardBorderShare"] >= 0.5:
        p["layout"] = "panels"
    elif s["cards"] >= 4:
        p["layout"] = "cards"
    elif (s.get("largestSize") or 0) >= 40:
        p["layout"] = "editorial"
    if s.get("headingTransform") == "uppercase":
        p["heading"] = "caps"
    elif int(float(s.get("headingWeight") or 400)) >= 800:
        p["heading"] = "heavy"
    elif (s.get("largestSize") or 0) >= 44:
        p["heading"] = "display"
    return p


def observations(s: dict) -> list[str]:
    """MapleStruct's own wording of what was measured (paraphrase of numbers, not of page text)."""
    o = [f"Measured at {s['viewport'][0]}×{s['viewport'][1]} in {s['browser'].split(' ')[0] if s.get('browser') else 'browser'}: "
         f"{'dark' if s['dark'] else 'light'} page background {s['pageBg']}" + (f", dominant saturated colour {s['accent']}" if s.get('accent') else ""),
         f"Navigation pattern: {s['nav']}" + (f" ({s['navStyle']}, background {s['navBg']})" if s.get('navStyle') else "") + f"; content max width ≈ {s['contentMaxWidth']} px; {s['gridContainers']} CSS grid containers",
         f"Type: primary family '{s['fontFamilies'][0] if s['fontFamilies'] else '?'}' ({s['fontClass']}), body ≈ {s['bodySize']} px, largest ≈ {s['largestSize']} px",
         f"Containers: {s['cards']} card-like boxes, {int(s['cardShadowShare']*100)}% with shadow, {int(s['cardBorderShare']*100)}% with border; corner radius ≈ {s['radiusPx']} px",
         f"Rhythm: median spacing {s['spacingMedian']} px" + (f"; table row ≈ {s['tableRowHeight']} px" if s.get('tableRowHeight') else "")
         + (f"; control height ≈ {s['controlHeight']} px" if s.get('controlHeight') else "")]
    if s.get("axe") is not None:
        v = s["axe"]["violations"]
        o.append(f"axe-core {s['axe']['version']} (WCAG 2.x A/AA): {len(v)} rule violations"
                 + (" — " + ", ".join(f"{x['id']}({x['impact']},{x['nodes']})" for x in v[:4]) if v else ""))
    return o


def rules(s: dict, prefix: str) -> list[dict]:
    """Abstract, reusable design rules derived from the measurements (MapleStruct's own wording; ids namespaced per source)."""
    r = []
    if s.get("tableRowHeight"):
        r.append(f"Data rows ≈ {s['tableRowHeight']} px: keep row height a single density token and derive header/toolbar from it.")
    if s.get("controlHeight"):
        r.append(f"Controls share one height (≈ {s['controlHeight']} px) so inputs, selects and buttons align on one baseline.")
    if s["cards"] and s["cardShadowShare"] < 0.2:
        r.append("Separate regions with borders or tone, not elevation; reserve shadows for overlays.")
    elif s["cards"]:
        r.append("Use elevation for content containers consistently; one shadow level for cards, a stronger one for overlays.")
    if s.get("contentMaxWidth") and s["contentMaxWidth"] < 1200:
        r.append(f"Constrain reading width to ≈ {s['contentMaxWidth']} px; full-bleed only for data-dense regions.")
    if s.get("largestSize") and s.get("bodySize"):
        r.append(f"Type contrast ratio ≈ {round(s['largestSize'] / s['bodySize'], 1)}× between page title and body.")
    return [{"ruleId": f"{prefix}-{i:02d}", "text": t} for i, t in enumerate(r, 1)]


def card_for(s: dict, ref_id: str, title: str, modules: list[str], license_note: str, source: dict | None = None) -> dict:
    """Research card from a capture. The source type (D-052) limits what the card may claim: a documentation page's own
    styling is recorded as docs-site chrome only, without derived style rules or mapped style parameters."""
    from . import research
    cls = research.classify(source or {})
    style_ok = bool(cls["styleParams"])
    obs = observations(s)
    if not style_ok:
        obs = [f"[{cls['sourceType']} — page chrome, not the documented product's style] {o}" for o in obs]
    return {"refId": ref_id, "url": s["url"], "title": title, "accessedAt": s["capturedAt"][:10], "evidenceType": "dom_css_observed",
            "sourceType": cls["sourceType"], "classification": {k: cls[k] for k in ("supports", "notSupports", "basis")},
            "retrievedBy": "maplestruct design capture (playwright-core + local Edge, computed styles, network guard)", "modules": modules,
            "observations": obs, "derivedRules": rules(s, "R-" + ref_id.removeprefix("REF-")[:16]) if style_ok else [],
            "license": license_note, "usage": "reference",
            "evidence": {"captureId": s["id"], "screenshots": s["screenshots"], "measured": {k: s[k] for k in (
                "nav", "contentMaxWidth", "cards", "cardShadowShare", "cardBorderShare", "radiusPx", "bodySize", "largestSize",
                "tableRowHeight", "controlHeight", "fontClass", "accent", "dark")}},
            "notes": "Numbers measured from computed styles; no code, CSS, imagery, brand marks or copy taken."}
