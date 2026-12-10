// MapleStruct research capture: real browser (playwright-core + locally installed Edge) → screenshots, DOM, computed CSS,
// layout and visual metrics, axe-core scan. Invoked by `python scripts/maplestruct.py design capture …` (Python checks URL
// policy and robots.txt first and runs the network guard). Usage: node tools/js/capture.mjs <job.json>
//   job = {edge, proxy, outDir, items: [{id, url}], viewports: [[w,h],…], timeoutMs}
// Safety (Phase 03.2): ALL browser traffic goes through the network guard (`job.proxy`, see guarded_browser.mjs);
// without it the script refuses to run. A loopback canary self-check runs first; if the canary is reached the run is
// aborted before any page is opened. In addition: fresh incognito context per page, downloads refused, service workers
// blocked, non-http(s) schemes and private IP literals aborted early (defence in depth), viewport-only screenshots.
// Page content is untrusted data: we only measure it; nothing from the page is executed outside the page.
import { launchGuarded, canaryCheck } from "./guarded_browser.mjs";
import fs from "node:fs";
import path from "node:path";
import { createHash } from "node:crypto";
import { fileURLToPath } from "node:url";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const AXE = fs.readFileSync(path.join(HERE, "node_modules", "axe-core", "axe.min.js"), "utf8");
const job = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));

function privateHost(h) {
  h = h.replace(/^\[|\]$/g, "").toLowerCase();
  if (h === "localhost" || h.endsWith(".localhost") || h.endsWith(".local") || h.endsWith(".internal")) return true;
  if (/^(127\.|10\.|0\.|169\.254\.|192\.168\.)/.test(h) || /^172\.(1[6-9]|2\d|3[01])\./.test(h) || /^100\.(6[4-9]|[7-9]\d|1[01]\d|12[0-7])\./.test(h)) return true;
  if (h === "::1" || h.startsWith("fc") || h.startsWith("fd") || h.startsWith("fe80")) return h.includes(":");
  return false;
}

// Runs inside the page. Returns measurements only (no page text beyond short heading samples).
function measure() {
  const vw = innerWidth, vh = innerHeight, out = {};
  const cs = (el) => getComputedStyle(el);
  const vis = (el) => { const r = el.getBoundingClientRect(); const s = cs(el); return r.width > 0 && r.height > 0 && s.visibility !== "hidden" && s.display !== "none" && +s.opacity > 0; };
  const inc = (m, k, w = 1) => { if (k === "" || k == null) return; m[k] = (m[k] || 0) + w; };
  const top = (m, n = 12) => Object.entries(m).sort((a, b) => b[1] - a[1]).slice(0, n).map(([k, v]) => [k, Math.round(v)]);
  out.title = document.title.slice(0, 120);
  out.lang = document.documentElement.lang || "";
  out.viewport = [vw, vh];
  out.counts = {};
  for (const [k, q] of Object.entries({header: "header,[role=banner]", nav: "nav,[role=navigation]", main: "main,[role=main]", aside: "aside,[role=complementary]",
       footer: "footer,[role=contentinfo]", h1: "h1", h2: "h2", h3: "h3", table: "table", form: "form", input: "input,select,textarea",
       button: "button,[role=button]", link: "a[href]", img: "img", svg: "svg", iframe: "iframe"})) out.counts[k] = document.querySelectorAll(q).length;
  out.headings = [...document.querySelectorAll("h1,h2,h3")].filter(vis).slice(0, 8).map((h) => [h.tagName.toLowerCase(), h.textContent.trim().replace(/\s+/g, " ").slice(0, 60)]);
  const hEl = [...document.querySelectorAll("h1,h2")].find(vis);
  out.headingFamily = hEl ? cs(hEl).fontFamily.split(",")[0].replace(/["']/g, "").trim() : null;
  out.headingSize = hEl ? Math.round(parseFloat(cs(hEl).fontSize)) : null;
  out.headingWeight = hEl ? cs(hEl).fontWeight : null;
  out.headingTransform = hEl ? cs(hEl).textTransform : null;
  const fonts = {}, sizes = {}, colors = {}, bgs = {}, radii = {}, spacing = {}, weights = {}, lineHeights = {};
  let shadowed = 0, bordered = 0, boxes = 0, cards = 0, cardShadow = 0, cardBorder = 0, cardRadius = [];
  const els = [...document.body.querySelectorAll("*")].slice(0, 4000);
  for (const el of els) {
    if (!vis(el)) continue;
    const s = cs(el), r = el.getBoundingClientRect();
    if (r.bottom < 0 || r.top > vh * 3) continue;
    const ownText = [...el.childNodes].filter((n) => n.nodeType === 3).map((n) => n.textContent.trim()).join("").length;
    if (ownText) {
      inc(fonts, s.fontFamily.split(",")[0].replace(/["']/g, "").trim(), ownText);
      inc(sizes, Math.round(parseFloat(s.fontSize)), ownText);
      inc(weights, s.fontWeight, ownText);
      inc(colors, s.color, ownText);
      const lh = parseFloat(s.lineHeight); if (lh) inc(lineHeights, (lh / parseFloat(s.fontSize)).toFixed(2), ownText);
    }
    if (s.backgroundColor && !/rgba\(0, 0, 0, 0\)|transparent/.test(s.backgroundColor)) inc(bgs, s.backgroundColor, r.width * r.height / 1000);
    const rad = parseFloat(s.borderTopLeftRadius); if (rad > 0 && rad < 100) inc(radii, Math.round(rad));
    for (const p of ["paddingTop", "paddingLeft", "marginTop", "rowGap", "columnGap"]) { const v = parseFloat(s[p]); if (v > 0 && v <= 96) inc(spacing, Math.round(v)); }
    const hasShadow = s.boxShadow && s.boxShadow !== "none", hasBorder = parseFloat(s.borderTopWidth) > 0 && !/rgba\(0, 0, 0, 0\)/.test(s.borderTopColor);
    if (r.width > 40 && r.height > 20) { boxes++; if (hasShadow) shadowed++; if (hasBorder) bordered++; }
    const opaque = s.backgroundColor && !/rgba\(0, 0, 0, 0\)/.test(s.backgroundColor);
    if (r.width >= 160 && r.height >= 80 && r.width < vw * 0.98 && (hasShadow || hasBorder || (opaque && rad >= 4))) {
      cards++; if (hasShadow) cardShadow++; if (hasBorder) cardBorder++; cardRadius.push(Math.round(rad));
    }
  }
  // content canvas: first opaque background behind the point at 60%/55% of the viewport
  const opaqueBg = (el) => { while (el && el !== document.documentElement) { const b = cs(el).backgroundColor; if (b && !/rgba\(0, 0, 0, 0\)|transparent/.test(b)) return b; el = el.parentElement; } return cs(document.documentElement).backgroundColor; };
  // skip full-viewport fixed layers (modal backdrops, cookie walls) so they do not count as the canvas
  const overlay = (el) => { for (let e = el; e && e !== document.documentElement; e = e.parentElement) { const s = cs(e), r = e.getBoundingClientRect(); if (s.position === "fixed" && r.width >= vw * 0.8 && r.height >= vh * 0.8) return true; } return false; };
  const stack = document.elementsFromPoint(Math.round(vw * 0.45), Math.round(vh * 0.55));
  out.overlaySkipped = stack.length > 0 && overlay(stack[0]);
  out.canvas = opaqueBg(stack.find((e) => !overlay(e)) || document.body);
  // interactive colours: filled buttons and link text (accent evidence)
  const inter = {};
  for (const el of [...document.querySelectorAll("button,a[href],[role=button],input[type=submit]")].filter(vis).slice(0, 300)) {
    const s = cs(el); inc(inter, s.color, 1);
    if (!/rgba\(0, 0, 0, 0\)|transparent/.test(s.backgroundColor)) inc(inter, s.backgroundColor, 3);
  }
  out.interactive = top(inter, 10);
  out.typography = {families: top(fonts, 6), sizes: top(sizes, 12), weights: top(weights, 6), lineHeights: top(lineHeights, 6)};
  out.color = {text: top(colors, 8), backgrounds: top(bgs, 8), body: cs(document.body).backgroundColor, html: cs(document.documentElement).backgroundColor};
  out.shape = {radii: top(radii, 10), shadowShare: boxes ? +(shadowed / boxes).toFixed(3) : 0, borderShare: boxes ? +(bordered / boxes).toFixed(3) : 0,
               cards, cardShadow, cardBorder, cardRadiusMedian: cardRadius.length ? cardRadius.sort((a, b) => a - b)[cardRadius.length >> 1] : null};
  out.spacing = top(spacing, 12);
  // layout: navigation pattern, content width, grid use, row/control heights
  const big = [...document.querySelectorAll("nav,aside,header,[role=navigation],[role=banner]")].filter(vis).map((e) => {
    const r = e.getBoundingClientRect(), s = cs(e); return {tag: e.tagName.toLowerCase(), x: Math.round(r.left), y: Math.round(r.top), w: Math.round(r.width), h: Math.round(r.height), pos: s.position, bg: opaqueBg(e)};
  });
  const sidebar = big.find((b) => b.x <= 8 && b.w >= 56 && b.w <= 340 && b.h >= vh * 0.6);
  const topbar = big.find((b) => b.y <= 8 && b.w >= vw * 0.9 && b.h <= 160);
  const main = document.querySelector("main,[role=main]") || document.body;
  let contentMax = 0;
  for (const el of main.querySelectorAll("*")) { const s = cs(el); if (s.maxWidth !== "none" && parseFloat(s.maxWidth) > 400) contentMax = Math.max(contentMax, Math.min(parseFloat(s.maxWidth), vw)); if (contentMax) break; }
  const grids = [...document.querySelectorAll("*")].slice(0, 4000).filter((e) => cs(e).display.includes("grid")).length;
  const rows = [...document.querySelectorAll("tbody tr")].filter(vis).slice(0, 20).map((tr) => Math.round(tr.getBoundingClientRect().height));
  const ctrls = [...document.querySelectorAll("button,input:not([type=checkbox]):not([type=radio]),select")].filter(vis).slice(0, 30).map((c) => Math.round(c.getBoundingClientRect().height));
  const med = (a) => a.length ? a.sort((x, y) => x - y)[a.length >> 1] : null;
  out.layout = {sidebar: sidebar || null, topbar: topbar || null, landmarks: big.slice(0, 6), contentMaxWidth: contentMax || null,
                mainWidth: Math.round(main.getBoundingClientRect().width), gridContainers: grids, tableRowHeightMedian: med(rows), controlHeightMedian: med(ctrls),
                scrollHeight: document.documentElement.scrollHeight, horizontalOverflow: document.documentElement.scrollWidth - document.documentElement.clientWidth};
  return out;
}

if (!job.proxy) { console.log(JSON.stringify({error: "refused: no network guard (job.proxy) — unguarded capture is disabled"})); process.exit(3); }
const browser = await launchGuarded(job.edge, job.proxy);
const canary = await canaryCheck(browser);
if (!canary.ok) {
  await browser.close();
  console.log(JSON.stringify({error: "isolation self-check failed: loopback canary was reached — capture aborted", canary}));
  process.exit(4);
}
const results = [];
for (const item of job.items) {
  const dir = path.join(job.outDir, item.id);
  fs.mkdirSync(dir, {recursive: true});
  const rec = {id: item.id, url: item.url, capturedAt: new Date().toISOString(), browser: browser.version(), tool: "playwright-core " + JSON.parse(fs.readFileSync(path.join(HERE, "node_modules", "playwright-core", "package.json"), "utf8")).version, viewports: [], blocked: []};
  for (const [w, h] of job.viewports) {
    const ctx = await browser.newContext({viewport: {width: w, height: h}, acceptDownloads: false, serviceWorkers: "block", javaScriptEnabled: true,
                                          userAgent: undefined, locale: "en-US", reducedMotion: "reduce"});
    await ctx.route("**/*", (route) => {
      let u; try { u = new URL(route.request().url()); } catch { return route.abort(); }
      if (!/^https?:$/.test(u.protocol) && u.protocol !== "data:" && u.protocol !== "blob:") { rec.blocked.push(u.protocol); return route.abort(); }
      if (/^https?:$/.test(u.protocol) && privateHost(u.hostname)) { rec.blocked.push(u.hostname); return route.abort(); }
      return route.continue();
    });
    const page = await ctx.newPage();
    const v = {viewport: [w, h]};
    try {
      const resp = await page.goto(item.url, {waitUntil: "load", timeout: job.timeoutMs || 45000});
      v.status = resp ? resp.status() : null;
      v.finalUrl = page.url();
      await page.waitForTimeout(1500);
      await page.keyboard.press("Escape").catch(() => {}); // close first-visit dialogs if they listen for Escape
      await page.waitForTimeout(300);
      v.metrics = await page.evaluate(measure);
      const shot = path.join(dir, `${w}x${h}.png`);
      await page.screenshot({path: shot, fullPage: false});
      v.screenshot = {file: path.basename(shot), sha256: createHash("sha256").update(fs.readFileSync(shot)).digest("hex")};
      if (w >= 1024) { // axe once per page (desktop); evaluate is not subject to the page's CSP
        const axe = await page.evaluate(async (src) => { eval(src); const r = await window.axe.run(document, {runOnly: ["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"], resultTypes: ["violations"]});
          return {version: r.testEngine.version, violations: r.violations.map((x) => ({id: x.id, impact: x.impact, nodes: x.nodes.length, help: x.help}))}; }, AXE);
        v.axe = axe;
      }
    } catch (e) { v.error = String(e && e.message || e).split("\n")[0]; }
    rec.viewports.push(v);
    await ctx.close();
  }
  rec.blocked = [...new Set(rec.blocked)];
  fs.writeFileSync(path.join(dir, "capture.json"), JSON.stringify(rec, null, 1));
  results.push({id: item.id, ok: rec.viewports.every((v) => !v.error), errors: rec.viewports.filter((v) => v.error).map((v) => v.error)});
}
await browser.close();
console.log(JSON.stringify({results, canary}));
