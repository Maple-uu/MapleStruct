// MapleStruct visual evaluation collector (Phase 05). playwright-core drives the installed Edge; axe-core scans.
// Usage: node tools/js/visual_eval.mjs <job.json>
//   job = {edge, outDir, origin: "http://127.0.0.1:<port>" | "file://", pages: [{name, url, anonymous?, waitFor?}],
//          login?: {url, fields: [[label, value], ...], submit}, viewports: [[w, h], ...], keyboardWidths?: [w, ...],
//          maxTab?: 60, maxCrops?: 12}
// Only the given loopback origin (or file://) is loaded; every other request is aborted and recorded.
// The script only MEASURES (raw.json). Classification into issues, severities and rules is done in Python
// (src/maplestruct/visual_eval.py) so it can be unit-tested and versioned with the registry.
import { chromium } from "playwright-core";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
const sheetTexts = async (page) => !local ? [] : (await page.evaluate(() => [...document.styleSheets].map((s) => s.href).filter(Boolean)))
  .filter((h) => h.startsWith("file:")).map((h) => { try { return fs.readFileSync(fileURLToPath(h.split("#")[0].split("?")[0]), "utf8"); } catch (e) { return ""; } });

const HERE = path.dirname(fileURLToPath(import.meta.url));
const AXE = fs.readFileSync(path.join(HERE, "node_modules", "axe-core", "axe.min.js"), "utf8");
const AXE_VERSION = JSON.parse(fs.readFileSync(path.join(HERE, "node_modules", "axe-core", "package.json"), "utf8")).version;
const TAGS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa", "best-practice"];
const job = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
const OUT = job.outDir;
fs.mkdirSync(path.join(OUT, "shots"), { recursive: true });
const local = job.origin === "file://";
if (!local) {
  const u = new URL(job.origin);
  if (!["127.0.0.1", "[::1]", "localhost"].includes(u.hostname)) throw new Error("evaluation only loads loopback or file:// targets");
}
const allowed = (url) => local ? url.startsWith("file:") : new URL(url).origin === job.origin;

// ---------------------------------------------------------------- in-page measurement (runs in the page)
function collect(cssTexts) {
  const vw = document.documentElement.clientWidth, vh = innerHeight;
  const doc = document.documentElement;
  const S = (el) => getComputedStyle(el);
  const visible = (el) => { if (el.checkVisibility && !el.checkVisibility({ opacityProperty: true, visibilityProperty: true })) return false;
    const s = S(el); return s.display !== "none" && s.visibility !== "hidden" && parseFloat(s.opacity) > 0.01 && el.getClientRects().length > 0; };
  const decorative = (el) => !!el.closest('[aria-hidden="true"],[data-decorative]');
  const srOnly = (el) => { const r = el.getBoundingClientRect(); const s = S(el);
    return (r.width <= 1 && r.height <= 1) || s.clip === "rect(0px, 0px, 0px, 0px)" || s.clipPath === "inset(50%)"; };
  const R = (r) => ({ x: Math.round(r.left + scrollX), y: Math.round(r.top + scrollY), w: Math.round(r.width), h: Math.round(r.height) });
  function sel(el) {
    const parts = []; let e = el;
    while (e && e.nodeType === 1 && parts.length < 4 && e !== document.body && e !== doc) {
      let p = e.tagName.toLowerCase();
      if (e.id) { parts.unshift(p + "#" + CSS.escape(e.id)); break; }
      const cls = [...e.classList].slice(0, 2);
      if (cls.length) p += "." + cls.map((c) => CSS.escape(c)).join(".");
      const same = e.parentElement ? [...e.parentElement.children].filter((x) => x.tagName === e.tagName) : [];
      if (same.length > 1) p += `:nth-of-type(${same.indexOf(e) + 1})`;
      parts.unshift(p); e = e.parentElement;
    }
    return parts.join(" > ") || el.tagName.toLowerCase();
  }
  const COMP = 'table,form,nav,header,footer,aside,section,article,dialog,[role="region"],[role="dialog"],.panel,.card,[data-component]';
  function component(el) {
    const c = el.closest(COMP) || el.closest("main") || document.body;
    const name = c.getAttribute("aria-label") || c.querySelector("h1,h2,h3,caption,legend")?.textContent || "";
    return (c.tagName.toLowerCase() + (c.classList[0] ? "." + c.classList[0] : "")) + (name.trim() ? ` "${name.trim().slice(0, 32)}"` : "");
  }
  const text = (el) => (el.innerText || el.value || el.getAttribute("aria-label") || el.getAttribute("alt") || "").trim().replace(/\s+/g, " ").slice(0, 60);

  // colour helpers
  const probe = document.createElement("span"); probe.style.display = "none"; document.body.appendChild(probe);
  function rgba(v) {
    if (!v) return null;
    let m = v.match(/rgba?\(([^)]+)\)/);
    if (m) { const p = m[1].split(/[ ,/]+/).filter(Boolean).map(parseFloat); return [p[0], p[1], p[2], p.length > 3 ? p[3] : 1]; }
    m = v.match(/color\(srgb ([^)]+)\)/);
    if (m) { const p = m[1].split(/[ /]+/).filter(Boolean).map(parseFloat); return [p[0] * 255, p[1] * 255, p[2] * 255, p.length > 3 ? p[3] : 1]; }
    return null;
  }
  function norm(prop, value) { probe.style[prop] = ""; probe.style[prop] = value; return probe.style[prop] ? S(probe)[prop] : null; }
  const lum = ([r, g, b]) => { const f = (c) => { c /= 255; return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4; }; return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b); };
  const ratio = (a, b) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); };
  const over = (top, bottom) => { const a = top[3]; return [0, 1, 2].map((i) => top[i] * a + bottom[i] * (1 - a)).concat(1); };
  function background(el) {
    const layers = [];
    for (let e = el; e; e = e.parentElement) {
      const s = S(e);
      if (s.backgroundImage && s.backgroundImage !== "none") return { unknown: "background image or gradient" };
      const c = rgba(s.backgroundColor);
      if (c && c[3] > 0) { layers.push(c); if (c[3] >= 0.999) break; }
    }
    let bg = [255, 255, 255, 1];
    for (const l of layers.reverse()) bg = over(l, bg);
    return { color: bg };
  }

  // tokens in effect (custom properties declared by the stylesheets, resolved where they apply)
  const tokenNames = new Set(), scopeSelectors = new Set([":root"]);
  function walk(rules) {
    for (const r of rules) {
      if (r.style) { let any = false; for (const p of r.style) if (p.startsWith("--")) { tokenNames.add(p); any = true; } if (any && r.selectorText) scopeSelectors.add(r.selectorText); }
      if (r.cssRules) walk(r.cssRules);
    }
  }
  let opaque = false;
  for (const sh of document.styleSheets) { try { walk(sh.cssRules); } catch (e) { opaque = true; } }
  if (opaque) for (const t of cssTexts || []) {   // file:// sheets are opaque: parse the same files (read by Node) unapplied
    try { const c = new CSSStyleSheet(); c.replaceSync(t); walk(c.cssRules); } catch (e) { /* unparsable */ } }
  const names = [...tokenNames];
  const scopeSel = [...scopeSelectors].filter((s) => { try { document.querySelector(s); return true; } catch (e) { return false; } }).join(",");
  const cache = new Map();
  function tokens(el) {
    const host = (scopeSel && el.closest(scopeSel)) || doc;
    if (cache.has(host)) return cache.get(host);
    const s = S(host), t = { fontSizes: new Set(), colors: [], spaces: new Set() };
    for (const n of names) {
      const v = s.getPropertyValue(n).trim(); if (!v) continue;
      const c = rgba(norm("color", v)); if (c) { t.colors.push(c); continue; }
      if (/^--[\w-]*(text-|font-size|-size$)/.test(n) && !/--[\w-]*size-(control|row|sidebar|content|target)/.test(n)) { const px = parseFloat(norm("fontSize", v)); if (px) t.fontSizes.add(Math.round(px * 10) / 10); }
      if (/^--[\w-]*(space|gap|pad)/.test(n)) { const px = parseFloat(norm("marginLeft", v)); if (!isNaN(px)) t.spaces.add(Math.round(px * 10) / 10); }
    }
    cache.set(host, t); return t;
  }
  const near = (set, v, tol) => [...set].some((x) => Math.abs(x - v) <= tol);
  const nearColor = (list, c) => list.some((x) => Math.hypot(x[0] - c[0], x[1] - c[1], x[2] - c[2]) <= 3);

  function clipped(el, r) {   // the part of r that is not cut off by an ancestor with overflow other than visible
    let l = r.left, t = r.top, rt = r.right, b = r.bottom;
    for (let e = el; e && e !== doc && e !== document.body; e = e.parentElement) {
      const s = S(e); if (s.overflowX === "visible" && s.overflowY === "visible") continue;
      const q = e.getBoundingClientRect();
      if (s.overflowX !== "visible") { l = Math.max(l, q.left); rt = Math.min(rt, q.right); }
      if (s.overflowY !== "visible") { t = Math.max(t, q.top); b = Math.min(b, q.bottom); }
    }
    return rt - l > 0.5 && b - t > 0.5 ? { left: l, top: t, right: rt, bottom: b, width: rt - l, height: b - t } : null;
  }
  // atoms: visible text runs and interactive controls
  const CONTROL = 'a[href],button,input:not([type="hidden"]),select,textarea,summary,[role="button"],[tabindex]:not([tabindex="-1"])';
  const all = [...document.body.querySelectorAll("*")].filter((e) => e !== probe);
  const atoms = [];
  for (const el of all) {
    if (atoms.length > 1500) break;
    const own = [...el.childNodes].filter((n) => n.nodeType === 3 && n.textContent.trim());
    const isControl = el.matches(CONTROL);
    if (!own.length && !isControl) continue;
    if (!visible(el) || srOnly(el) || decorative(el)) continue;
    let rect;
    if (own.length && !isControl) {
      const rg = document.createRange(); let u = null;
      for (const n of own) { rg.selectNodeContents(n); for (const r of rg.getClientRects()) u = u ? { l: Math.min(u.l, r.left), t: Math.min(u.t, r.top), r: Math.max(u.r, r.right), b: Math.max(u.b, r.bottom) } : { l: r.left, t: r.top, r: r.right, b: r.bottom }; }
      if (!u) continue; rect = { left: u.l, top: u.t, right: u.r, bottom: u.b, width: u.r - u.l, height: u.b - u.t };
    } else rect = el.getBoundingClientRect();
    rect = clipped(el, rect); if (!rect) continue;
    atoms.push({ el, rect, control: isControl, text: own.length > 0 });
  }
  const raw = { viewport: [vw, vh], docOverflowX: doc.scrollWidth - doc.clientWidth, docHeight: doc.scrollHeight, findings: [], stats: {}, smallText: {} };
  const add = (kind, el, extra = {}) => raw.findings.push({ kind, selector: sel(el), component: component(el), rect: R(el.getBoundingClientRect()), text: text(el), ...extra });

  // A. technical ---------------------------------------------------------------------------------------
  if (raw.docOverflowX > 1) {
    const past = (e) => { const c = clipped(e, e.getBoundingClientRect()); return !!c && c.right > vw + 1; };   // content inside a scroll/clip box cannot widen the page
    const culprits = all.filter((e) => visible(e) && past(e) && !(e.parentElement && past(e.parentElement)));
    for (const e of culprits.slice(0, 3)) add("page-overflow-x", e, { right: Math.round(e.getBoundingClientRect().right), viewportWidth: vw });
  }
  for (const el of all) {   // content escaping a visible container / clipping / intentional scroll regions
    if (!visible(el) || decorative(el)) continue;
    const s = S(el);
    const boxed = (s.borderTopStyle !== "none" && parseFloat(s.borderTopWidth) > 0) || (rgba(s.backgroundColor) || [0, 0, 0, 0])[3] > 0 || s.boxShadow !== "none";
    const scrollX = ["auto", "scroll"].includes(s.overflowX), clipX = ["hidden", "clip"].includes(s.overflowX), clipY = ["hidden", "clip"].includes(s.overflowY);
    if (scrollX && el.scrollWidth > el.clientWidth + 1) {
      const focusable = el.tabIndex >= 0 || !!el.querySelector(CONTROL);
      raw.findings.push({ kind: "scroll-region", selector: sel(el), component: component(el), rect: R(el.getBoundingClientRect()), keyboard: focusable,
                          named: !!(el.getAttribute("aria-label") || el.getAttribute("aria-labelledby")), scrollWidth: el.scrollWidth, clientWidth: el.clientWidth });
      continue;
    }
    if (boxed && !scrollX && !clipX && el.children.length) {
      const box = el.getBoundingClientRect();
      for (const c of el.children) {
        if (!visible(c) || decorative(c) || ["absolute", "fixed"].includes(S(c).position)) continue;
        const r = c.getBoundingClientRect();
        if (r.right > box.right + 2 && r.width > 0) { add("content-escapes", c, { container: sel(el), by: Math.round(r.right - box.right) }); break; }
      }
    }
    if ((clipX || clipY) && !srOnly(el) && s.textOverflow !== "ellipsis") {
      const box = el.getBoundingClientRect();
      if ((clipX && el.scrollWidth > el.clientWidth + 2) || (clipY && el.scrollHeight > el.clientHeight + 2)) {
        if ([...el.querySelectorAll("*")].concat([el]).some((x) => [...x.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim())))
          add("clipped", el, { scroll: [el.scrollWidth, el.scrollHeight], client: [el.clientWidth, el.clientHeight], box: R(box) });
      }
    }
  }
  for (let i = 0; i < atoms.length; i++) {   // overlap between text runs / controls that are not nested
    const a = atoms[i], ra = a.rect, aa = ra.width * ra.height; if (aa < 4) continue;
    for (let j = i + 1; j < atoms.length; j++) {
      const b = atoms[j], rb = b.rect;
      if (a.el.contains(b.el) || b.el.contains(a.el)) continue;
      const w = Math.min(ra.right, rb.right) - Math.max(ra.left, rb.left), h = Math.min(ra.bottom, rb.bottom) - Math.max(ra.top, rb.top);
      if (w <= 1 || h <= 1) continue;
      const ab = rb.width * rb.height; if (ab < 4) continue;
      if (w * h > Math.max(4, 0.15 * Math.min(aa, ab))) {
        const lab = (x, y) => x.el.tagName === "LABEL" && (x.el.control === y.el || x.el.htmlFor && x.el.htmlFor === y.el.id);
        if (lab(a, b) || lab(b, a)) continue;
        add("overlap", a.el, { other: sel(b.el), otherText: text(b.el), area: Math.round(w * h), controls: a.control || b.control });
      }
    }
  }
  for (const img of document.images) if (img.complete && img.getAttribute("src") && img.naturalWidth === 0) add("missing-image", img, { src: img.getAttribute("src").slice(0, 120) });
  const offcanvas = new Map(), outside = [];
  function coveredBy(el) {   // elementFromPoint only works inside the viewport
    const r = el.getBoundingClientRect(), hit = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
    return hit && hit !== el && !el.contains(hit) && !hit.contains(el) && !(hit.tagName === "LABEL" && hit.control === el) ? hit : null;
  }
  for (const a of atoms.filter((x) => x.control)) {    // hidden / collapsed / obscured controls
    const el = a.el, r = el.getBoundingClientRect();
    if (el.disabled) continue;
    if (r.width < 1 || r.height < 1) { add("control-collapsed", el); continue; }
    if (r.right < 0 || r.bottom < 0 || r.left > doc.scrollWidth) {
      if (el.tabIndex < 0 || el.closest("[inert]")) continue;
      let sc = null;
      for (let e = el.parentElement; e && e !== document.body && e !== doc; e = e.parentElement) {
        const s = S(e); if (["auto", "scroll"].includes(s.overflowX) || ["auto", "scroll"].includes(s.overflowY)) { sc = e; break; } }
      if (sc) { const q = sc.getBoundingClientRect(); if (q.right > 0 && q.left < vw && q.bottom > 0) continue; }   // scroll it into view
      let box = el;
      for (let e = el.parentElement; e && e !== document.body; e = e.parentElement) { const q = e.getBoundingClientRect(); if (q.right <= 0 || q.left >= vw || q.bottom <= 0) box = e; else break; }
      if (box === el) { add("control-offscreen", el); continue; }
      offcanvas.set(box, (offcanvas.get(box) || []).concat([el])); continue;
    }
    if (r.top >= 0 && r.bottom <= vh && r.left >= 0 && r.right <= vw) { const by = coveredBy(el); if (by) add("control-obscured", el, { by: sel(by) }); }
    else outside.push(el);
    if (S(el).pointerEvents === "none") add("control-not-clickable", el);
  }
  for (const el of outside.slice(0, 60)) {   // below the fold: scroll each control to the centre, test, restore
    el.scrollIntoView({ block: "center", inline: "nearest" });
    const r = el.getBoundingClientRect();
    if (r.top >= 0 && r.bottom <= vh && r.left >= 0 && r.right <= vw) { const by = coveredBy(el); if (by) add("control-obscured", el, { by: sel(by) }); }
  }
  scrollTo(0, 0);
  for (const [box, els] of offcanvas) add("offcanvas-focusable", box, { count: els.length, examples: els.slice(0, 3).map(sel), transform: S(box).transform });

  // B. accessibility ---------------------------------------------------------------------------------------
  let unknownBg = 0;
  for (const a of atoms.filter((x) => x.text)) {
    const el = a.el, s = S(el);
    if (el.disabled || el.closest("[disabled]")) continue;
    const fg = rgba(s.color); if (!fg) continue;
    const bg = background(el); if (bg.unknown) { unknownBg++; continue; }
    const fs = parseFloat(s.fontSize), large = fs >= 24 || (fs >= 18.66 && parseInt(s.fontWeight) >= 700);
    const r = ratio(over(fg, bg.color), bg.color), need = large ? 3 : 4.5;
    if (r < need) add("low-contrast", el, { ratio: Math.round(r * 100) / 100, required: need, color: s.color, background: `rgb(${bg.color.slice(0, 3).map(Math.round).join(", ")})`, fontSize: fs });
    if (fs < 12) { const k = component(el); (raw.smallText[k] ||= { count: 0, sizes: [], example: sel(el), rect: R(el.getBoundingClientRect()) }); raw.smallText[k].count++; if (!raw.smallText[k].sizes.includes(fs)) raw.smallText[k].sizes.push(fs); }
  }
  raw.stats.contrastUnknown = unknownBg;
  const controls = atoms.filter((x) => x.control).map((x) => x.el);
  const rects = controls.map((e) => e.getBoundingClientRect());
  controls.forEach((el, i) => {   // WCAG 2.2 SC 2.5.8 target size (minimum) with the spacing exception; inline links exempt
    const r = rects[i]; if (r.width >= 24 && r.height >= 24) return;
    if (el.tagName === "A" && [...el.parentElement.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim().length > 1)) return;
    if (["INPUT"].includes(el.tagName) && ["checkbox", "radio"].includes(el.type) && el.closest("label")) return;
    const cx = r.left + r.width / 2, cy = r.top + r.height / 2;
    const clash = rects.some((q, j) => j !== i && !controls[j].contains(el) && !el.contains(controls[j]) && Math.min(cx + 12, q.right) > Math.max(cx - 12, q.left) && Math.min(cy + 12, q.bottom) > Math.max(cy - 12, q.top));
    if (clash) add("small-target", el, { size: [Math.round(r.width), Math.round(r.height)] });
  });
  for (const el of document.querySelectorAll("[tabindex]")) if (el.tabIndex > 0) add("positive-tabindex", el, { tabindex: el.tabIndex });

  // C. consistency -----------------------------------------------------------------------------------------
  const fontUse = {}, colorUse = {}, spaceUse = {};
  const bump = (map, key, el) => { const m = map[key] || (map[key] = { count: 0, examples: [] }); m.count++; if (m.examples.length < 3) m.examples.push(sel(el)); };
  let tokened = false;
  for (const a of atoms.filter((x) => x.text)) {
    const el = a.el, s = S(el), t = tokens(el);
    if (t.fontSizes.size) {
      tokened = true;
      const fs = Math.round(parseFloat(s.fontSize) * 10) / 10;
      if (!near(t.fontSizes, fs, 0.5) && !el.closest("input,select,textarea,button")) bump(fontUse, `${fs}px|${component(el)}`, el);
    }
    if (t.colors.length) { const c = rgba(s.color); if (c && c[3] > 0.5 && !nearColor(t.colors, c)) bump(colorUse, `${s.color}|${component(el)}`, el); }
  }
  for (const el of all) {
    if (!visible(el) || decorative(el) || el.closest("svg")) continue;
    const t = tokens(el); if (!t.spaces.size) continue;
    const s = S(el);
    for (const p of ["paddingTop", "paddingRight", "paddingBottom", "paddingLeft", "rowGap", "columnGap"]) {
      const v = parseFloat(s[p]); if (!v || isNaN(v)) continue;
      if (!near(t.spaces, v, 0.5) && v > 2) bump(spaceUse, `${p}:${Math.round(v * 10) / 10}px|${component(el)}`, el);
    }
    const bg = rgba(s.backgroundColor); if (bg && bg[3] > 0.5 && t.colors.length && !nearColor(t.colors, bg) && !el.matches("input,select,textarea,meter,progress,option")) bump(colorUse, `bg ${s.backgroundColor}|${component(el)}`, el);
  }
  raw.consistency = { tokens: tokened, tokenCount: names.length, fontOffScale: fontUse, colorOffPalette: colorUse, spacingOffScale: spaceUse };
  // alignment: vertically stacked siblings whose left edges differ by 1–4 px (likely unintended)
  const misaligned = [];
  for (const el of all) {
    if (el.closest("svg")) continue;   // SVG children are positioned by coordinates, not flow
    const kids = [...el.children].filter((c) => visible(c) && !decorative(c) && !["absolute", "fixed"].includes(S(c).position));
    if (kids.length < 2 || S(el).display.includes("flex") && S(el).flexDirection.startsWith("row") || S(el).display.includes("grid")) continue;
    const lefts = kids.map((c) => Math.round(c.getBoundingClientRect().left));
    const mode = lefts.sort((a, b) => lefts.filter((v) => v === b).length - lefts.filter((v) => v === a).length)[0];
    kids.forEach((c) => { const d = Math.abs(Math.round(c.getBoundingClientRect().left) - mode); if (d >= 1 && d <= 4) misaligned.push(c); });
  }
  for (const c of misaligned.slice(0, 5)) add("misaligned", c, { parent: sel(c.parentElement) });
  // component style signatures (compared across pages in Python)
  const sigs = {};
  for (const el of document.querySelectorAll("main button, main .panel, main h1, main h2, main table, main input, main select, header nav a, .status, [class*='badge']")) {
    if (!visible(el) || ["checkbox", "radio"].includes(el.type)) continue;   // native check/radio: font metrics are not visible
    const s = S(el);
    const key = el.tagName.toLowerCase() + (el.tagName === "INPUT" ? `[type=${el.type}]` : "") + [...el.classList].sort().map((c) => "." + c).join("") + (el.getAttribute("aria-current") ? "[current]" : "");
    const sig = [s.fontSize, s.fontWeight, s.fontFamily.split(",")[0], s.color, s.backgroundColor, s.borderTopColor, s.borderTopWidth, s.borderRadius, s.boxShadow === "none" ? "none" : "shadow"].join("|");
    (sigs[key] ||= {}); (sigs[key][sig] ||= []).push(sel(el));
  }
  raw.signatures = Object.fromEntries(Object.entries(sigs).map(([k, v]) => [k, Object.fromEntries(Object.entries(v).map(([s, list]) => [s, list.slice(0, 3)]))]));
  const states = {};
  for (const el of document.querySelectorAll(".status, [class*='badge'], [role='status']")) {
    if (!visible(el)) continue; const s = S(el);
    (states[text(el)] ||= new Set()).add([s.color, s.backgroundColor, s.borderTopColor].join("|"));
  }
  raw.statusStyles = Object.fromEntries(Object.entries(states).map(([k, v]) => [k, [...v]]));
  raw.rootTokens = Object.fromEntries(names.filter((n) => n.startsWith("--ade-")).map((n) => [n, S(doc).getPropertyValue(n).trim()]));

  // D. heuristic layout metrics (descriptive, not a score) ------------------------------------------------
  const main = document.querySelector("main") || document.body, mr = main.getBoundingClientRect();
  const inMain = atoms.filter((a) => main.contains(a.el));
  const area = Math.max(1, mr.width * Math.max(1, Math.min(mr.height, doc.scrollHeight)));
  const ink = inMain.reduce((s, a) => s + a.rect.width * a.rect.height, 0);
  let cx = 0, wsum = 0; for (const a of inMain) { const w = a.rect.width * a.rect.height; cx += w * (a.rect.left + a.rect.width / 2); wsum += w; }
  const lines = [...main.querySelectorAll("p,li,dd,td,blockquote")].filter(visible).map((e) => {
    const rg = document.createRange(); rg.selectNodeContents(e); const n = new Set([...rg.getClientRects()].map((r) => Math.round(r.top))).size || 1;
    return Math.round((e.innerText || "").length / n);
  });
  raw.metrics = {
    textCoverage: Math.round(1000 * ink / area) / 1000,
    charsPer10kPx: Math.round(10000 * inMain.reduce((s, a) => s + (a.el.innerText || "").length * (a.text ? 1 : 0), 0) / area * 100) / 100,
    distinctFontSizes: new Set(inMain.map((a) => S(a.el).fontSize)).size,
    headings: [...document.querySelectorAll("h1,h2,h3,h4,h5,h6")].filter(visible).map((h) => +h.tagName[1]),
    centroidOffset: wsum ? Math.round(1000 * ((cx / wsum) - (mr.left + mr.width / 2)) / mr.width) / 1000 : 0,
    maxLineChars: lines.length ? Math.max(...lines) : 0,
    controlsAboveFold: controls.filter((e) => e.getBoundingClientRect().top < vh).length,
    mainWidth: Math.round(mr.width),
  };
  probe.remove();
  return raw;
}

// ---------------------------------------------------------------- keyboard walk (real key presses)
async function keyboard(page, maxTab) {
  await page.evaluate(() => {
    const T = 'a[href],button,input:not([type="hidden"]),select,textarea,summary,[tabindex]';
    const list = [...document.querySelectorAll(T)].filter((e) => !e.disabled && e.tabIndex >= 0 && e.getClientRects().length && getComputedStyle(e).visibility !== "hidden");
    const look = (e) => { const s = getComputedStyle(e); return [s.outlineStyle, s.outlineWidth, s.outlineColor, s.boxShadow, s.borderTopColor, s.backgroundColor, s.color, s.textDecorationLine].join("|"); };
    window.__adeTab = { list, rest: list.map(look), prev: null };
    document.activeElement && document.activeElement.blur(); scrollTo(0, 0);
  });
  const n = await page.evaluate(() => window.__adeTab.list.length);
  const steps = [];
  for (let i = 0; i < Math.min(n, maxTab); i++) {
    await page.keyboard.press("Tab");
    steps.push(await page.evaluate(() => {
      const a = document.activeElement, T = window.__adeTab;
      if (!a || a === document.body) return { lost: true, after: T.list.indexOf(T.prev), total: T.list.length };
      const same = a === T.prev; T.prev = a;
      const k = T.list.indexOf(a), s = getComputedStyle(a), r = a.getBoundingClientRect();
      const look = [s.outlineStyle, s.outlineWidth, s.outlineColor, s.boxShadow, s.borderTopColor, s.backgroundColor, s.color, s.textDecorationLine].join("|");
      const ring = (s.outlineStyle !== "none" && parseFloat(s.outlineWidth) >= 1 && !/rgba\(0, 0, 0, 0\)|transparent/.test(s.outlineColor)) || s.boxShadow !== "none";
      const hit = r.width && r.height ? document.elementFromPoint(Math.min(innerWidth - 1, Math.max(0, r.left + r.width / 2)), Math.min(innerHeight - 1, Math.max(0, r.top + r.height / 2))) : null;
      let p = []; for (let e = a; e && e !== document.body && p.length < 3; e = e.parentElement) p.unshift(e.tagName.toLowerCase() + (e.classList[0] ? "." + e.classList[0] : ""));
      return { index: k, same, type: a.type || "", selector: p.join(" > "), text: (a.innerText || a.value || a.getAttribute("aria-label") || "").trim().slice(0, 40),
               rect: { x: Math.round(r.left + scrollX), y: Math.round(r.top + scrollY), w: Math.round(r.width), h: Math.round(r.height) },
               indicator: ring ? "ring" : (k >= 0 && look !== T.rest[k] ? "style-change" : "none"),
               visible: r.width > 0 && r.height > 0, offscreen: r.right <= 0 || r.bottom <= 0 || r.left >= innerWidth, obscured: !!(hit && hit !== a && !a.contains(hit) && !hit.contains(a) && !(hit.tagName === "LABEL" && hit.control === a)) };
    }));
    if (steps.at(-1).lost) break;
  }
  return { tabbable: n, steps };
}

// ---------------------------------------------------------------- driver
const browser = await chromium.launch({ executablePath: job.edge, chromiumSandbox: true, headless: true,
  args: ["--disable-background-networking", "--disable-component-update", "--disable-sync", "--disable-lcd-text"] });
const result = { schema: "ade.visual-raw/1", browser: browser.version(), axe: AXE_VERSION, origin: job.origin, runs: [] };
async function context() {
  // file:// pages are opaque origins in Chromium, so a page CSP of 'self' would block the site's own files:
  // file:// jobs bypass the page CSP (same as site_check.mjs); network schemes are still aborted.
  const ctx = await browser.newContext({ serviceWorkers: "block", reducedMotion: "reduce", bypassCSP: local });
  ctx.blocked = [];
  const block = (route) => { ctx.blocked.push(route.request().url().slice(0, 120)); return route.abort(); };
  if (local) await ctx.route(/^(https?|wss?|ftp):/, block);
  else await ctx.route("**/*", (route) => allowed(route.request().url()) ? route.continue() : block(route));
  await ctx.addInitScript(() => {
    window.__adeShift = [];
    try { new PerformanceObserver((l) => { for (const e of l.getEntries()) if (!e.hadRecentInput) window.__adeShift.push({ value: e.value,
      sources: (e.sources || []).map((s) => s.node && s.node.nodeType === 1 ? s.node.tagName.toLowerCase() + (s.node.classList[0] ? "." + s.node.classList[0] : "") : "?") }); })
      .observe({ type: "layout-shift", buffered: true }); } catch (e) { /* unsupported */ }
  });
  return ctx;
}
async function login(ctx) {
  const page = await ctx.newPage();
  await page.goto(job.login.url);
  for (const [label, value] of job.login.fields) await page.getByLabel(label, { exact: true }).fill(value);
  await page.getByRole("button", { name: job.login.submit }).click();
  await page.waitForLoadState("load");
  await page.close();
}
const maxCrops = job.maxCrops ?? 12, maxTab = job.maxTab ?? 60;
const anon = await context(), authed = await context();
if (job.login) await login(authed);
try {
  for (const [w, h] of job.viewports) {
    for (const pg of job.pages) {
      const ctx = pg.anonymous ? anon : authed;
      const page = await ctx.newPage();
      await page.setViewportSize({ width: w, height: h });
      const bad = [], done = new Set();
      page.on("requestfinished", (r) => done.add(r.url().slice(0, 160)));
      page.on("requestfailed", (r) => { if (allowed(r.url())) bad.push({ url: r.url().slice(0, 160), error: r.failure()?.errorText }); });
      page.on("response", (r) => { if (r.status() >= 400 && r.url() !== page.url()) bad.push({ url: r.url().slice(0, 160), status: r.status() }); });
      const errors = []; page.on("pageerror", (e) => errors.push(e.message.slice(0, 200)));
      const resp = await page.goto(pg.url);
      if (pg.waitFor) await page.waitForSelector(pg.waitFor, { timeout: 10000 });
      await page.waitForTimeout(job.settleMs ?? 600);
      const raw = await page.evaluate(collect, await sheetTexts(page));
      raw.resources = bad.filter((b) => !done.has(b.url));
      raw.layoutShift = await page.evaluate(() => window.__adeShift || []);
      raw.pageErrors = errors; raw.status = resp ? resp.status() : null;
      raw.blocked = ctx.blocked.splice(0);
      raw.axe = await page.evaluate(async ({ src, tags }) => {
        if (!window.axe) (0, eval)(src);
        const r = await window.axe.run(document, { runOnly: tags, resultTypes: ["violations"] });
        return r.violations.map((v) => ({ id: v.id, impact: v.impact, help: v.help, nodes: v.nodes.slice(0, 5).map((n) => ({ target: n.target.join(" "), summary: (n.failureSummary || "").slice(0, 200) })) }));
      }, { src: AXE, tags: TAGS });
      const shot = `shots/${pg.name}-${w}.png`;
      await page.evaluate(() => scrollTo(0, 0));
      await page.screenshot({ path: path.join(OUT, shot), fullPage: true, animations: "disabled" });
      raw.screenshot = shot;
      let n = 0;
      for (const f of raw.findings) {
        if (n >= maxCrops || !f.rect || f.kind === "scroll-region" || f.rect.w < 1 || f.rect.h < 1) continue;
        const pad = 12, x = Math.max(0, f.rect.x - pad), y = Math.max(0, f.rect.y - pad);
        const clip = { x, y, width: Math.min(f.rect.w + 2 * pad, Math.max(1, raw.viewport[0] + raw.docOverflowX - x)), height: Math.min(f.rect.h + 2 * pad, Math.max(1, raw.docHeight - y)) };
        if (clip.width < 2 || clip.height < 2) continue;
        f.crop = `shots/${pg.name}-${w}-${++n}.png`;
        try { await page.screenshot({ path: path.join(OUT, f.crop), clip, fullPage: true, animations: "disabled" }); } catch (e) { delete f.crop; }
      }
      if (!job.keyboardWidths || job.keyboardWidths.includes(w)) raw.keyboard = await keyboard(page, maxTab);
      result.runs.push({ page: pg.name, url: pg.url, viewport: [w, h], raw });
      await page.close();
    }
  }
} finally {
  fs.writeFileSync(path.join(OUT, "raw.json"), JSON.stringify(result, null, 1));
  await browser.close();
}
console.log(JSON.stringify({ ok: true, runs: result.runs.length }));
