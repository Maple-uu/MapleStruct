// MapleStruct Phase 08.2b: theme audit and same-page comparison, in real Edge, through the local workspace server.
// Usage: node tools/js/site_theme_audit.mjs <edge.exe> <login-url> <job.json> <out-dir>
//   job.json: {"path": "/ui/canvas.html?source=migrate", "site": <optional ade.site document to show instead>,
//              "themes": [{"id", "label", "css"}], "devices": {"desktop": 1280, ...}, "pages": [optional page ids],
//              "issueShots": 2, "compare": {"page": "dashboard", "width": 1280, "height": 860, "devices": ["desktop", "mobile"]}}
// For every theme × device × page it renders the site with the shared renderer and checks, in the page:
//   page-hscroll   the page scrolls sideways
//   off-screen     an element sticks out of the window (outside its own scroll box)
//   inner-hscroll  a box (usually a table) needs sideways scrolling inside the page
//   truncated      text is cut off (ellipsis or clipped by its box)
//   orphan         a CJK paragraph or heading ends with one character alone on its last line
//   label-wrap     a short label (button, tab, nav item, badge, table header, field label) breaks over two lines
//   overlap        two elements of one section overlap
// Writes audit.json (all findings), issue screenshots (problem elements outlined in red, first N per theme) and, with
// "compare", one screenshot per theme of the same page at the same size plus a side-by-side sheet and an overview.
// Only http://127.0.0.1:<port> is reachable; every other request is aborted.
import { chromium } from "playwright-core";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const [edge, url, jobFile, outDir] = process.argv.slice(2);
const origin = new URL(url).origin;
const job = JSON.parse(fs.readFileSync(jobFile, "utf8").replace(/^﻿/, ""));
fs.mkdirSync(outDir, { recursive: true });
const devices = job.devices || { desktop: 1280, tablet: 820, mobile: 390 };
const AXE = fs.readFileSync(path.join(path.dirname(fileURLToPath(import.meta.url)), "node_modules", "axe-core", "axe.min.js"), "utf8");

function check() {
  const out = [], vw = innerWidth, app = document.getElementById("app");
  const CJK = /[㐀-鿿豈-﫿]/;
  const PUNCT = /^[\s，。、；：！？）》」』】”’,.;:!?)\]]*$/;
  const sel = (el) => {
    const parts = [];
    for (let e = el; e && e !== app && parts.length < 4; e = e.parentElement) {
      let s = e.tagName.toLowerCase();
      if (e.id) { s += "#" + e.id; parts.unshift(s); break; }
      const c = (e.getAttribute("class") || "").split(/\s+/).filter((x) => x && !/^ade-ph$/.test(x)).slice(0, 2);
      if (c.length) s += "." + c.join(".");
      const b = e.getAttribute("data-block-id"); if (b) s += `[data-block-id=${b}]`;
      parts.unshift(s);
    }
    return parts.join(" > ");
  };
  const txt = (el) => (el.textContent || "").replace(/\s+/g, " ").trim().slice(0, 40);
  const mark = (el, kind, detail) => { el.setAttribute("data-audit", kind); out.push({ kind, sel: sel(el), text: txt(el), detail: detail || "" }); };
  const scroller = (el) => {
    for (let e = el.parentElement; e && e !== document.body; e = e.parentElement) {
      const o = getComputedStyle(e).overflowX;
      if (o === "auto" || o === "scroll" || o === "hidden" || o === "clip") return e;
    }
    return null;
  };
  document.querySelectorAll("[data-audit]").forEach((e) => e.removeAttribute("data-audit"));
  const de = document.documentElement;
  if (de.scrollWidth > vw + 1) out.push({ kind: "page-hscroll", sel: "html", text: "", detail: `${de.scrollWidth} > ${vw}` });
  const LABEL = "button, a, th, label, legend, .badge, .tag, .nav-item, .tab, [role=tab], .kpi-label, .stat-label, .btn, .user-chip, .brand";
  for (const el of app.querySelectorAll("*")) {
    if (!el.getClientRects().length) continue;
    const cs = getComputedStyle(el);
    if (cs.visibility === "hidden" || cs.display === "contents") continue;
    if (el.closest(".sr-only, [hidden], .scrim, .notif-panel")) continue;
    const r = el.getBoundingClientRect();
    if (r.width < 1 || r.height < 1) continue;
    if (el.clientWidth <= 2 && el.clientHeight <= 2) continue; // visually hidden on purpose (e.g. rail navigation labels)
    const own = [...el.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim());
    // a box that needs sideways scrolling inside the page
    if ((cs.overflowX === "auto" || cs.overflowX === "scroll") && el.scrollWidth > el.clientWidth + 1 && el.clientWidth > 0) mark(el, "inner-hscroll", `${el.scrollWidth} > ${el.clientWidth}`);
    // outside the window, unless a scroll box of its own holds it
    if ((r.right > vw + 1 || r.left < -1) && !scroller(el)) mark(el, "off-screen", `x ${Math.round(r.left)}..${Math.round(r.right)} / ${vw}`);
    // cut-off text
    const titled = el.closest("[title]"), full = titled && titled.getAttribute("title").includes(txt(el).replace(/…$/, ""));
    if (own && !full && el.scrollWidth > el.clientWidth + 1 && (cs.textOverflow === "ellipsis" || cs.overflowX === "hidden" || cs.overflowX === "clip")) mark(el, "truncated", `${el.scrollWidth} > ${el.clientWidth}`);
    if (own && el.scrollHeight > el.clientHeight + 2 && (cs.overflowY === "hidden" || cs.overflowY === "clip") && cs.webkitLineClamp === "none" && el.clientHeight > 0) mark(el, "truncated", `height ${el.scrollHeight} > ${el.clientHeight}`);
    if (!own) continue;
    // line breaks: short labels on two lines; one CJK character alone on the last line
    for (const n of el.childNodes) {
      if (n.nodeType !== 3) continue;
      const s = n.textContent, t = s.trim();
      if (!t) continue;
      const rg = document.createRange();
      rg.selectNodeContents(n);
      const tops = [...new Set([...rg.getClientRects()].filter((q) => q.width > 0).map((q) => Math.round(q.top)))];
      if (tops.length > 1 && t.length <= 12 && el.matches(LABEL)) { mark(el, "label-wrap", `${tops.length} lines`); break; }
      if (tops.length > 1 && CJK.test(t)) {
        // last visible character and the one before it (punctuation counts with its character)
        let i = s.length - 1; while (i > 0 && /\s/.test(s[i])) i--;
        let j = i; while (j > 0 && PUNCT.test(s[j])) j--;
        if (j > 0 && CJK.test(s[j])) {
          const a = document.createRange(), b = document.createRange();
          a.setStart(n, j); a.setEnd(n, j + 1); b.setStart(n, j - 1); b.setEnd(n, j);
          const ra = a.getClientRects()[0], rb = b.getClientRects()[0];
          if (ra && rb && Math.round(ra.top) > Math.round(rb.top) + 2) { mark(el, "orphan", `“${s.slice(j, i + 1)}” alone on the last line`); break; }
        }
      }
    }
  }
  // overlapping blocks inside a section (content grown out of its grid area)
  for (const sec of document.querySelectorAll(".ade-sec")) {
    const bl = [...sec.querySelectorAll(":scope > .ade-grid > .ade-blk")].map((b) => {
      let r = b.getBoundingClientRect();
      for (const c of b.children) { const q = c.getBoundingClientRect(); r = { left: Math.min(r.left, q.left), top: Math.min(r.top, q.top), right: Math.max(r.right, q.right), bottom: Math.max(r.bottom, q.bottom) }; }
      return [b, r];
    });
    for (let i = 0; i < bl.length; i++) for (let k = i + 1; k < bl.length; k++) {
      const [a, ra] = bl[i], [b, rb] = bl[k];
      const ox = Math.min(ra.right, rb.right) - Math.max(ra.left, rb.left), oy = Math.min(ra.bottom, rb.bottom) - Math.max(ra.top, rb.top);
      if (ox > 2 && oy > 2) mark(a, "overlap", `with ${b.getAttribute("data-block-id")}`);
    }
  }
  return out;
}

const browser = await chromium.launch({ executablePath: edge, headless: true });
const report = { themes: [], errors: [] };
try {
  const ctx = await browser.newContext({ viewport: { width: 1280, height: 900 }, serviceWorkers: "block" });
  await ctx.route((u) => !u.href.startsWith(origin), (r) => r.abort());
  const page = await ctx.newPage();
  page.on("console", (m) => { if (m.type() === "error") report.errors.push(m.text()); });
  page.on("pageerror", (e) => report.errors.push(String(e)));
  for (let attempt = 1; ; attempt++) { // the local server can take a moment on its first requests
    try {
      await page.goto(url);
      await page.goto(origin + (job.path || "/ui/canvas.html?source=migrate"));
      await page.waitForSelector("#view .ade-sec", { timeout: 15000 });
      break;
    } catch (e) {
      if (attempt >= 3) throw e;
      report.retries = attempt;
      await page.waitForTimeout(1500);
    }
  }
  report.errors = report.errors.filter((x) => !/ERR_CONNECTION_REFUSED/.test(x) || !report.retries);
  await page.addStyleTag({ content: "[data-audit] { outline: 3px solid #e11d48 !important; outline-offset: 1px; }" });
  if (job.site) await page.evaluate((d) => { window.ADE_CANVAS.site = d; window.MAPLESTRUCT_SITE_RENDER.update(d, false); }, job.site);
  const pages = job.pages || (job.site ? job.site.pages.map((p) => p.id) : await page.evaluate(() => window.ADE_CANVAS.site.pages.map((p) => p.id)));
  report.pages = pages;
  const render = async (themeId, css, dev, pid) => {
    await page.evaluate(([css, themeId, pid]) => {
      const R = window.MAPLESTRUCT_SITE_RENDER;
      if (themeId) { // a site theme named by the document, exactly as the builder and the preview apply it
        R.setThemes({ [themeId]: css }, true);
        const d = JSON.parse(JSON.stringify(window.ADE_CANVAS.site));
        d.theme = themeId;
        R.update(d, false, pid);
      } else { R.setThemeCss(css); R.go(pid); }
    }, [css, themeId, pid]);
    await page.evaluate(() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r))));
    await page.waitForTimeout(60);
  };
  for (const th of job.themes) {
    const row = { id: th.id, label: th.label, findings: [], shots: [] };
    let shots = 0;
    for (const [dev, w] of Object.entries(devices)) {
      await page.setViewportSize({ width: w, height: 900 });
      await page.evaluate(() => window.MAPLESTRUCT_SITE_RENDER.setOpts({}));
      for (const pid of pages) {
        await render(th.useDocTheme ? th.id : null, th.css, dev, pid);
        const f = await page.evaluate(check);
        f.forEach((x) => row.findings.push({ device: dev, page: pid, ...x }));
        if (job.axe && (dev === "desktop" || dev === "mobile")) { // WCAG 2.2 A/AA in every theme (contrast included)
          if (!(await page.evaluate(() => !!window.axe))) await page.evaluate(AXE);
          const v = await page.evaluate(() => axe.run(document.getElementById("app"), { runOnly: ["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"], resultTypes: ["violations"] })
            .then((r) => r.violations.map((x) => ({ id: x.id, impact: x.impact, nodes: x.nodes.slice(0, 3).map((n) => n.target.join(" ")) }))));
          row.axe = (row.axe || 0) + 1;
          v.forEach((x) => row.findings.push({ device: dev, page: pid, kind: "axe", sel: x.nodes.join(", "), text: x.id, detail: x.impact }));
        }
        const real = f.filter((x) => x.kind !== "inner-hscroll");
        if (real.length && shots < (job.issueShots ?? 2)) {
          const file = `issue-${th.id}-${dev}-${pid}.png`;
          await page.screenshot({ path: path.join(outDir, file), fullPage: true });
          row.shots.push(file); shots++;
        }
      }
    }
    report.themes.push(row);
    console.log(JSON.stringify({ theme: th.id, findings: row.findings.length }));
  }
  // same page, same content, same size: one picture per theme, then a side-by-side sheet and an overview
  if (job.compare) {
    const c = job.compare, sheets = {};
    for (const dev of c.devices || ["desktop"]) {
      const w = dev === "desktop" ? c.width || 1280 : devices[dev], h = dev === "desktop" ? c.height || 860 : 760;
      await page.setViewportSize({ width: w, height: h });
      await page.evaluate(() => window.MAPLESTRUCT_SITE_RENDER.setOpts({}));
      sheets[dev] = [];
      for (const th of job.themes) {
        await render(th.useDocTheme ? th.id : null, th.css, dev, c.page);
        await page.evaluate(() => window.scrollTo(0, 0));
        const file = `compare-${c.page}-${dev}-${th.id}.png`;
        await page.screenshot({ path: path.join(outDir, file) });
        sheets[dev].push({ file, label: th.label, id: th.id });
      }
    }
    const sheet = async (items, cols, cellW, name, title) => {
      const html = `<!doctype html><meta charset="utf-8"><style>body{margin:0;padding:24px;background:#e9ecf1;font:14px "Microsoft YaHei UI","Microsoft YaHei",system-ui,sans-serif;color:#1d2330}
        h1{font-size:18px;margin:0 0 4px}p{margin:0 0 16px;color:#566070}.g{display:grid;grid-template-columns:repeat(${cols},${cellW}px);gap:18px}
        figure{margin:0;background:#fff;border-radius:8px;padding:8px;box-shadow:0 1px 3px rgba(0,0,0,.15)}img{display:block;width:100%;border:1px solid #d5dae1}
        figcaption{padding:6px 2px 0;font-weight:600}</style><h1>${title}</h1><p>${c.note || ""}</p><div class="g">${items.map((it) =>
        `<figure><img src="data:image/png;base64,${fs.readFileSync(path.join(outDir, it.file)).toString("base64")}"><figcaption>${it.label}</figcaption></figure>`).join("")}</div>`;
      const p2 = await ctx.newPage();
      await p2.setViewportSize({ width: 48 + cols * cellW + (cols - 1) * 18, height: 400 });
      await p2.setContent(html);
      await p2.waitForTimeout(150);
      await p2.screenshot({ path: path.join(outDir, name), fullPage: true });
      await p2.close();
      report.compare = report.compare || [];
      report.compare.push(name);
    };
    for (const [dev, items] of Object.entries(sheets)) {
      const cols = dev === "desktop" ? 2 : 4, cellW = dev === "desktop" ? 760 : 300;
      await sheet(items, cols, cellW, `side-by-side-${c.page}-${dev}.png`, `${c.title || "Themes"} · ${c.page} · ${dev}`);
    }
    if (sheets.desktop) await sheet(sheets.desktop, 4, 360, `overview-${c.page}.png`, `${c.title || "Themes"} · overview`);
  }
  await ctx.close();
} catch (e) {
  report.errors.push("run: " + String(e.stack || e));
} finally {
  await browser.close();
}
fs.writeFileSync(path.join(outDir, "audit.json"), JSON.stringify(report, null, 1));
console.log(JSON.stringify({ done: true, errors: report.errors.length }));
