// MapleStruct Phase 08.1: real-browser interaction test of the workspace GUI (Edge, headless, real mouse + keyboard events).
// Usage: node tools/js/workspace_e2e.mjs <edge.exe> <login-url> <session-dir> <out-dir> <python.exe> <maplestruct.py>
// Works only on a sandbox copy of a design session (it approves test changes there). Only the local server is reachable.
import { chromium } from "playwright-core";
import fs from "node:fs";
import path from "node:path";
import { execFileSync } from "node:child_process";

const [edge, url, sdir, outDir, py, adePy] = process.argv.slice(2);
const origin = new URL(url).origin;
fs.mkdirSync(outDir, { recursive: true });
const steps = [], errors = [];
const ok = (name, pass, detail = "") => { steps.push({ name, status: pass ? "Passed" : "Failed", detail }); console.error((pass ? "PASS " : "FAIL ") + name + " " + JSON.stringify(detail)); };
const browser = await chromium.launch({ executablePath: edge, headless: true });
const ctx = await browser.newContext({ viewport: { width: 1600, height: 1000 }, colorScheme: "light", serviceWorkers: "block" });
await ctx.route((u) => !u.href.startsWith(origin), (r) => r.abort());
const page = await ctx.newPage();
page.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); });
page.on("pageerror", (e) => errors.push(String(e)));
const shot = (n) => page.screenshot({ path: path.join(outDir, n) });
const W = (fn, arg) => page.evaluate(fn, arg);
const lay = () => W(() => JSON.parse(JSON.stringify(ADE_WS.effLayout())));
const item = async (id) => { const l = await lay(); return l && l.pages.dashboard.items[id]; };
const settle = (ms = 450) => page.waitForTimeout(ms);
async function center(id) {
  return W((id) => { const f = document.querySelector(".frame").getBoundingClientRect(), r = ADE_WS.rects()[id], z = ADE_WS.ui.zoom;
    return { x: f.left + (r.x + r.w / 2) * z, y: f.top + (r.y + r.h / 2) * z, l: f.left + r.x * z, t: f.top + r.y * z, r: f.left + (r.x + r.w) * z, b: f.top + (r.y + r.h) * z, z }; }, id);
}
async function decoCenter(id) {
  return W((id) => { const f = document.querySelector(".frame").getBoundingClientRect(), z = ADE_WS.ui.zoom; const d = ADE_WS.pageLayout().decorations.find((x) => x.id === id);
    const n = ADE_WS.frame.doc.querySelector('[data-ade-deco="' + id + '"]').getBoundingClientRect(); return { x: f.left + (n.left + n.width / 2) * z, y: f.top + (n.top + n.height / 2) * z, box: d.box }; }, id);
}
async function drag(a, b, steps = 14) { await page.mouse.move(a.x, a.y); await page.mouse.down(); await page.mouse.move(b.x, b.y, { steps }); await page.mouse.up(); await settle(); }
async function domBefore(a, b) { return W(([a, b]) => { const d = ADE_WS.frame.doc, x = d.querySelector('[data-ade-id="' + a + '"]'), y = d.querySelector('[data-ade-id="' + b + '"]'); return !!(x.compareDocumentPosition(y) & Node.DOCUMENT_POSITION_FOLLOWING); }, [a, b]); }
async function menuPick(text) { await page.locator(".menu .item", { hasText: text }).first().click(); }

try {
  await page.goto(url);
  await page.goto(new URL(url).origin + "/classic"); // Phase 08.2: "/" is the site builder now
  await page.waitForFunction(() => window.ADE_WS && ADE_WS.frame.doc && Object.keys(ADE_WS.rects()).length > 5, null, { timeout: 20000 });
  await W(() => { ADE_WS.ui.zoom = 0.62; ADE_WS.ui.panX = 40; ADE_WS.ui.panY = 50; document.querySelector(".world").style.transform = "translate(40px,50px) scale(0.62)"; });
  await settle(600);
  await shot("01-workspace-light.png");
  ok("A1 workspace loads with the live site and a component map", (await W(() => Object.keys(ADE_WS.rects()).length)) >= 12);

  // ---- Case B: select, drag & drop, resize, reparent
  let c = await center("dashboard.chart");
  await page.mouse.click(c.x, c.y); await settle();
  ok("B1 click selects the whole logical chart component", JSON.stringify(await W(() => ADE_WS.ui.sel)) === '["dashboard.chart"]');
  ok("B2 inspector shows semantic identity", await page.locator("#right .sel-head code", { hasText: "dashboard.chart" }).count() === 1);
  const k = await center("dashboard.kpis");
  await drag({ x: c.x, y: c.y }, { x: k.l + 30, y: k.t - 6 * k.z });
  await shot("02-drag-chart.png");
  let ch = await item("dashboard.chart"), kp = await item("dashboard.kpis");
  ok("B3 drag moves the chart before the key figures (structured order, not coordinates)", ch && kp && ch.parent === "dashboard" && ch.order < kp.order, { chart: ch && ch.order, kpis: kp && kp.order });
  ok("B4 site DOM order follows the layout (reading/keyboard order)", await domBefore("dashboard.chart", "dashboard.kpis"));
  c = await center("dashboard.chart");
  await page.mouse.move(c.r - 1, c.y); await page.mouse.down(); await page.mouse.move(c.x + 4, c.y, { steps: 12 }); await shot("03-resize-columns.png"); await page.mouse.up(); await settle();
  ch = await item("dashboard.chart");
  ok("B5 resize handle snaps the width to grid columns (span)", ch.span.desktop >= 5 && ch.span.desktop <= 7, { span: ch.span });
  c = await center("dashboard.chart");
  const up = await center("dashboard.upcoming");
  await page.mouse.click(up.x, up.y); await settle();
  await drag({ x: up.x, y: up.y }, { x: c.r + 60, y: c.y });
  let u = await item("dashboard.upcoming");
  ok("B6 drag a list out of its group into the page row (container nesting)", u.parent === "dashboard", u);
  await page.keyboard.press("Shift+ArrowRight"); await page.keyboard.press("Shift+ArrowRight"); await settle();
  u = await item("dashboard.upcoming");
  ok("B7 Shift+→ widens on the current device only", u.span.desktop === 6 && u.span.tablet === 12, u.span);
  await shot("04-arranged.png");

  // keyboard reorder, undo / redo
  const k2 = await center("dashboard.kpi-2");
  await page.mouse.click(k2.x, k2.y); await settle();
  const o0 = (await item("dashboard.kpi-2")).order;
  await page.keyboard.press("ArrowRight"); await settle();
  const o1 = (await item("dashboard.kpi-2")).order;
  await page.keyboard.press("Control+z"); await settle();
  const o2 = (await item("dashboard.kpi-2")).order;
  await page.keyboard.press("Control+Shift+z"); await settle();
  const o3 = (await item("dashboard.kpi-2")).order;
  ok("B8 keyboard reorder + undo + redo", o1 === o0 + 1 && o2 === o0 && o3 === o1, { o0, o1, o2, o3 });
  await page.keyboard.press("Control+z"); await settle();

  // lock
  c = await center("dashboard.chart");
  await page.mouse.click(c.x, c.y); await page.keyboard.press("Control+l"); await settle();
  const before = (await item("dashboard.chart")).order;
  await drag({ x: c.x, y: c.y }, { x: c.x, y: c.y + 500 });
  ok("B9 a locked component cannot be dragged", (await item("dashboard.chart")).order === before && (await item("dashboard.chart")).locked === true);
  await page.mouse.click(c.x, c.y); await page.keyboard.press("Control+l"); await settle();

  // marquee multi-select
  const k1 = await center("dashboard.kpi-1"), k4 = await center("dashboard.kpi-2");
  await page.keyboard.press("Escape");
  await W(() => { ADE_WS.ui.sel = []; });
  const f = await W(() => { const r = document.querySelector(".frame").getBoundingClientRect(); return { l: r.left, t: r.top }; });
  await drag({ x: f.l + 4, y: k1.t - 4 }, { x: k4.r + 4, y: k4.b + 4 }, 10);
  const msel = await W(() => ADE_WS.ui.sel.slice());
  ok("B10 marquee selects several components (two key figures, not their group)", msel.length === 2 && msel.every((s) => /kpi-[12]$/.test(s)), msel);

  // ---- Case C: responsive
  await page.keyboard.press("Escape");
  const p = await center("dashboard.periods");
  await page.keyboard.press("3"); await settle(900);
  await W(() => { ADE_WS.ui.sel = ["dashboard.periods"]; ADE_WS.renderPanels(); });
  await page.keyboard.press("Control+Shift+H"); await settle(600);
  const per = await item("dashboard.periods");
  ok("C1 hide on mobile only", per.hidden.mobile === true && per.hidden.desktop === false, per.hidden);
  await shot("05-mobile.png");
  const mobOverflow = await W(() => { const d = ADE_WS.frame.doc.documentElement; return d.scrollWidth - d.clientWidth; });
  ok("C2 mobile: no horizontal overflow after the desktop rearrangement", mobOverflow <= 1, { overflow: mobOverflow });
  await page.keyboard.press("2"); await settle(900);
  await shot("06-tablet.png");
  const tabOverflow = await W(() => { const d = ADE_WS.frame.doc.documentElement; return d.scrollWidth - d.clientWidth; });
  ok("C3 tablet: no horizontal overflow", tabOverflow <= 1, { overflow: tabOverflow });
  await page.keyboard.press("1"); await settle(900);
  await page.getByRole("button", { name: "Evaluate" }).click();
  await page.waitForSelector(".dialog .note", { timeout: 20000 });
  await settle(400);
  await shot("07-evaluate.png");
  const evalBad = await page.locator(".dialog .note.bad").allTextContents();
  ok("C4 Evaluate (real rendering at 1280/820/390): no overflow, overlap or contrast failure", evalBad.length === 0, evalBad);
  await page.keyboard.press("Escape"); await settle();

  // ---- Case D: sketch → decoration (local, deterministic)
  const h = await center("dashboard.head");
  await page.keyboard.press("p"); await settle();
  const x0 = h.l + (h.r - h.l) * 0.55, x1 = h.l + (h.r - h.l) * 0.95, yc = h.y;
  await page.mouse.move(x0, yc); await page.mouse.down();
  for (let i = 1; i <= 40; i++) await page.mouse.move(x0 + (x1 - x0) * i / 40, yc + Math.sin(i / 40 * Math.PI * 3) * 14);
  await page.mouse.up(); await settle();
  ok("D1 freehand stroke kept as raw vector points", (await W(() => ADE_WS_SKETCH.strokes()[0].points.length)) > 20);
  await page.locator("#sketchnote, .canvas-hint input").first().fill("wave in the header corner, keep the colours");
  await page.getByRole("button", { name: "Interpret sketch" }).click(); await menuPick("Convert to decoration");
  await page.waitForSelector("#right .cand", { timeout: 15000 }); await settle(600);
  await shot("08-proposal-decoration.png");
  const nc = await page.locator("#right .cand").count();
  ok("D2 decoration proposal with comparable candidates (original sketch kept)", nc >= 3, { candidates: nc });
  await page.getByRole("button", { name: "Before" }).click(); await settle(); await shot("09-before.png");
  await page.getByRole("button", { name: "After" }).click(); await settle();
  await page.locator("#right .cand").nth(1).click(); await settle(500);
  await page.getByRole("button", { name: "Accept" }).click(); await settle(700);
  const decos = await W(() => (ADE_WS.pageLayout().decorations || []).map((d) => ({ id: d.id, m: d.source && d.source.method, layer: d.layer })));
  ok("D3 accepted decoration is editable vector data in the draft (not an image)", decos.length === 1 && decos[0].m === "local-smooth", decos);
  const pe = await W(() => { const s = ADE_WS.frame.doc.querySelector("[data-ade-deco]"); return s && { pe: getComputedStyle(s).pointerEvents, hidden: s.getAttribute("aria-hidden"), img: !!ADE_WS.frame.doc.querySelector("[data-ade-deco] image") }; });
  ok("D4 decoration on the site: no pointer events, aria-hidden, no raster image", pe && pe.pe === "none" && pe.hidden === "true" && !pe.img, pe);
  const dc = await decoCenter(decos[0].id);
  await page.mouse.click(dc.x, dc.y); await settle();
  await drag({ x: dc.x, y: dc.y }, { x: dc.x - 70, y: dc.y + 12 });
  const dc2 = await decoCenter(decos[0].id);
  ok("D5 free-canvas move of the decoration inside its anchor", Math.abs(dc2.box.x - dc.box.x) > 2, { from: dc.box, to: dc2.box });
  await shot("10-decoration.png");

  // ---- Case E: sketch → layout
  await page.keyboard.press("Escape"); await page.keyboard.press("r"); await settle();
  const fr = await W(() => { const r = document.querySelector(".frame").getBoundingClientRect(), v = ADE_WS.rects()["dashboard"]; return { l: r.left, t: r.top, z: ADE_WS.ui.zoom, vx: v.x, vy: v.y, vw: v.w }; });
  const P = (x, y) => ({ x: fr.l + (fr.vx + x * fr.vw) * fr.z, y: fr.t + (fr.vy + y) * fr.z });
  const boxes = [[0, 0, 1, 50], [0, 80, .32, 170], [.34, 80, .66, 170], [.68, 80, 1, 170], [0, 200, .58, 520], [.62, 200, 1, 520]];
  for (const b of boxes) { await drag(P(b[0], b[1]), P(b[2], b[3]), 6); }
  await page.keyboard.press("t"); await settle();
  for (const [bx, by, word] of [[.05, 240, "chart"], [.66, 240, "日程"]]) {
    const q = P(bx, by); await page.mouse.click(q.x, q.y); await settle(200); await page.keyboard.type(word); await page.keyboard.press("Enter"); await settle(200);
  }
  await shot("11-wireframe.png");
  await page.getByRole("button", { name: "Interpret sketch" }).click(); await menuPick("Convert to layout");
  await page.waitForSelector("#right .cand", { timeout: 15000 }); await settle(700);
  await shot("12-proposal-layout.png");
  ok("E1 wireframe → two structured layout candidates", (await page.locator("#right .cand").count()) === 2);
  await page.getByRole("button", { name: "Accept" }).click(); await settle(700);
  const ec = await item("dashboard.chart"), eu = await item("dashboard.upcoming"), ek = await item("dashboard.kpis");
  ok("E2 accepted layout: labelled boxes mapped (chart + 日程=upcoming side by side under the KPI row)", ec.parent === "dashboard" && eu.parent === "dashboard" && ek.order < ec.order && ec.span.desktop >= 6, { ec, eu, ek });
  const decosAfter = await W(() => (ADE_WS.pageLayout().decorations || []).length);
  ok("E3 applying a layout proposal keeps existing decorations", decosAfter === 1);
  await shot("13-layout-applied.png");

  // ---- review → pending → approve (sandbox), persistence, crash recovery
  await page.keyboard.press("Control+Enter"); await page.waitForSelector(".dialog"); await settle(300);
  await shot("14-review.png");
  await page.getByRole("button", { name: "Save as pending" }).click(); await settle(1200);
  const pend = await W(() => ADE_WS.state().pending);
  ok("G0 review saves a pending layout change (nothing approved yet)", pend && pend.kind === "layout", pend && pend.changeId);
  await page.getByRole("button", { name: "Approve", exact: true }).first().click(); await page.waitForSelector(".dialog"); await settle(300);
  await page.locator(".dialog footer").getByRole("button", { name: "Approve" }).click(); await settle(1500);
  const head = await W(() => ({ head: ADE_WS.state().head, v: ADE_WS.state().versions.slice(-1)[0] }));
  ok("F0 approval only through the explicit dialog; version is user-confirmed (sandbox test identity)", head.v.userConfirmed && /MapleStruct workspace/.test(head.v.approvedBy) && head.v.hasLayout, head);
  await page.reload(); await page.waitForFunction(() => window.ADE_WS && ADE_WS.frame.doc && Object.keys(ADE_WS.rects()).length > 5, null, { timeout: 20000 }); await settle(800);
  const persisted = await W(() => !!(ADE_WS.state().headLayout && ADE_WS.state().headLayout.pages.dashboard));
  ok("P1 after restart the approved layout is restored and applied", persisted && (await domBefore("dashboard.kpis", "dashboard.chart")));
  await shot("15-after-reload.png");
  const cc = await center("dashboard.chart");
  await page.mouse.click(cc.x, cc.y); await page.keyboard.press("Shift+ArrowLeft"); await settle(1400);
  await page.reload(); await page.waitForFunction(() => window.ADE_WS && ADE_WS.frame.doc, null, { timeout: 20000 }); await settle(1000);
  const restored = await W(() => ({ dirty: ADE_WS.draft.dirty, banner: !!document.querySelector(".banner") }));
  ok("P2 crash recovery: unsaved edits restored from the local draft after a reload", restored.dirty && restored.banner, restored);
  await shot("16-restored-draft.png");

  // ---- Case G: concurrent CLI change while the GUI has unsaved edits
  const stale = await W(() => ADE_WS.state().etag);
  execFileSync(py, [adePy, "design", "session", "propose", sdir, "--set", "density=spacious"], { stdio: "ignore" });
  execFileSync(py, [adePy, "design", "session", "accept", sdir, "--by", "cli-test-user", "--unconfirmed"], { stdio: "ignore" });
  const res = await W((stale) => ADE_WS.api("POST", "/api/propose-layout", { layout: ADE_WS.draft.layout, ops: ADE_WS.draft.ops, etag: stale }).then(() => "accepted", (e) => e.status), stale);
  ok("G1 stale GUI write refused with 409 (no silent overwrite)", res === 409, res);
  await settle(2500);
  const g = await W(() => ({ head: ADE_WS.state().head, dirty: ADE_WS.draft.dirty, banner: !!document.querySelector(".banner") }));
  const draftFile = JSON.parse(fs.readFileSync(path.join(sdir, "workspace", "draft.json"), "utf8"));
  ok("G2 GUI picks up the CLI version, keeps the user's draft and shows the conflict", g.dirty && g.banner && !!draftFile.layout, g);
  await shot("17-conflict.png");

  // ---- Agent task (no Agent connected: honest pending state)
  await page.getByRole("tab", { name: "Assistant" }).click(); await settle();
  await page.locator("#chatbox").fill("move the chart to the right"); await page.keyboard.press("Enter"); await settle(700);
  const ac = await item("dashboard.chart");
  ok("H1 assistant: layout request done locally without AI", ac.span.desktop === 6, ac);
  await page.locator("#chatbox").fill("redraw the header ornament as a botanical vine"); await page.keyboard.press("Enter"); await settle(900);
  await page.getByRole("button", { name: "Send to Agent" }).click(); await settle(1200);
  const tasks = await W(() => ADE_WS.state().tasks.map((t) => t.status));
  ok("H2 non-deterministic request becomes a pending Agent task (no fake processing state)", tasks.includes("pending") && !tasks.includes("processing"), tasks);
  await shot("18-assistant.png");
  await W(() => { document.documentElement.setAttribute("data-theme", "dark"); });
  await settle(300);
  await shot("19-workspace-dark.png");
} catch (e) {
  ok("runtime", false, String(e && e.stack || e));
  await shot("zz-error.png").catch(() => {});
} finally {
  const unexpected = errors.filter((e) => !/status of 409/.test(e)); // the 409 is the deliberate stale write of G1
  ok("no console errors (except the deliberate 409 of G1)", unexpected.length === 0, unexpected.slice(0, 5));
  fs.writeFileSync(path.join(outDir, "e2e.json"), JSON.stringify({ steps, errors }, null, 2));
  await browser.close();
}
