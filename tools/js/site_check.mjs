// Real-browser functional + accessibility check for a MapleStruct site (playwright-core + installed Edge + axe-core).
// Usage: node tools/js/site_check.mjs <job.json>
//   job = {edge, site: "<abs path to site dir>", variants: [{name, query}], routes: [...], viewports: [[w,h],...],
//          outDir, shots: true|false, interactions: true|false}
// Differences from the page-internal self-test (evals/demo_check.py): real mouse clicks and key presses
// (trusted input events), keyboard-only navigation, focus-visible measurement, prefers-reduced-motion emulation,
// per-route axe-core scans (WCAG 2.0/2.1/2.2 A+AA + best-practice), horizontal-overflow check at every viewport.
// Only file:// pages are loaded; every network request is aborted.
import { chromium } from "playwright-core";
import fs from "node:fs";
import path from "node:path";
import { pathToFileURL, fileURLToPath } from "node:url";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const AXE = fs.readFileSync(path.join(HERE, "node_modules", "axe-core", "axe.min.js"), "utf8");
const job = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
const base = pathToFileURL(path.join(job.site, "index.html")).href;
const TAGS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa", "best-practice"];

async function axeRun(page) {
  return page.evaluate(async ({ src, tags }) => {
    if (!window.axe) (0, eval)(src);
    const r = await window.axe.run(document, { runOnly: tags, resultTypes: ["violations", "incomplete"] });
    return { version: r.testEngine.version,
             violations: r.violations.map((v) => ({ id: v.id, impact: v.impact, nodes: v.nodes.length, help: v.help, targets: v.nodes.slice(0, 3).map((n) => n.target.join(" ")) })),
             incomplete: r.incomplete.map((v) => ({ id: v.id, nodes: v.nodes.length })) };
  }, { src: AXE, tags: TAGS });
}

async function open(ctx, variant, route) {
  const page = await ctx.newPage();
  await page.goto(`${base}${variant.query ? "?" + variant.query : ""}#/${route}`);
  await page.waitForSelector("#view *", { timeout: 10000 });
  await page.waitForTimeout(150);
  return page;
}

async function interactions(ctx, variant, w) {
  const R = [];
  const ok = (id, pass, detail = "") => R.push({ id, pass: !!pass, detail: String(detail).slice(0, 160) });
  // 1. keyboard: Tab reaches an interactive element and its focus indicator is visible
  let page = await open(ctx, variant, "dashboard");
  await page.keyboard.press("Tab");
  const f = await page.evaluate(() => {
    const a = document.activeElement; if (!a || a === document.body) return null;
    const s = getComputedStyle(a);
    const ring = (s.outlineStyle !== "none" && parseFloat(s.outlineWidth) >= 1) || (s.boxShadow && s.boxShadow !== "none");
    return { tag: a.tagName.toLowerCase(), text: (a.textContent || a.getAttribute("aria-label") || "").trim().slice(0, 30), ring, outline: s.outlineStyle + " " + s.outlineWidth, shadow: s.boxShadow.slice(0, 40) };
  });
  ok("kbd-first-tab-focuses-control", f && /^(a|button|input|select|textarea)$/.test(f.tag), f && f.tag + " " + f.text);
  ok("kbd-focus-visible", f && f.ring, f && (f.outline + " / " + f.shadow));
  // walk up to 25 tabs (bounded by the number of tabbable elements, so wrapping out of the page is not counted):
  // focus never lost to <body>, every focused element has a box
  const tabbable = await page.evaluate(() => [...document.querySelectorAll("a[href],button,input,select,textarea,[tabindex]")]
    .filter((e) => !e.disabled && e.tabIndex >= 0 && e.getClientRects().length && getComputedStyle(e).visibility !== "hidden").length);
  const steps = Math.min(25, tabbable - 1);
  let lost = 0, invisible = 0;
  for (let i = 0; i < steps; i++) {
    await page.keyboard.press("Tab");
    const st = await page.evaluate(() => { const a = document.activeElement; if (!a || a === document.body) return "body"; const r = a.getBoundingClientRect(); return r.width > 0 && r.height > 0 ? "ok" : "hidden"; });
    if (st === "body") lost++; if (st === "hidden") invisible++;
  }
  ok("kbd-tab-order", lost === 0 && invisible === 0, `${steps} steps of ${tabbable} tabbable; lost ${lost}, invisible ${invisible}`);
  await page.close();
  // 2. table: real clicks on the sort control, keyboard activation, filter typing, row selection.
  // Phase 08: works for every table structure (standard/grid/split tables, status-grouped tables, row cards):
  // the sort control is any [data-sort=total]; order is checked inside each group (grouped tables sort within a status).
  page = await open(ctx, variant, "orders");
  const totals = () => page.$$eval("#orders-table .row-group", (gs) => gs.map((g) =>
    Array.prototype.map.call(g.querySelectorAll("[data-id] .total"), (e) => +e.textContent.replace(/[^\d.]/g, ""))));
  const sorted = (groups, dir) => groups.every((vs) => vs.every((v, i) => !i || (dir > 0 ? vs[i - 1] <= v : vs[i - 1] >= v)));
  await page.click("[data-sort=total]");
  const asc = await totals();
  ok("click-sort-ascending", asc.flat().length > 1 && sorted(asc, 1), asc.flat().slice(0, 3).join(","));
  await page.focus("[data-sort=total]");
  await page.keyboard.press("Enter");
  const desc = await totals();
  const sortState = await page.evaluate(() => { const th = document.querySelector("th:has(button[data-sort=total])"); return th ? th.getAttribute("aria-sort") : "n/a (no header cells)"; });
  ok("enter-key-toggles-sort", sorted(desc, -1) && (sortState === "descending" || sortState.startsWith("n/a")), sortState);
  await page.fill("#q", "zzz-no-match");
  ok("typing-filters-to-empty-state", await page.$(".empty"), "");
  await page.fill("#q", "");
  await page.click("#orders-table [data-id] input[type=checkbox]");
  ok("click-row-checkbox-shows-batch-bar", await page.isVisible(".batchbar"), "");
  await page.keyboard.press("Space"); // checkbox keeps focus → Space toggles it back
  ok("space-unselects-row", !(await page.$(".batchbar")), "");
  await page.close();
  // 3. form: submit empty with the keyboard → focus moves to the error summary; its link moves focus to the field
  page = await open(ctx, variant, "request");
  await page.focus("#continue");
  await page.keyboard.press("Enter");
  await page.waitForTimeout(100);
  const active = await page.evaluate(() => document.activeElement && document.activeElement.id);
  ok("errors-focus-summary", active === "error-summary", active);
  const link = await page.$("#error-summary a");
  if (link) {
    const target = (await link.getAttribute("href") || "").replace("#", "");
    await link.click();
    await page.waitForTimeout(100);
    const now = await page.evaluate(() => document.activeElement && document.activeElement.id);
    ok("summary-link-focuses-field", now === target, `${target} → ${now}`);
  } else ok("summary-link-focuses-field", false, "no link");
  await page.close();
  // 4. reduced motion is honoured (context emulates prefers-reduced-motion: reduce)
  page = await open(ctx, variant, "dashboard");
  const dur = await page.evaluate(() => { const b = document.querySelector(".btn,button"); return b ? getComputedStyle(b).transitionDuration : "n/a"; });
  ok("reduced-motion-no-transition", dur.split(",").every((d) => parseFloat(d) <= 0.01), dur);
  await page.close();
  return R;
}

const browser = await chromium.launch({ executablePath: job.edge, headless: true });
const out = { tool: "site_check", browser: browser.version(), axeTags: TAGS, variants: [] };
for (const variant of job.variants) {
  const V = { name: variant.name, query: variant.query, scans: [], interactions: [] };
  for (const [w, h] of job.viewports) {
    const ctx = await browser.newContext({ viewport: { width: w, height: h }, reducedMotion: "reduce", bypassCSP: true });
    await ctx.route(/^(https?|wss?):/, (r) => r.abort());
    for (const route of job.routes) {
      const page = await open(ctx, variant, route);
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
      const axe = await axeRun(page);
      let shot = null;
      if (job.shots) {
        const dir = path.join(job.outDir, variant.name); fs.mkdirSync(dir, { recursive: true });
        shot = path.join(dir, `${route}-${w}.png`); await page.screenshot({ path: shot, fullPage: false });
      }
      V.scans.push({ route, viewport: [w, h], overflow, axe, screenshot: shot && path.relative(job.outDir, shot).replace(/\\/g, "/") });
      await page.close();
    }
    if (job.interactions) {
      ctx.setDefaultTimeout(4000); // a click that cannot land in 4 s (e.g. covered by another element) is a failure, not a hang
      let results;
      try { results = await interactions(ctx, variant, w); }
      catch (e) { results = [{ id: "interaction-run", pass: false, detail: String(e.stack || e).replaceAll(HERE, "tools/js").slice(0, 2400) }]; }
      V.interactions.push({ viewport: [w, h], results });
    }
    await ctx.close();
  }
  out.variants.push(V);
}
await browser.close();
fs.mkdirSync(job.outDir, { recursive: true });
fs.writeFileSync(path.join(job.outDir, "site_check.json"), JSON.stringify(out, null, 1));
const summary = out.variants.map((v) => ({ name: v.name,
  axeViolations: v.scans.reduce((n, s) => n + s.axe.violations.length, 0),
  seriousOrCritical: v.scans.reduce((n, s) => n + s.axe.violations.filter((x) => x.impact === "serious" || x.impact === "critical").length, 0),
  overflowPages: v.scans.filter((s) => s.overflow > 0).length,
  interactionFailures: v.interactions.flatMap((i) => i.results.filter((r) => !r.pass).map((r) => `${i.viewport[0]}:${r.id}`)) }));
console.log(JSON.stringify({ summary }));
