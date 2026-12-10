// MapleStruct Phase 08.2a: real-browser test of the site builder (Edge, headless, real mouse + keyboard events).
// Usage: node tools/js/site_builder_e2e.mjs <edge.exe> <login-url> <out-dir> <picture.png>
// Runs only against a sandbox copy of a design session (it proposes and approves a test version there).
// Only the local workspace server is reachable; every other request is aborted.
import { chromium } from "playwright-core";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const [edge, url, outDir, picture, modelUrl, modelKey, keyMode] = process.argv.slice(2);
const origin = new URL(url).origin;
fs.mkdirSync(outDir, { recursive: true });
const steps = [], errors = [], metrics = {};
const ok = (name, pass, detail = "") => { steps.push({ name, status: pass ? "Passed" : "Failed", detail }); console.error((pass ? "PASS " : "FAIL ") + name + " " + JSON.stringify(detail)); };
const browser = await chromium.launch({ executablePath: edge, headless: true });
const ctx = await browser.newContext({ viewport: { width: 1600, height: 1000 }, colorScheme: "light", serviceWorkers: "block" });
await ctx.route((u) => !u.href.startsWith(origin), (r) => r.abort());
const page = await ctx.newPage();
page.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); });
page.on("pageerror", (e) => errors.push(String(e)));
const shot = (n) => page.screenshot({ path: path.join(outDir, n) });
const W = (fn, arg) => page.evaluate(fn, arg);
const settle = (ms = 350) => page.waitForTimeout(ms);
const doc = () => W(() => JSON.parse(JSON.stringify(MAPLESTRUCT_BUILDER.doc())));
const AXE = fs.readFileSync(path.join(path.dirname(fileURLToPath(import.meta.url)), "node_modules", "axe-core", "axe.min.js"), "utf8");
const axeRuns = {};
// WCAG 2.2 A/AA scan of the builder's own interface (the site inside the canvas is checked by evals/a11y_check.py).
// page.evaluate(source) runs through DevTools, so the page's CSP (no eval) stays in force for the page itself.
async function axeScan(label) {
  if (!(await W(() => !!window.axe))) await page.evaluate(AXE);
  axeRuns[label] = await W(() => axe.run({ exclude: [["#frame"]] }, { iframes: false, runOnly: ["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"], resultTypes: ["violations"] })
    .then((r) => r.violations.map((v) => ({ id: v.id, impact: v.impact, nodes: v.nodes.slice(0, 5).map((x) => x.target.join(" ")) }))));
}

// page-side helpers: canvas element → page coordinates (scrolling the stage so the element is visible)
async function helpers() {
  await W(() => {
    window.T = {
      fd: () => document.querySelector("#frame").contentDocument,
      pt(e) {
        const fr = document.querySelector("#frame"), z = MAPLESTRUCT_BUILDER.S.z, st = document.querySelector("#stage");
        let r = e.getBoundingClientRect(), f = fr.getBoundingClientRect();
        const sr = st.getBoundingClientRect(), top = f.top + r.top * z, bot = f.top + r.bottom * z;
        if (top < sr.top + 40 || bot > sr.bottom - 10) { st.scrollTop += top - sr.top - 140; f = fr.getBoundingClientRect(); r = e.getBoundingClientRect(); }
        return { x: f.left + (r.left + r.width / 2) * z, y: f.top + (r.top + r.height / 2) * z, l: f.left + r.left * z, t: f.top + r.top * z, r: f.left + r.right * z, b: f.top + r.bottom * z, z };
      },
      q(sel, text, root) { const all = [...(root || T.fd()).querySelectorAll(sel)]; return text == null ? all[0] : all.find((e) => e.textContent.trim() === text); },
      at(sel, text, root) { const e = T.q(sel, text, root); return e ? T.pt(e) : null; },
      blk: (id) => T.fd().querySelector('.ade-blk[data-block-id="' + id + '"]'),
      bpt: (id, sel) => { const b = T.blk(id); const e = sel ? b && b.querySelector(sel) : b; return e ? T.pt(e) : null; },
      find(pred, pageId) {
        for (const p of MAPLESTRUCT_BUILDER.doc().pages) { if (pageId && p.id !== pageId) continue; for (const s of p.sections) for (const b of s.blocks) if (pred(b, s, p)) return { b, s, p }; }
        return null;
      },
      place: (id, dev) => { const S = MAPLESTRUCT_BUILDER.S, f = T.find((b) => b.id === id); return f ? (f.b.place[dev || S.dev] || f.b.place.desktop) : null; },
      eff(id) { // effective placement on the current device, as the renderer resolves it
        const S = MAPLESTRUCT_BUILDER.S, f = T.find((b) => b.id === id);
        const it = f && window.MAPLESTRUCT_SITE_RENDER.layout.placements(f.s, S.dev).find((x) => x.id === id);
        return it ? it.p : null;
      },
      grid(id) { // the grid geometry of the section holding block id, in page coordinates
        const b = T.blk(id), g = b.closest(".ade-grid"), cs = T.fd().defaultView.getComputedStyle(g), z = MAPLESTRUCT_BUILDER.S.z;
        const fr = document.querySelector("#frame").getBoundingClientRect(), r = g.getBoundingClientRect();
        const col = parseFloat(cs.gridTemplateColumns.split(" ")[0]), gap = parseFloat(cs.columnGap) || 0;
        return { left: fr.left + r.left * z, top: fr.top + r.top * z, pitch: (col + gap) * z, gap: gap * z, w: r.width * z };
      },
      ovl: (h) => { const e = T.fd().querySelector('#ade-ovl [data-h="' + h + '"]'); return e ? T.pt(e) : null; },
      status: () => document.querySelector("#status").textContent,
    };
  });
}
async function ready() { await page.waitForFunction(() => window.MAPLESTRUCT_BUILDER && MAPLESTRUCT_BUILDER.S.ready && document.querySelector("#frame").contentDocument.querySelector("#view .ade-sec"), null, { timeout: 20000 }); await helpers(); await settle(400); }
async function dbl(p) { await page.mouse.dblclick(p.x, p.y); await settle(250); }
async function typeText(s) { await page.keyboard.press("Control+A"); await page.keyboard.type(s); await page.keyboard.press("Enter"); await settle(350); }
async function drag(a, b, opt = {}) {
  await page.mouse.move(a.x, a.y);
  if (opt.alt) await page.keyboard.down("Alt");
  await page.mouse.down(); await page.mouse.move(b.x, b.y, { steps: opt.steps || 12 });
  if (opt.shotName) await shot(opt.shotName);
  await page.mouse.up();
  if (opt.alt) await page.keyboard.up("Alt");
  await settle(400);
}
async function click(p, mods) { if (mods) await page.keyboard.down(mods); await page.mouse.click(p.x, p.y); if (mods) await page.keyboard.up(mods); await settle(250); }
async function device(d) { await page.click("#dev-" + d); await settle(700); await helpers(); }
async function tab(n) { await page.click("#tab-" + n); await settle(200); }
async function serverDraft() { return W(() => fetch("/api/state").then((r) => r.json()).then((s) => s.site.draft)); }

try {
  // ---------------------------------------------------------------- open
  const t0 = Date.now();
  await page.goto(url);
  await ready();
  metrics.openMs = Date.now() - t0;
  await shot("01-builder.png");
  const d0 = await doc();
  ok("O1 builder opens with the demo pages converted to an editable site", d0.pages.length === 5 && (await W(() => MAPLESTRUCT_BUILDER.S.origin)) === "demo", { pages: d0.pages.map((p) => p.id), ms: metrics.openMs });
  ok("O2 opens in under 3 seconds (login → editable canvas)", metrics.openMs < 3000, { ms: metrics.openMs });
  ok("O3 interface is Chinese by default", (await page.textContent("#tab-pages")).includes("页面") && (await page.textContent("#propose")).includes("提交"));
  await axeScan("pages-panel");

  // ---------------------------------------------------------------- Scenario A: edit KPI text, synced across devices
  let c = await W(() => T.at('.ade-blk[data-type="kpi"] [data-edit="label"]', "待批准实验"));
  ok("A0 KPI label “待批准实验” is on the canvas", !!c);
  await dbl(c);
  ok("A1 double-click opens the label for in-place editing", await W(() => !!MAPLESTRUCT_BUILDER.S.editing && MAPLESTRUCT_BUILDER.S.editing.path === "label"));
  await typeText("待审批申请");
  let kpi = await W(() => { const f = T.find((b) => b.type === "kpi" && b.props.label === "待审批申请"); return f && f.b.id; });
  ok("A2 label saved in the site document", !!kpi, { kpi });
  await dbl(await W((id) => T.bpt(id, '[data-edit="value"]'), kpi));
  await typeText("12");
  ok("A3 value changed to 12", (await W((id) => T.find((b) => b.id === id).b.props.value, kpi)) === "12");
  ok("A4 canvas shows the new text", (await W((id) => T.blk(id).textContent, kpi)).includes("待审批申请"));
  await axeScan("element-properties");
  await device("mobile");
  await shot("A-mobile.png");
  const mobTxt = await W((id) => T.blk(id).textContent, kpi);
  await device("tablet");
  const tabTxt = await W((id) => T.blk(id).textContent, kpi);
  ok("A5 the same text on tablet and mobile (one document, one renderer)", mobTxt.includes("待审批申请") && mobTxt.includes("12") && tabTxt.includes("待审批申请") && tabTxt.includes("12"));
  await device("desktop");
  await settle(1200);
  const dr = await serverDraft();
  const drKpi = dr && dr.site.pages.flatMap((p) => p.sections.flatMap((s) => s.blocks)).find((b) => b.id === kpi);
  ok("A6 autosaved as a draft on the server (not a version)", !!drKpi && drKpi.props.label === "待审批申请" && (await W(() => T.status())).includes("已自动保存"), { status: await W(() => T.status()) });

  // ---------------------------------------------------------------- the top bar stays compact (D-113)
  await page.setViewportSize({ width: 1280, height: 800 }); await settle(500);
  const topbar = await W(() => { const top = document.querySelector("#top"), kids = [...top.children].filter((k) => k.offsetParent);
    const mids = kids.map((k) => { const r = k.getBoundingClientRect(); return (r.top + r.bottom) / 2; });
    return { height: Math.round(top.getBoundingClientRect().height), spread: Math.round(Math.max(...mids) - Math.min(...mids)), ai: !!document.querySelector("#ai-open"),
      zoom: !!document.querySelector("#zoombar #zoom"), stageW: Math.round(document.querySelector("#stage").getBoundingClientRect().width),
      zoomInCanvas: (() => { const z = document.querySelector("#zoombar").getBoundingClientRect(), st = document.querySelector("#stage").getBoundingClientRect();
        return z.left >= st.left && z.right <= st.right + 1 && z.bottom <= st.bottom + 1; })(),
      controls: kids.length, aiTab: !!document.querySelector("#rtab-ai") }; });
  await shot("O4-topbar-1280.png");
  await page.setViewportSize({ width: 1600, height: 1000 }); await settle(500);
  ok("O4 top bar: one row at 1280 px, no duplicate AI button (the AI is the right-hand tab), zoom sits on the canvas",
     topbar.spread <= 8 && topbar.height <= 52 && !topbar.ai && topbar.aiTab && topbar.zoom && topbar.zoomInCanvas && topbar.stageW > 600, topbar);

  // ---------------------------------------------------------------- Scenario B: new page from the form template
  await page.click("#add-page"); await settle(300);
  await page.click('.tpl[data-tpl="form"]');
  await page.fill(".dialog .field input.input", "仪器申请");
  await axeScan("new-page-dialog");
  await page.click('[data-act="create-page"]'); await settle(700); await helpers();
  let pid = await W(() => MAPLESTRUCT_BUILDER.S.page);
  let pg = (await doc()).pages.find((p) => p.id === pid);
  ok("B1 new page “仪器申请” from the form template, opened in the canvas", pg && pg.nav === "仪器申请" && pg.title === "仪器申请");
  ok("B2 it appears in the site's navigation", await W(() => !!T.q(".nav a[data-page-id] .nav-label", "仪器申请")));
  const form = await W((pid) => T.find((b) => b.type === "form", pid).b.id, pid);
  const editField = async (i, text) => { await dbl(await W(([id, i]) => T.bpt(id, '[data-edit="fields.' + i + '.label"]'), [form, i])); await typeText(text); };
  await editField(0, "仪器");
  await page.selectOption('[data-key="prop.fields.0.type"]', "select"); await settle(300);
  await editField(2, "用途");
  await page.click('[data-key="prop.fields.add"]'); await settle(400); await helpers();
  await editField(3, "时段");
  await page.selectOption('[data-key="prop.fields.3.type"]', "timerange"); await settle(300);
  await page.click('[data-key="prop.fields.add"]'); await settle(400);
  await page.fill('[data-key="prop.fields.4.label"]', "申请人"); await page.press('[data-key="prop.fields.4.label"]', "Enter"); await settle(400);
  const labels = async () => (await W((id) => T.find((b) => b.id === id).b.props.fields.map((f) => f.label), form));
  ok("B3 fields renamed and added (double-click on the canvas, or the panel)", JSON.stringify(await labels()) === JSON.stringify(["仪器", "日期", "用途", "时段", "申请人"]), await labels());
  await page.locator('[data-key="prop.fields.3.grip"]').dragTo(page.locator('#props .plist[data-key="prop.fields"] > .prow[data-i="2"]'));
  await settle(400);
  ok("B4 drag a field's handle to reorder (时段 before 用途)", JSON.stringify(await labels()) === JSON.stringify(["仪器", "日期", "时段", "用途", "申请人"]), await labels());
  await page.focus('[data-key="prop.fields.4.grip"]'); await page.keyboard.press("Alt+ArrowUp"); await settle(300);
  const kb1 = await labels();
  await page.keyboard.press("Alt+ArrowDown"); await settle(300);
  ok("B5 keyboard reorder (Alt+↑ / Alt+↓ on the handle)", kb1[3] === "申请人" && (await labels())[4] === "申请人", { afterUp: kb1 });
  await page.selectOption('[data-key="prop.fields.2.w"]', "6"); await settle(300);
  const ft = await W((id) => T.find((b) => b.id === id).b.props.fields, form);
  ok("B6 field width and types", ft[2].w === 6 && ft[0].type === "select" && ft[2].type === "timerange", ft.map((f) => [f.label, f.type, f.w]));
  ok("B6b panel keys (Alt+↑/↓ on a handle) never move the element on the canvas", JSON.stringify(await W((id) => T.place(id, "desktop"), form)) === JSON.stringify({ x: 0, y: 0, w: 16, h: 60 }), await W((id) => T.place(id, "desktop"), form));
  await tab("insert");
  await page.click('[data-insert-sec="table"]'); await settle(600); await helpers();
  const tbl = await W((pid) => { const f = T.find((b) => b.type === "table", pid); return f && f.b.id; }, pid);
  await dbl(await W((id) => T.bpt(id, '[data-edit="title"]'), tbl));
  await typeText("我的申请");
  ok("B7 “我的申请” table section added below the form", (await W((id) => T.find((b) => b.id === id).b.props.title, tbl)) === "我的申请"
     && (await W(([pid, f, t]) => { const p = MAPLESTRUCT_BUILDER.doc().pages.find((x) => x.id === pid); const si = (id) => p.sections.findIndex((s) => s.blocks.some((b) => b.id === id)); return si(t) > si(f); }, [pid, form, tbl])));
  await shot("B-desktop.png");
  await axeScan("insert-panel-table-properties");
  await device("mobile"); await shot("B-mobile.png"); await device("desktop");

  // ---------------------------------------------------------------- Scenario C: notice above the KPIs, half width, image beside
  await tab("pages");
  await page.click('[data-page-row="dashboard"] .name'); await settle(600); await helpers();
  const kpiSec = await W(() => T.find((b) => b.type === "kpi", "dashboard").s.id);
  await tab("layers");
  await page.click('[data-focus="s.' + kpiSec + '"]'); await settle(300);
  await tab("insert");
  await page.click('[data-insert-sec="notice"]'); await settle(600);
  await page.click('#props [data-act="sec-up"]'); await settle(600); await helpers();
  const order = await W(() => MAPLESTRUCT_BUILDER.doc().pages.find((p) => p.id === "dashboard").sections.map((s) => s.blocks.map((b) => b.type).join("+")));
  const iN = order.findIndex((x) => x === "notice"), iK = order.findIndex((x) => x.startsWith("kpi"));
  ok("C1 notice section inserted and moved above the key figures", iN >= 0 && iN < iK, order);
  await tab("layers"); await axeScan("layers-section-properties"); await tab("insert");
  const notice = await W(() => T.find((b) => b.type === "notice", "dashboard").b.id);
  await click(await W((id) => T.bpt(id), notice));
  const g = await W((id) => T.grid(id), notice);
  const eh = await W(() => T.ovl("e"));
  await drag(eh, { x: g.left + 12 * g.pitch - g.gap, y: eh.y }, { shotName: "C-resize.png" });
  ok("C2 east handle resizes the notice to half width (12 of 24 columns)", (await W((id) => T.place(id, "desktop").w, notice)) === 12, await W((id) => T.place(id, "desktop"), notice));
  await page.click('[data-insert="image"]'); await settle(600); await helpers();
  const img = await W(() => T.find((b) => b.type === "image", "dashboard").b.id);
  const ip = await W((id) => T.place(id, "desktop"), img), np = await W((id) => T.place(id, "desktop"), notice);
  ok("C3 image inserted beside the notice (same row, right half)", ip.x === 12 && ip.y === np.y, { image: ip, notice: np });
  await page.setInputFiles('[data-key="prop.src.file"]', picture); await settle(1200); await helpers();
  const src = await W((id) => T.find((b) => b.id === id).b.props.src, img);
  const loaded = await W((id) => { const i = T.blk(id).querySelector("img"); return i ? i.complete && i.naturalWidth > 0 : false; }, img);
  ok("C4 picture uploaded (PNG checked by its bytes, stored under a hash) and shown", /^asset:[0-9a-f]{24}\.png$/.test(src || "") && loaded, { src });
  await shot("C-desktop.png");
  await device("mobile");
  const mob = await W(([a, b]) => { const r1 = T.blk(a).getBoundingClientRect(), r2 = T.blk(b).getBoundingClientRect(), d = T.fd().documentElement;
    return { a: [r1.left, r1.top, r1.width, r1.height], b: [r2.left, r2.top, r2.width, r2.height], stacked: r2.top >= r1.bottom - 1, sameWidth: Math.abs(r1.width - r2.width) < 2, overflow: d.scrollWidth - d.clientWidth }; }, [notice, img]);
  await shot("C-mobile.png");
  ok("C5 on mobile they stack (no overlap, full width, no horizontal scroll)", mob.stacked && mob.sameWidth && mob.overflow <= 0, mob);

  // ---------------------------------------------------------------- responsive check of every page on each device
  const pagesNow = (await doc()).pages.map((p) => p.id);
  const issues = [];
  for (const dv of ["mobile", "tablet", "desktop"]) {
    if (dv !== "mobile") await device(dv);
    for (const id of pagesNow) {
      await W((id) => MAPLESTRUCT_BUILDER.A.gotoPage(id), id); await settle(500);
      const r = await W(() => {
        const d = T.fd(), out = { overflow: d.documentElement.scrollWidth - d.documentElement.clientWidth, overlaps: [], order: [] };
        d.querySelectorAll("#view .ade-sec").forEach((s) => {
          const bs = [...s.querySelectorAll(":scope > .ade-grid > .ade-blk")].map((b) => ({ id: b.dataset.blockId, r: b.getBoundingClientRect() }));
          for (let i = 0; i < bs.length; i++) for (let j = i + 1; j < bs.length; j++) {
            const a = bs[i].r, b = bs[j].r;
            if (a.left < b.right - 1 && b.left < a.right - 1 && a.top < b.bottom - 1 && b.top < a.bottom - 1) out.overlaps.push([bs[i].id, bs[j].id]);
          }
          for (let i = 1; i < bs.length; i++) if (bs[i].r.bottom <= bs[i - 1].r.top + 1) out.order.push([bs[i - 1].id, bs[i].id]); // read later but sits wholly above
        });
        return out;
      });
      if (r.overflow > 0 || r.overlaps.length || r.order.length) issues.push({ dv, id, ...r });
      if (dv === "mobile") await shot("R-mobile-" + (/^p-[0-9a-f]+$/.test(id) ? "new-page" : id) + ".png"); // generated page ids differ per run
    }
  }
  ok("R1 every page on desktop / tablet / mobile: no horizontal scroll, no overlapping elements, reading order = visual order", issues.length === 0, issues);

  // ---------------------------------------------------------------- Scenario E: multi-select, align, distribute, group, copy, undo/redo, lock
  await W(() => MAPLESTRUCT_BUILDER.A.gotoPage("dashboard")); await settle(500); await helpers();
  const ks = await W(() => { const s = T.find((b) => b.type === "kpi", "dashboard").s; return s.blocks.filter((b) => b.type === "kpi").map((b) => b.id); });
  await click(await W((id) => T.bpt(id), ks[0]));
  const ge = await W((id) => T.ovl("e"), ks[0]);
  const gk = await W((id) => T.grid(id), ks[0]);
  await drag(ge, { x: gk.left + 4 * gk.pitch - gk.gap, y: ge.y });
  ok("E0 resize the first key figure to 4 columns", (await W((id) => T.place(id).w, ks[0])) === 4);
  await click(await W((id) => T.bpt(id), ks[2]));
  await page.keyboard.press("ArrowDown"); await page.keyboard.press("ArrowDown"); await page.keyboard.press("ArrowDown"); await settle(300);
  ok("E1 arrow keys nudge the selected element by one row", (await W((id) => T.place(id).y, ks[2])) === 3);
  await click(await W((id) => T.bpt(id), ks[0]));
  await click(await W((id) => T.bpt(id), ks[1]), "Shift");
  await click(await W((id) => T.bpt(id), ks[2]), "Shift");
  ok("E2 shift-click multi-selects three elements", (await W(() => MAPLESTRUCT_BUILDER.S.sel.length)) === 3);
  await shot("E-multi.png");
  await page.click('#props [data-act="align-top"]'); await settle(400);
  const ys = await W((ids) => ids.map((id) => T.place(id).y), ks.slice(0, 3));
  ok("E3 align top", ys.every((y) => y === ys[0]), ys);
  await page.click('#props [data-act="dist-h"]'); await settle(400);
  const xs = await W((ids) => ids.map((id) => T.place(id)), ks.slice(0, 3));
  const gaps = [xs[1].x - (xs[0].x + xs[0].w), xs[2].x - (xs[1].x + xs[1].w)];
  ok("E4 distribute horizontally (equal gaps)", gaps[0] === gaps[1] && gaps[0] >= 0, { xs, gaps });
  await click(await W((id) => T.bpt(id), ks[1]));
  await click(await W((id) => T.bpt(id), ks[0]), "Shift");
  await click(await W((id) => T.bpt(id), ks[2]), "Shift");
  await page.keyboard.press("Control+G"); await settle(300);
  const grp = await W((ids) => ids.map((id) => T.find((b) => b.id === id).b.group), ks.slice(0, 3));
  await page.keyboard.press("Escape"); await settle(150);
  await click(await W((id) => T.bpt(id), ks[1]));
  ok("E5 group (Ctrl+G); clicking one member selects the group", grp[0] && grp.every((x) => x === grp[0]) && (await W(() => MAPLESTRUCT_BUILDER.S.sel.length)) === 3, grp);
  await page.keyboard.press("Control+C"); await settle(200);
  await click(await W(() => T.at('.nav a[data-page-id="orders"]')));
  await helpers();
  ok("E6 clicking the navigation on the canvas switches the page", (await W(() => MAPLESTRUCT_BUILDER.S.page)) === "orders");
  const otable = await W(() => T.find((b) => b.type === "table", "orders").b.id);
  await click(await W((id) => T.bpt(id, ".card-head") || T.bpt(id), otable));
  await page.keyboard.press("Control+V"); await settle(600); await helpers();
  const tblAfter = await W((id) => T.place(id, "desktop"), otable);
  const pasted = await W(() => MAPLESTRUCT_BUILDER.doc().pages.find((p) => p.id === "orders").sections.flatMap((s) => s.blocks).filter((b) => b.type === "kpi"));
  ok("E7 paste onto another page: 3 copies, new ids, still grouped together", pasted.length === 3 && !pasted.some((b) => ks.includes(b.id)) && pasted.every((b) => b.group && b.group === pasted[0].group && b.group !== grp[0]),
     pasted.map((b) => [b.id, b.props.label, b.group]));
  ok("E7b pasting does not move what is already there (the table keeps its place; copies go below it)", tblAfter.y === 0 && pasted.every((x) => x.place.desktop.y >= tblAfter.y + tblAfter.h), { table: tblAfter, copies: pasted.map((x) => x.place.desktop) });
  await shot("E-pasted.png");
  const before = JSON.stringify(await doc()), hist = await W(() => MAPLESTRUCT_BUILDER.H.undo.length);
  await click({ x: 900, y: 120 }); // focus the canvas background area of the stage
  for (let i = 0; i < 20; i++) { await page.keyboard.press("Control+Z"); await page.waitForTimeout(60); }
  await settle(400);
  const mid = JSON.stringify(await doc()), histMid = await W(() => MAPLESTRUCT_BUILDER.H.undo.length);
  for (let i = 0; i < 20; i++) { await page.keyboard.press("Control+Shift+Z"); await page.waitForTimeout(60); }
  await settle(400);
  const after = JSON.stringify(await doc());
  ok("E8 undo 20 steps, then redo 20 steps restores everything", hist >= 20 && histMid === hist - 20 && mid !== before && after === before, { history: hist, afterUndo: histMid });
  await W(() => MAPLESTRUCT_BUILDER.A.gotoPage("orders")); await settle(400); await helpers();
  const lk = pasted[0].id;
  await click(await W((id) => T.bpt(id), lk));
  ok("E9a the first click picks the whole group", (await W(() => MAPLESTRUCT_BUILDER.S.sel.length)) === 3);
  await page.waitForTimeout(700); // not a double-click
  await click(await W((id) => T.bpt(id), lk));
  ok("E9b a second click picks just that member", JSON.stringify(await W(() => MAPLESTRUCT_BUILDER.S.sel)) === JSON.stringify([lk]));
  await page.check('#props [data-key="locked"]'); await settle(300);
  const lp0 = await W((id) => T.place(id, "desktop"), lk), lc = await W((id) => T.bpt(id), lk);
  await drag(lc, { x: lc.x + 150, y: lc.y + 120 });
  const lp1 = await W((id) => T.place(id, "desktop"), lk);
  ok("E9 a locked element does not move when dragged", (await W((id) => T.find((b) => b.id === id).b.locked, lk)) === true && JSON.stringify(lp0) === JSON.stringify(lp1), { lp0, lp1 });

  // ---------------------------------------------------------------- drag on the grid, Alt+drag copy, guides, decorations
  await W(() => MAPLESTRUCT_BUILDER.A.gotoPage("dashboard")); await settle(400); await helpers();
  const up = await W(() => T.find((b) => b.type === "list" && b.props.items && b.props.items.some((i) => i.date), "dashboard").b.id);
  const upc = await W((id) => T.bpt(id, ".card-head") || T.bpt(id), up);
  const upP0 = await W((id) => T.eff(id), up);
  await click(upc);
  await drag(upc, { x: upc.x - 260, y: upc.y }, { shotName: "G-drag-guides.png" });
  const upP1 = await W((id) => T.eff(id), up);
  ok("G1 dragging snaps to the 24-column grid (whole columns, same row)", upP1.x < upP0.x && Number.isInteger(upP1.x) && upP1.y >= upP0.y, { before: upP0, after: upP1 });
  const nBefore = await W(() => MAPLESTRUCT_BUILDER.doc().pages.find((p) => p.id === "dashboard").sections.flatMap((s) => s.blocks).length);
  const upc2 = await W((id) => T.bpt(id, ".card-head") || T.bpt(id), up);
  await drag(upc2, { x: upc2.x, y: upc2.y + 300 }, { alt: true });
  const nAfter = await W(() => MAPLESTRUCT_BUILDER.doc().pages.find((p) => p.id === "dashboard").sections.flatMap((s) => s.blocks).length);
  ok("G2 Alt+drag leaves the original and drops a copy", nAfter === nBefore + 1, { nBefore, nAfter });
  await tab("insert");
  const shapeTile = await page.locator('[data-insert-deco="ellipse"]').boundingBox();
  const target = await W((id) => T.bpt(id), kpi);
  await drag({ x: shapeTile.x + shapeTile.width / 2, y: shapeTile.y + shapeTile.height / 2 }, { x: target.x, y: target.y + 40 }, { steps: 16 });
  const deco = await W(() => { for (const s of MAPLESTRUCT_BUILDER.doc().pages.find((p) => p.id === "dashboard").sections) for (const d of s.decos || []) if (d.kind === "ellipse") return d; return null; });
  ok("G3 drag a shape from Insert onto the canvas (free placement, percent / px)", !!deco && typeof deco.place.desktop.x === "number", deco && deco.place);
  await shot("G-shape.png");

  // ---------------------------------------------------------------- try mode, language, recovery, versions, conflict
  await page.click("#try"); await settle(500);
  const tryEdit = await W(() => T.fd().documentElement.classList.contains("ade-canvas-edit"));
  await page.mouse.click(...Object.values(await W(() => { const p = T.at('.nav a[data-page-id="schedule"]'); return { x: p.x, y: p.y }; })));
  await settle(500);
  const tryPage = await W(() => MAPLESTRUCT_BUILDER.S.page);
  await page.keyboard.press("Escape"); await settle(400);
  ok("T1 try mode: the site works (navigation), Esc returns to editing", !tryEdit && tryPage === "schedule" && (await W(() => !MAPLESTRUCT_BUILDER.S.preview)), { tryPage });
  await page.click("#more"); await settle(150); await page.click('[data-act="lang"]'); await settle(300);
  const en = await page.textContent("#tab-pages");
  await page.click("#more"); await settle(150); await page.click('[data-act="lang"]'); await settle(300);
  ok("T2 interface switches to English and back", en.includes("Pages") && (await page.textContent("#tab-pages")).includes("页面"));
  await settle(1200);
  const docBefore = JSON.stringify(await doc());
  await page.reload(); await ready();
  ok("H1 reload (crash) restores the autosaved edits with a notice", (await W(() => MAPLESTRUCT_BUILDER.S.origin)) === "draft" && JSON.stringify(await doc()) === docBefore
     && (await page.textContent("#bars")).includes("已恢复"));
  const nErr = errors.length;
  const stale = await W(() => fetch("/api/propose-site", { method: "POST", headers: { "Content-Type": "application/json", "X-ADE-CSRF": ADEB.csrf },
    body: JSON.stringify({ etag: "stale", site: MAPLESTRUCT_BUILDER.doc() }) }).then((r) => r.status));
  ok("H2 proposing against a changed session is refused (409), nothing overwritten", stale === 409, { status: stale });
  await settle(200);
  for (let i = errors.length - 1; i >= nErr; i--) if (/409 \(Conflict\)/.test(errors[i])) { errors.splice(i, 1); break; } // the deliberate 409 above
  await page.click("#propose"); await settle(300);
  await page.click('[data-act="propose"]'); await settle(1500);
  const pend = await W(() => fetch("/api/state").then((r) => r.json()).then((s) => s.pending && { id: s.pending.changeId, kind: s.pending.kind, pages: s.site.pending.pages.length, draft: !!s.site.draft }));
  ok("F1 propose: the site becomes a pending change (draft cleared)", pend && pend.kind === "site" && pend.pages === 6 && !pend.draft, pend);
  await page.click('[data-act="approve"]'); await settle(300);
  await shot("F-approve-dialog.png");
  await page.click('[data-act="confirm-approve"]'); await settle(1500);
  const head = await W(() => fetch("/api/state").then((r) => r.json()).then((s) => ({ head: s.head, pending: s.pending, pages: s.site.head && s.site.head.pages.map((p) => p.nav) })));
  ok("F2 the user's explicit approval makes it a version (sandbox test identity)", !head.pending && head.pages && head.pages.includes("仪器申请"), head);

  // ---------------------------------------------------------------- keyboard only
  await W(() => MAPLESTRUCT_BUILDER.A.gotoPage("dashboard")); await settle(400); await helpers();
  await tab("layers");
  const kx0 = await W((id) => T.place(id, "desktop"), kpi);
  await page.focus('[data-layer-item="' + kpi + '"]'); await page.keyboard.press("Enter"); await settle(250);
  const kselOk = JSON.stringify(await W(() => MAPLESTRUCT_BUILDER.S.sel)) === JSON.stringify([kpi]);
  await page.keyboard.press("ArrowRight"); await settle(300);
  const kx1 = await W((id) => T.place(id, "desktop"), kpi);
  ok("K1 keyboard: pick an element in Layers (Enter), move it with the arrow keys", kselOk && kx1.x === kx0.x + 1, { before: kx0, after: kx1 });
  await page.keyboard.press("Control+Z"); await settle(300);
  await page.focus("#frame"); await page.keyboard.press("Escape"); await page.keyboard.press("Escape"); await settle(150);
  await page.keyboard.press("Enter"); await settle(250);
  const k2a = await W(() => MAPLESTRUCT_BUILDER.S.sel.slice());
  await page.keyboard.press("Tab"); await settle(250);
  const k2b = await W(() => MAPLESTRUCT_BUILDER.S.sel.slice());
  ok("K2 keyboard: Enter on the canvas selects the first element, Tab the next (reading order)", k2a.length === 1 && k2b.length === 1 && k2a[0] !== k2b[0], { k2a, k2b });
  await page.keyboard.press("Shift+Tab"); await settle(150); await page.keyboard.press("Shift+Tab"); await settle(250);
  const k3 = await W(() => ({ sel: MAPLESTRUCT_BUILDER.S.sel.length, active: document.activeElement && document.activeElement.id }));
  ok("K3 no keyboard trap: Shift+Tab before the first element leaves the canvas", k3.sel === 0 && k3.active !== "frame", k3);
  // ---------------------------------------------------------------- 08.2b: editor appearance and design styles
  await W(() => { MAPLESTRUCT_BUILDER.A.setSel([], null); MAPLESTRUCT_BUILDER.A.gotoPage("dashboard"); }); await settle(500); await helpers();
  await page.click("#more"); await settle(150);
  await page.click('[data-act="ui-dark"]'); await settle(300);
  const dk = await W(() => ({ attr: document.documentElement.getAttribute("data-ui-theme"), bg: getComputedStyle(document.body).backgroundColor,
    store: localStorage.getItem("ade.builder.ui-theme"), canvasTheme: document.querySelector("#frame").contentDocument.documentElement.getAttribute("data-site-theme") }));
  await shot("D1-dark-editor.png");
  await axeScan("dark-editor");
  ok("D1 editor dark mode: the editor turns dark and remembers it; the canvas keeps the site's own look", dk.attr === "dark" && dk.store === "dark" && dk.bg === "rgb(18, 21, 25)", dk);
  const shape = (d) => JSON.stringify(d.pages.map((p) => [p.id, p.nav, p.sections.map((s) => [s.id, s.bg, s.blocks.map((b) => [b.id, b.props, b.place, b.hidden]), s.decos])]));
  const shapeBefore = shape(await doc());
  await page.click("#styles"); await settle(300);
  await page.waitForFunction(() => { const fs = [...document.querySelectorAll(".themecard iframe")]; return fs.length && fs.every((f) => f.contentDocument && f.contentDocument.querySelector("#view .ade-sec")); }, null, { timeout: 30000 });
  await settle(600);
  const cards = await W(() => [...document.querySelectorAll(".themecard")].map((c) => ({ id: c.dataset.theme, shown: c.querySelector("iframe").contentDocument.documentElement.getAttribute("data-site-theme"),
    page: c.querySelector("iframe").contentDocument.querySelector("#view").getAttribute("data-page-id") })));
  await shot("D2-style-picker.png");
  await axeScan("style-picker-dark");
  ok("D2 design styles: one live preview of the current page per style (6–8 styles)", cards.length >= 6 && cards.length <= 8 && cards.every((c) => c.shown === c.id && c.page === "dashboard"), cards);
  await page.click('.themecard[data-theme="poster"] [data-act="theme-site"]'); await settle(700);
  const d3 = await doc();
  const shownSite = await W(() => document.querySelector("#frame").contentDocument.documentElement.getAttribute("data-site-theme"));
  await shot("D3-site-poster.png");
  ok("D3 “整站使用”: the whole site takes the style; pages, elements, text and positions are unchanged", d3.theme === "poster" && shownSite === "poster" && shape(d3) === shapeBefore, { theme: d3.theme, shownSite });
  await page.click("#styles"); await settle(500);
  await page.focus('.themecard[data-theme="console"] [data-act="theme-page"]'); await page.keyboard.press("Enter"); await settle(700);
  const d4 = await doc();
  const shown4a = await W(() => document.querySelector("#frame").contentDocument.documentElement.getAttribute("data-site-theme"));
  await shot("D4-page-console.png");
  await W(() => MAPLESTRUCT_BUILDER.A.gotoPage("orders")); await settle(600);
  const shown4b = await W(() => document.querySelector("#frame").contentDocument.documentElement.getAttribute("data-site-theme"));
  ok("D4 “仅当前页面” (keyboard): only this page changes; the other pages keep the site style", d4.pages.find((p) => p.id === "dashboard").theme === "console"
     && d4.pages.filter((p) => p.theme).length === 1 && shown4a === "console" && shown4b === "poster" && shape(d4) === shapeBefore, { shown4a, shown4b });
  await page.click("#undo"); await settle(400); await page.click("#undo"); await settle(500);
  const d5 = await doc();
  ok("D5 undo takes the styles back one step at a time", !d5.theme && !d5.pages.some((p) => p.theme) && shape(d5) === shapeBefore, { theme: d5.theme });
  await W(() => MAPLESTRUCT_BUILDER.A.setSel([], null)); await settle(300);
  await W(() => { const g = document.querySelector('[data-key="site.theme"]'); if (g) g.closest("details").open = true; });
  await page.selectOption('[data-key="site.theme"]', "nocturne"); await settle(600);
  const d6 = await doc();
  await page.click("#more"); await settle(150); await page.click('[data-act="ui-light"]'); await settle(300);
  await shot("D6-props-nocturne.png");
  const draft6 = await serverDraft(); await settle(900);
  const draft6b = await serverDraft();
  ok("D6 the site style can also be chosen in Properties; it is autosaved with the draft", d6.theme === "nocturne" && ((draft6 && draft6.site.theme) || (draft6b && draft6b.site.theme)) === "nocturne"
     && (await W(() => document.documentElement.getAttribute("data-ui-theme"))) === "light", { theme: d6.theme });
  await page.click("#undo"); await settle(400);

  // ---------------------------------------------------------------- D-104 names, D-105 AI assistant (Claude Code stand-in: no network, no cost)
  const nm = await W(() => ({ title: document.title, brand: document.querySelector("#top .brand > span").textContent, logo: document.querySelector("#top .brand img.mark").naturalWidth,
    icon: [...document.querySelectorAll('link[rel="icon"]')].map((l) => l.getAttribute("href")) }));
  // (a query string: under request interception Chromium fails a script's fetch of the bare /favicon.ico; browsers loading it are unaffected)
  const fav = await W(() => fetch("/favicon.ico?e2e").then((r) => r.ok && r.headers.get("content-type")));
  ok("N1 names: the product is MapleStruct, with its icon in the top bar and as the favicon", nm.title === "MapleStruct" && nm.brand === "MapleStruct" && nm.logo > 0
     && nm.icon.includes("/favicon.ico") && fav === "image/x-icon", { nm, fav });
  await W(() => { MAPLESTRUCT_BUILDER.A.setSel([], null); MAPLESTRUCT_BUILDER.A.gotoPage("dashboard"); }); await settle(400);
  const before0 = await doc();
  await page.click("#rtab-ai"); await page.waitForSelector("#ai-consent", { timeout: 15000 }); await settle(250);
  await page.selectOption("#ai-provider", "claude-code"); await settle(500);
  const consentTxt = await W(() => document.querySelector("#ai-consent").innerText);
  await shot("I1-ai-consent.png");
  await axeScan("ai-consent");
  ok("I1 AI assistant is off until the user agrees; the card names the local Claude Code, own sign-in, no API key, undo", /9\.9\.9/.test(consentTxt) && /API key/.test(consentTxt) && /撤销/.test(consentTxt), consentTxt.slice(0, 160));
  await page.click('[data-act="ai-enable"]'); await page.waitForSelector("#ai-input"); await settle(200);
  const sendFree = await W(() => { const b = document.querySelector("#ai-send").getBoundingClientRect(); const at = document.elementFromPoint(b.left + b.width / 2, b.top + b.height / 2);
    return !!at && !!at.closest("#ai-send"); });
  ok("I1b nothing covers the AI panel's send button (the canvas zoom control stays on the canvas)", sendFree);
  await page.fill("#ai-input", "把系统改名，再加一个仪器申请页面");
  await page.keyboard.press("Enter");
  await page.waitForSelector("#ai-working", { timeout: 10000 });
  const working = await W(() => document.querySelector("#ai-working").innerText);
  await page.waitForFunction(() => !document.querySelector("#ai-working") && document.querySelector('[data-act="ai-undo"]'), null, { timeout: 60000 });
  await settle(900);
  const i2 = await doc();
  const i2s = await W(() => ({ page: MAPLESTRUCT_BUILDER.S.page, shown: document.querySelector("#frame").contentDocument.querySelector("#view").getAttribute("data-page-id"),
    name: document.querySelector("#site-name").textContent, sum: document.querySelector(".ai-sum") && document.querySelector(".ai-sum").innerText }));
  await shot("I2-ai-changed.png");
  ok("I2 chat → the AI changes the draft directly; the canvas shows the new page; the change list is shown", i2.name === "仪器管理系统" && i2.pages.length === before0.pages.length + 1
     && i2s.page.startsWith("p-req") && i2s.shown === i2s.page && i2s.name === "仪器管理系统" && /AI/.test(working) && JSON.stringify(i2).includes("待审批申请") && /新增页面/.test(i2s.sum || ""), i2s);
  await settle(900);
  const aiDraft = await serverDraft();
  ok("I3 the AI's change is autosaved as the draft (not a version)", aiDraft && aiDraft.site.name === "仪器管理系统", { draft: aiDraft && aiDraft.site.name });
  await page.click('[data-act="ai-undo"]'); await settle(800);
  const i4 = await doc();
  ok("I4 “撤销这次修改” takes the whole AI change back in one step", JSON.stringify(i4) === JSON.stringify(before0), { name: i4.name, pages: i4.pages.length });
  await page.fill("#ai-input", "[question] 这个页面适合做什么？"); await page.click("#ai-send");
  await page.waitForFunction(() => !document.querySelector("#ai-working") && [...document.querySelectorAll(".ai-msg.ai")].pop().innerText.includes("没有修改任何内容"), null, { timeout: 30000 });
  ok("I5 a question gets an answer and changes nothing", JSON.stringify(await doc()) === JSON.stringify(before0));
  await page.fill("#ai-input", "[login] 改一下"); await page.click("#ai-send");
  await page.waitForFunction(() => !document.querySelector("#ai-working") && document.querySelector(".ai-msg.err"), null, { timeout: 30000 });
  const i6 = await W(() => [...document.querySelectorAll(".ai-msg.err")].pop().innerText);
  ok("I6 problems are explained in plain words (signed-out Claude Code → how to sign in)", /\/login/.test(i6), i6);
  await page.fill("#ai-input", "再加一个仪器申请页面"); await page.keyboard.press("Enter");
  await page.waitForFunction(() => !document.querySelector("#ai-working") && document.querySelector('[data-act="ai-undo"]'), null, { timeout: 60000 }); await settle(700);
  await page.click('[data-act="ai-full"]'); await settle(900);
  const i7 = await W(() => ({ full: document.body.classList.contains("fullview"), left: getComputedStyle(document.querySelector("#left")).display, ai: !document.querySelector("#ai").hidden,
    preview: MAPLESTRUCT_BUILDER.S.preview, paper: Math.round(document.querySelector("#paper").getBoundingClientRect().width) }));
  await shot("I7-ai-fullview.png");
  await axeScan("ai-fullview");
  ok("I7 整页查看: the whole page, clickable (try mode), with the AI chat still open", i7.full && i7.left === "none" && i7.ai && i7.preview && i7.paper > 1000, i7);
  await page.click("#stop-try"); await settle(700);
  const i8 = await W(() => ({ full: document.body.classList.contains("fullview"), left: getComputedStyle(document.querySelector("#left")).display, preview: MAPLESTRUCT_BUILDER.S.preview }));
  ok("I8 leaving the full-page view brings the editor back", !i8.full && i8.left !== "none" && !i8.preview, i8);
  await page.click("#more"); await settle(150); await page.click('[data-act="ui-dark"]'); await settle(300);
  await shot("I9-ai-dark.png");
  await axeScan("ai-panel-dark");
  await page.click("#more"); await settle(150); await page.click('[data-act="ui-light"]'); await settle(300);
  await page.click('[data-act="ai-undo"]'); await settle(700);
  const runs = await W(() => ADEB.act("ai-status", {}).then((r) => r.messages.length));
  ok("I9 the conversation is kept with the session; the draft is back to where it started", runs >= 8 && JSON.stringify(await doc()) === JSON.stringify(before0), { messages: runs });
  // ---------------------------------------------------------------- MapleStruct: a whole system from modules, or from one description to the AI
  await page.click("#new-system"); await page.waitForSelector("#system-prompt");
  await page.selectOption("#system-type", "lab");
  await page.waitForSelector('[data-module="booking"]:checked');
  await page.fill("#system-name", "课题组管理"); await settle(200);
  await shot("S1-new-system.png");
  await axeScan("new-system");
  const s1mods = await W(() => [...document.querySelectorAll("[data-module]:checked")].map((x) => x.value));
  await page.click('[data-act="create-system"]');
  await page.waitForFunction(() => MAPLESTRUCT_BUILDER.doc().name === "课题组管理", null, { timeout: 15000 }); await settle(600);
  const s1 = await doc();
  const s1form = s1.pages[2].sections.flatMap((s) => s.blocks).find((b) => b.type === "form");
  await W((id) => MAPLESTRUCT_BUILDER.A.gotoPage(id), s1.pages[2].id); await settle(700);
  await shot("S1b-composed-booking.png");
  ok("S1 新建系统 → 实验室管理: the chosen modules become working pages (records, form into its table, account types)",
     s1mods.sort().join() === "booking,inventory,people,projects,purchase" && s1.pages.map((p) => p.nav).join() === "人员登记,项目,预约登记,采购申请,物品库存"
     && s1form && s1form.props.target === "booking" && s1.roles.map((r) => r.id).join() === "admin,manager,researcher", { navs: s1.pages.map((p) => p.nav), s1mods });
  await page.click("#undo"); await settle(600);
  ok("S2 creating a system is one undo step", JSON.stringify(await doc()) === JSON.stringify(before0));
  await page.click("#new-system"); await page.waitForSelector("#system-prompt");
  await page.fill("#system-prompt", "[system] 设备报修：员工报修，经理审批，维修人员处理");
  await page.click('[data-act="ai-system"]');
  await page.waitForFunction(() => !document.querySelector("#ai-working") && MAPLESTRUCT_BUILDER.doc().name === "设备维修管理系统", null, { timeout: 60000 }); await settle(900);
  const s3 = await doc();
  const s3blocks = s3.pages.flatMap((p) => p.sections.flatMap((s) => s.blocks));
  const s3report = await W((site) => ADEB.act("app-report", { site }), s3);
  await shot("S3-ai-built-system.png");
  ok("S3 describe it → the AI builds a complete system from modules: records with figures, form and calendar, a workflow with roles; all components implemented",
     s3.pages.map((p) => p.nav).join() === "报修,维修流程,人员登记,项目,考勤统计" && s3blocks.some((b) => b.type === "form" && b.props.target === "repairs")
     && s3blocks.some((b) => b.type === "workflow" && b.props.nodes.some((n) => (n.roles || []).includes("manager"))) && s3blocks.some((b) => b.type === "calendar")
     && s3report.counts.implemented > 15 && !s3report.counts.unsupported && !s3report.counts["needs-connection"], { navs: s3.pages.map((p) => p.nav), counts: s3report.counts });
  await page.click('[data-act="ai-undo"]'); await settle(800);
  ok("S4 the AI's whole system is taken back in one step", JSON.stringify(await doc()) === JSON.stringify(before0));
  // ---------------------------------------------------------------- D-107: any model — a local OpenAI-compatible stand-in added through the GUI
  await page.click("#ai-more"); await settle(150); await page.click('[data-act="ai-manage"]'); await page.waitForSelector("#conn"); await settle(300);
  const c1 = await W(() => [...document.querySelectorAll(".conn-row")].map((r) => ({ id: r.dataset.conn, badge: r.querySelector(".badge").textContent })));
  ok("C1 AI connections: Claude Code and Codex on this computer are listed with their status", c1.some((r) => r.id === "claude-code") && c1.some((r) => r.id === "codex"), c1);
  await page.selectOption("#conn-preset", "custom"); await page.click('[data-act="conn-add"]'); await page.waitForSelector("#conn-form");
  await page.fill("#conn-name", "本地测试模型"); await page.fill("#conn-url", modelUrl); if (keyMode === "env") {
    await page.selectOption("#conn-keysrc", "env"); await page.fill("#conn-keyenv", "MAPLESTRUCT_FIXTURE_KEY");
  } else await page.fill("#conn-key", modelKey);
  const envShown = await W(() => !!document.querySelector("#conn-keyenv").offsetParent);
  await shot("C2-connection-form.png");
  await axeScan("ai-connections");
  await page.click('[data-act="conn-models"]');
  await page.waitForFunction(() => /2/.test((document.querySelector("#conn-note") || {}).textContent || ""), null, { timeout: 20000 });
  const mdl = await W(() => document.querySelector("#conn-model").value);
  await page.click('[data-act="conn-save"]'); await settle(600);
  const leak = await W((k) => document.documentElement.outerHTML.includes(k) || JSON.stringify(ADEB.AI.st).includes(k), modelKey);
  const row = await W(() => { const r = [...document.querySelectorAll(".conn-row")].find((x) => x.textContent.includes("本地测试模型")); return r && { id: r.dataset.conn, badge: r.querySelector(".badge").textContent }; });
  ok("C2 a new connection: address + key + “获取模型列表”; the configured credential never comes back to the page", mdl === "local-test-model" && !leak && row && /可用/.test(row.badge) && envShown === (keyMode === "env"), { mdl, leak, row, envShown });
  await page.keyboard.press("Escape"); await settle(300);
  await page.selectOption("#ai-provider", row.id); await page.waitForSelector("#ai-consent"); await settle(300);
  const c3 = await W(() => document.querySelector("#ai-consent").innerText);
  await shot("C3-consent-local-model.png");
  ok("C3 a new destination asks for consent again and says where the draft goes (local model: stays on this computer, free)", /127\.0\.0\.1/.test(c3) && /本机端点/.test(c3), c3.slice(0, 200));
  await page.click('[data-act="ai-enable"]'); await page.waitForSelector("#ai-input"); await settle(200);
  const before4 = await doc();
  await page.fill("#ai-input", "用本地模型改一下"); await page.keyboard.press("Enter");
  await page.waitForFunction(() => !document.querySelector("#ai-working") && document.querySelector('[data-act="ai-undo"]'), null, { timeout: 60000 }); await settle(800);
  const c4 = await doc();
  const who = await W(() => [...document.querySelectorAll(".ai-msg.ai .who")].pop().textContent);
  await shot("C4-local-model-changed.png");
  ok("C4 chatting through the other model changes the draft the same way", c4.name === "本地模型改的系统" && /本地测试模型 · local-test-model/.test(who) && JSON.stringify(c4).includes("本地模型指标"), { name: c4.name, who });
  await page.click('[data-act="ai-undo"]'); await settle(700);
  await page.selectOption("#ai-provider", "claude-code"); await settle(600);
  const c5 = await W(() => ({ consent: !!document.querySelector("#ai-consent"), input: !!document.querySelector("#ai-input"), model: document.querySelector("#ai-model") && document.querySelector("#ai-model").value }));
  ok("C5 switching back to Claude needs no new consent; the draft is as before", !c5.consent && c5.input && JSON.stringify(await doc()) === JSON.stringify(before4), c5);
  await page.click("#rtab-props"); await settle(300);

  // ---------------------------------------------------------------- D-109: attendance and leave templates
  await tab("pages");
  const pages9 = (await doc()).pages.length;
  await page.click("#add-page"); await settle(300);
  const groups = await W(() => [...document.querySelectorAll(".tplgroup")].map((g) => ({ h: g.querySelector("h3").textContent, ids: [...g.querySelectorAll(".tpl")].map((x) => x.dataset.tpl) })));
  await page.click('.tpl[data-tpl="leave-request"]'); await settle(200);
  await shot("L1-hr-templates.png");
  await page.click('[data-act="create-page"]'); await settle(900); await helpers();
  const lp = await W(() => { const d = MAPLESTRUCT_BUILDER.doc(), p = d.pages.find((x) => x.id === MAPLESTRUCT_BUILDER.S.page); return { nav: p.nav, sub: p.sections[0].blocks[0].props.subtitle,
    form: p.sections.flatMap((s) => s.blocks).find((b) => b.type === "form").id }; });
  const hr = groups.find((g) => g.h === "考勤与请假");
  ok("L1 新建页面 has a 考勤与请假 group (打卡, 考勤统计, 请假申请, 请假审批); 请假申请 opens with its own subtitle",
     hr && ["clock-in", "attendance", "leave-request", "leave-approval"].every((k) => hr.ids.includes(k)) && lp.nav === "请假申请" && /假期余额/.test(lp.sub), { groups, lp });
  await shot("L2-leave-page.png");
  await page.click("#try"); await settle(600);
  const fr = page.frameLocator("#frame");
  await fr.locator("#" + lp.form + "-person").fill("张三");
  await fr.locator("#" + lp.form + "-type").selectOption({ label: "病假" });
  await fr.locator("#" + lp.form + "-start").fill("2026-12-14");
  await fr.locator("#" + lp.form + "-end").fill("2026-12-14");
  await fr.locator("#" + lp.form + "-days").fill("1");
  await fr.locator("#" + lp.form + "-reason").fill("去医院复查");
  await fr.locator('[data-block-id="' + lp.form + '"] button[type="submit"]').click(); await settle(400);
  await fr.locator('[data-block-id="' + lp.form + '"] .review .btn-primary').click(); await settle(900);
  const l3 = await W(() => { const d = T.fd(); return { table: [...d.querySelectorAll('[data-component="table"], table')].map((x) => x.innerText).join(" "), toast: (d.getElementById("toasts") || {}).innerText || "" }; });
  await shot("L3-leave-submitted.png");
  ok("L3 try mode: a submitted leave request shows up at once in the records on the same page, waiting for approval",
     /L-209/.test(l3.table) && /张三/.test(l3.table) && /待审批/.test(l3.table) && /L-209/.test(l3.toast), { toast: l3.toast, has: /L-209/.test(l3.table) });
  await page.click("#stop-try"); await settle(500);
  await page.click("#add-page"); await settle(300);
  await page.click('.tpl[data-tpl="clock-in"]'); await page.click('[data-act="create-page"]'); await settle(900); await helpers();
  await page.click("#try"); await settle(600);
  await fr.locator("button", { hasText: "上班打卡" }).first().click(); await settle(500);
  const l4 = await W(() => (T.fd().getElementById("toasts") || {}).innerText || "");
  await shot("L4-clock-in.png");
  ok("L4 打卡 page: clocking in answers in try mode (prototype message; real recording comes with button actions)", /上班打卡成功/.test(l4), l4);
  await page.click("#stop-try"); await settle(400);
  for (const [tpl, name] of [["attendance", "L6-attendance-stats.png"], ["leave-approval", "L7-leave-approval.png"]]) {
    await page.click("#add-page"); await settle(300); await page.click('.tpl[data-tpl="' + tpl + '"]'); await page.click('[data-act="create-page"]'); await settle(1000);
    await shot(name);
  }
  await W(() => MAPLESTRUCT_BUILDER.A.gotoPage(MAPLESTRUCT_BUILDER.doc().pages.find((p) => p.nav === "请假申请").id)); await settle(500);
  await device("mobile"); await shot("L8-leave-mobile.png"); await device("desktop");
  await tab("insert");
  const l5 = await W(() => ({ groups: [...document.querySelectorAll("#lbody .subcat")].map((x) => x.textContent), leave: !!document.querySelector('[data-insert-sec="leave-form"]') }));
  await axeScan("insert-section-groups");
  for (let i = 0; i < 4; i++) { await page.click("#undo"); await settle(400); }
  await settle(300);
  ok("L5 Insert lists section templates by group, incl. 考勤与请假; undo removes the new pages", l5.groups.includes("考勤与请假") && l5.leave && (await doc()).pages.length === pages9, l5);

  // ---------------------------------------------------------------- D-111: roles — build the system per account type
  await tab("pages");
  await W(() => { MAPLESTRUCT_BUILDER.A.setSel([], null); MAPLESTRUCT_BUILDER.A.gotoPage("dashboard"); }); await settle(400);
  await page.selectOption("#role", "__manage"); await page.waitForSelector("#roles"); await settle(200);
  await page.click('[data-act="roles-common"]'); await settle(400);
  const r1 = await W(() => (MAPLESTRUCT_BUILDER.doc().roles || []).map((r) => r.id + ":" + r.name + ":" + (r.user || "")));
  await shot("R1-roles-dialog.png");
  await axeScan("roles-dialog");
  ok("RL1 角色: one click adds the usual roles (管理员, 员工) with sample people", r1.join() === "admin:管理员:王芳,employee:员工:李明", r1);
  await page.keyboard.press("Escape"); await settle(300);
  await W(() => MAPLESTRUCT_BUILDER.A.gotoPage("analytics")); await settle(500);
  await page.click('[data-key="page.roles.admin"]'); await settle(500);
  const r2 = await W(() => ({ roles: MAPLESTRUCT_BUILDER.doc().pages.find((p) => p.id === "analytics").roles, badge: (document.querySelector('[data-page-row="analytics"] .badge.role') || {}).textContent }));
  ok("RL2 页面“谁能看到”: the analytics page becomes 管理员-only; the page list shows it", JSON.stringify(r2.roles) === '["admin"]' && r2.badge === "管理员", r2);
  await page.selectOption("#role", "employee"); await settle(600);
  const r3 = await W(() => ({ nav: [...T.fd().querySelectorAll(".nav a[data-page-id]")].map((a) => a.dataset.pageId), bar: (document.querySelector(".bar.role") || {}).textContent || "",
    out: document.querySelector('[data-page-row="analytics"]').classList.contains("role-out"), chip: (T.fd().querySelector(".user-chip") || {}).textContent || "" }));
  await shot("R2-view-as-employee.png");
  await axeScan("view-as-employee");
  ok("RL3 查看身份 = 员工: the navigation drops the page, the page list marks it, a bar explains it; the signed-in person is the sample employee",
     !r3.nav.includes("analytics") && r3.nav.length > 0 && r3.out && /员工/.test(r3.bar) && /李明/.test(r3.chip), r3);
  await page.click("#try"); await settle(700);
  const r4 = await W(() => ({ shown: T.fd().querySelector("#view").getAttribute("data-page-id"), nav: [...T.fd().querySelectorAll(".nav a[data-page-id]")].map((a) => a.dataset.pageId) }));
  await page.click("#stop-try"); await settle(500);
  ok("RL4 try mode as 员工: the hidden page cannot be reached (another page is shown instead)", r4.shown !== "analytics" && !r4.nav.includes("analytics"), r4);
  await page.selectOption("#role", ""); await settle(400);
  const tb = await W(() => { const d = MAPLESTRUCT_BUILDER.doc(), p = d.pages.find((x) => x.id === "orders"), s = p.sections.find((x) => x.blocks.some((b) => b.type === "table")), b = s.blocks.find((x) => x.type === "table");
    MAPLESTRUCT_BUILDER.A.gotoPage("orders"); return { id: b.id, sec: s.id, n: b.props.columns.length, key: b.props.columns[b.props.columns.length - 1].key }; });
  await settle(500);
  await W((x) => MAPLESTRUCT_BUILDER.A.setSel([x.id], x.sec), tb); await settle(500);
  await page.click('[data-key="prop.columns"] [aria-label="更多设置 ' + tb.n + '"]'); await settle(300);
  await page.click('[data-key="prop.columns.' + (tb.n - 1) + '.roles.admin"]'); await settle(500);
  const heads = async () => W((id) => [...T.fd().querySelectorAll('[data-block-id="' + id + '"] th')].map((x) => x.getAttribute("data-key") || x.textContent.trim()).join("|"), tb.id);
  const hAll = await heads();
  await page.selectOption("#role", "employee"); await settle(600); const hEmp = await heads();
  await page.selectOption("#role", "admin"); await settle(600); const hAdm = await heads();
  const colRoles = await W((x) => MAPLESTRUCT_BUILDER.doc().pages.find((p) => p.id === "orders").sections.flatMap((s) => s.blocks).find((b) => b.id === x.id).props.columns[x.n - 1].roles, tb);
  ok("RL5 a table column only 管理员 may see: gone for 员工, there for 管理员 (field-level permission)",
     JSON.stringify(colRoles) === '["admin"]' && hEmp.split("|").length === hAll.split("|").length - 1 && hAdm === hAll, { hAll, hEmp, hAdm });
  await page.selectOption("#role", ""); await settle(300);
  for (let i = 0; i < 3; i++) { await page.click("#undo"); await settle(400); }
  ok("RL6 undo takes the roles back step by step", !(await doc()).roles && !(await doc()).pages.some((p) => p.roles));

  const axeAll = Object.entries(axeRuns).flatMap(([k, v]) => v.map((x) => ({ state: k, ...x })));
  metrics.axe = axeRuns;
  ok("X1 builder interface: no WCAG 2.2 A/AA violations (axe-core) in " + Object.keys(axeRuns).length + " states", Object.keys(axeRuns).length >= 5 && axeAll.length === 0, axeAll);

  // ---------------------------------------------------------------- performance: 100 elements
  await W(() => {
    const A = MAPLESTRUCT_BUILDER.A;
    A.commit((d) => {
      const p = { id: "perf", title: "Perf", nav: "Perf", icon: "page", sections: [{ id: "s-perf", name: "perf", blocks: [], decos: [] }] };
      for (let i = 0; i < 100; i++) p.sections[0].blocks.push({ id: "b-perf-" + i, type: "kpi", name: "k" + i, props: { label: "指标 " + i, value: String(i) }, place: { desktop: { x: (i % 4) * 6, y: Math.floor(i / 4) * 14, w: 6, h: 14 } } });
      d.pages.push(p);
    }, "perf fixture");
    A.gotoPage("perf");
  });
  await settle(800); await helpers();
  const pc = await W(() => T.bpt("b-perf-5"));
  await click(pc);
  const tDrag = Date.now();
  await page.mouse.move(pc.x, pc.y); await page.mouse.down();
  await page.mouse.move(pc.x + 200, pc.y + 160, { steps: 40 });
  const dragMs = Date.now() - tDrag;
  await page.mouse.up(); await settle(300);
  const tRender = await W(() => { const t = performance.now(); MAPLESTRUCT_BUILDER.A.renderPanels(); window.MAPLESTRUCT_SITE_RENDER; document.querySelector("#frame").contentWindow.MAPLESTRUCT_SITE_RENDER.render(); return performance.now() - t; });
  metrics.drag100msPerMove = Math.round(dragMs / 40 * 10) / 10;
  metrics.render100ms = Math.round(tRender);
  ok("P1 dragging with 100 elements on the page stays smooth (< 33 ms per pointer move)", metrics.drag100msPerMove < 33, metrics);
  await W(() => { MAPLESTRUCT_BUILDER.A.undo(); });
} catch (e) {
  ok("unexpected error", false, String(e.stack || e).split("\n").slice(0, 4).join(" | "));
  await shot("zz-error.png").catch(() => {});
} finally {
  fs.writeFileSync(path.join(outDir, "e2e.json"), JSON.stringify({ steps, errors, metrics }, null, 2));
  await browser.close();
}
